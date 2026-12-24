import argparse
import csv
import gzip
import hashlib
import http.client
import io
import math
import re
import sqlite3
import string
import sys
import threading
import time
import zlib
from contextlib import closing, nullcontext
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import Message
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

import yaml


UNRESERVED = string.ascii_letters + string.digits + "-._~"


def component(value, safe):
    if re.search(r"%(?![0-9A-Fa-f]{2})", value):
        raise ValueError(f"invalid percent escape: {value}")

    def replace(match):
        char = chr(int(match[0][1:], 16))
        return char if char in UNRESERVED else match[0].upper()

    return quote(re.sub(r"%[0-9A-Fa-f]{2}", replace, value), safe + "%")


def normalize(url):
    if not isinstance(url, str) or any(ord(c) < 32 or ord(c) == 127 for c in url):
        raise ValueError(f"invalid URL: {url!r}")
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise ValueError(f"expected absolute HTTP(S) URL without userinfo: {url}")
    host = parts.hostname.encode("idna").decode("ascii").lower()
    if any(c.isspace() for c in host):
        raise ValueError(f"invalid host: {host}")
    if ":" in host:
        host = f"[{host}]"
    if parts.port is not None and parts.port != {"https": 443, "http": 80}[parts.scheme]:
        host += f":{parts.port}"
    path = component(parts.path or "/", "/:@!$&'()*+,;=")
    segments = []
    for segment in path.split("/")[1:]:
        if segment == "..":
            if segments:
                segments.pop()
        elif segment != ".":
            segments.append(segment)
    if path.endswith(("/.", "/..")):
        segments.append("")
    path = "/" + "/".join(segments)
    query = component(parts.query, "/?:@!$&'()*+,;=")
    return urlunsplit((parts.scheme, host, path, query, ""))


@dataclass(frozen=True)
class Config:
    db: Path
    sources: dict
    urls: list
    manifest: Path | None
    sitemaps: list
    delay: float
    revisit: float
    timeout: float
    retry: float
    retry_cap: float
    max_bytes: int
    watch: bool
    agent: str
    workers: int


def load_config(path):
    path = Path(path).resolve()
    data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    logic = data["logic"]

    def number(key, default=None, *, zero=False):
        n = logic[key] if default is None else logic.get(key, default)
        if (type(n) not in (int, float) or not math.isfinite(n)
                or n < 0 or (not zero and n == 0)):
            raise ValueError(f"invalid logic.{key}: {n}")
        return n

    sources = logic["sources"]
    if not isinstance(sources, dict) or not sources or not all(
        isinstance(k, str) and k and isinstance(v, str) and v.strip() for k, v in sources.items()
    ):
        raise ValueError("logic.sources must map hostnames to nonempty source names")
    urls = logic.get("urls", [])
    sitemaps = logic.get("sitemaps", [])
    if not isinstance(urls, list) or not isinstance(sitemaps, list) or not (
            urls or logic.get("manifest") or sitemaps):
        raise ValueError("set logic.urls (list), logic.manifest and/or logic.sitemaps")
    if not all(isinstance(item, str) and item.strip() for item in sitemaps):
        raise ValueError("logic.sitemaps must be a list of sitemap URLs")
    maximum = logic.get("max_html_bytes", 64 * 1024**2)
    watch = logic.get("watch", False)
    if type(maximum) is not int or maximum <= 0 or type(watch) is not bool:
        raise ValueError("invalid max_html_bytes or watch")
    agent = logic.get("user_agent", "MAI-IR-Teaching-Crawler/1.0")
    if not isinstance(agent, str) or not agent.isascii() or not agent.isprintable() or not agent.strip():
        raise ValueError("user_agent must be a nonempty printable ASCII string")
    retry = number("retry_seconds", 30)
    cap = number("retry_max_seconds", 3600)
    if cap < retry:
        raise ValueError("retry_max_seconds must be >= retry_seconds")
    workers = logic.get("workers", 1)
    if type(workers) is not int or workers < 1:
        raise ValueError(f"invalid logic.workers: {workers}")
    return Config(path.parent / data["db"]["path"], {k.lower(): v for k, v in sources.items()},
                  urls, path.parent / logic["manifest"] if logic.get("manifest") else None,
                  sitemaps, number("delay_seconds", zero=True), number("revisit_seconds"),
                  number("timeout_seconds", 30), retry, cap, maximum, watch, agent, workers)


def seeds(config):
    def seed(raw):
        url = normalize(raw)
        host = urlsplit(url).hostname
        if host not in config.sources:
            raise ValueError(f"host absent from logic.sources: {host} ({url})")
        return url, config.sources[host]

    for raw in config.urls:
        yield seed(raw)
    if config.manifest:
        with config.manifest.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.DictReader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
            if not rows.fieldnames or "url" not in rows.fieldnames:
                raise ValueError(f"{config.manifest}: missing url column")
            for row in rows:
                try:
                    if None in row:
                        raise ValueError("unexpected extra columns")
                    yield seed(row["url"])
                except ValueError as exc:
                    raise ValueError(f"{config.manifest}:{rows.line_num}: {exc}") from exc
    if config.sitemaps:
        opener = build_opener(ManualRedirects)
        for sitemap in config.sitemaps:
            request = Request(sitemap, headers={"User-Agent": config.agent,
                                                "Accept": "application/xml,text/xml,*/*"})
            with opener.open(request, timeout=config.timeout) as response:
                raw = response.read(config.max_bytes + 1)
            if len(raw) > config.max_bytes:
                raise ValueError(f"sitemap exceeds max_html_bytes: {sitemap}")
            root = ElementTree.fromstring(raw)
            found = False
            for node in root.iter():
                if node.tag.endswith("loc") and node.text and node.text.strip():
                    found = True
                    yield seed(node.text.strip())
            if not found:
                raise ValueError(f"sitemap has no loc entries: {sitemap}")


SCHEMA = """
CREATE TABLE IF NOT EXISTS queue (
  url TEXT PRIMARY KEY NOT NULL, source TEXT NOT NULL, host TEXT NOT NULL,
  due REAL NOT NULL DEFAULT 0, failures INTEGER NOT NULL DEFAULT 0,
  checked_at INTEGER, http_status INTEGER, result TEXT, error TEXT,
  validator_url TEXT, etag TEXT, last_modified TEXT
);
CREATE INDEX IF NOT EXISTS queue_due ON queue(due);
CREATE TABLE IF NOT EXISTS documents (
  url TEXT PRIMARY KEY NOT NULL REFERENCES queue(url), source TEXT NOT NULL,
  html BLOB NOT NULL, sha256 TEXT NOT NULL, fetched_at INTEGER NOT NULL,
  final_url TEXT NOT NULL, content_type TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cooldown (host TEXT PRIMARY KEY, until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS throttle (id INTEGER PRIMARY KEY CHECK(id=1), last_end REAL NOT NULL);
INSERT OR IGNORE INTO throttle VALUES (1, 0);
"""


def initialize(db, cfg):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    with db:
        db.executemany("INSERT INTO queue(url,source,host) VALUES(?,?,?) ON CONFLICT(url) DO NOTHING",
                       ((url, source, urlsplit(url).hostname) for url, source in seeds(cfg)))


class ManualRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class FetchFailure(Exception):
    def __init__(self, message, status=None, retry_after=0):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def retry_after(value, now):
    if not value:
        return 0
    try:
        if value.strip().isascii() and value.strip().isdecimal():
            return int(value)
        return max(0, parsedate_to_datetime(value).timestamp() - now)
    except (ValueError, TypeError, OverflowError):
        return 0


def body_bytes(response, maximum):
    data = response.read(maximum + 1)
    if len(data) > maximum:
        raise FetchFailure("response exceeds max_html_bytes", 200)
    length = response.headers.get("Content-Length")
    if length is not None and (not length.isdecimal() or len(data) != int(length)):
        raise FetchFailure("invalid or incomplete HTTP response", 200)
    encoding = response.headers.get("Content-Encoding", "identity").lower().strip()
    if encoding in ("gzip", "x-gzip"):
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data = stream.read(maximum + 1)
    elif encoding != "identity":
        raise FetchFailure(f"unsupported HTTP Content-Encoding: {encoding}", 200)
    if len(data) > maximum:
        raise FetchFailure("decompressed HTML exceeds max_html_bytes", 200)
    return data


REFRESH = re.compile(
    r"""(?is)<meta\b[^>]*http-equiv\s*=\s*['"]?refresh['"]?[^>]*content\s*=\s*['"][^'"]*?url\s*=\s*([^'">\s]+)"""
    r"""|<meta\b[^>]*content\s*=\s*['"][^'"]*?url\s*=\s*([^'">\s]+)[^>]*http-equiv\s*=\s*['"]?refresh['"]?"""
)


def allowed_host(url, cfg):
    return urlsplit(url).hostname in cfg.sources


def fetch(opener, row, cfg):
    url = row["url"]
    for _ in range(10):
        headers = {"User-Agent": cfg.agent, "Accept": "text/html, application/xhtml+xml",
                   "Accept-Encoding": "identity"}
        conditional = row["digest"] is not None and url == row["validator_url"]
        if conditional and row["etag"]:
            headers["If-None-Match"] = row["etag"]
        if conditional and row["last_modified"]:
            headers["If-Modified-Since"] = row["last_modified"]
        try:
            response = opener.open(Request(url, headers=headers), timeout=cfg.timeout)
        except HTTPError as exc:
            response = exc
        with response:
            code, h = response.status, response.headers
            if code in (301, 302, 303, 307, 308) and h.get("Location"):
                new = normalize(urljoin(url, h["Location"]))
                if not allowed_host(new, cfg):
                    raise FetchFailure(f"redirect outside source: {new}", code)
                url = new
                continue
            if code == 304 and ("If-None-Match" in headers or "If-Modified-Since" in headers):
                return code, url, h, None
            if code != 200:
                raise FetchFailure(f"HTTP {code}: {response.reason}", code,
                                   retry_after(h.get("Retry-After"), time.time()))
            if h.get_content_type() not in ("text/html", "application/xhtml+xml"):
                raise FetchFailure(f"not HTML: {h.get('Content-Type')}", code)
            html = body_bytes(response, cfg.max_bytes)
            refresh = refresh_target(html, h.get("Content-Type", ""), url)
            if refresh:
                if not allowed_host(refresh, cfg):
                    raise FetchFailure(f"refresh outside source: {refresh}", code)
                url = refresh
                row = dict(row)
                row["digest"] = None
                continue
            return code, url, h, html
    raise FetchFailure("too many HTTP redirects")


def decode_html(html, content_type):
    header = Message()
    header["Content-Type"] = content_type or "text/html"
    charset = header.get_content_charset()
    candidates = [charset] if charset else []
    candidates += ["utf-8", "cp1251"]
    seen = set()
    for encoding in candidates:
        if not encoding or encoding in seen:
            continue
        seen.add(encoding)
        try:
            return html.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            pass
    return html.decode("utf-8", errors="replace")


def refresh_target(html, content_type, base):
    if len(html) > 2500:
        return None
    text = decode_html(html, content_type)
    match = REFRESH.search(text)
    if not match:
        return None
    target = (match.group(1) or match.group(2) or "").strip()
    if not target:
        return None
    return normalize(urljoin(base, target))


DUE = """SELECT q.*, d.sha256 AS digest FROM queue q
LEFT JOIN documents d ON d.url=q.url LEFT JOIN cooldown c ON c.host=q.host
WHERE q.due<=? AND coalesce(c.until,0)<=? ORDER BY q.due, q.rowid LIMIT 1"""


def claim(db, cfg, cutoff, gate):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(DUE, (cutoff, time.time())).fetchone()
        if row is None:
            return None
        db.execute("UPDATE queue SET result='fetching', due=? WHERE url=?",
                   (time.time() + cfg.timeout + 30, row["url"]))
    with gate:
        with db:
            last_end, = db.execute("SELECT last_end FROM throttle WHERE id=1").fetchone()
            pause = max(0, last_end + cfg.delay - time.time())
            db.execute("UPDATE throttle SET last_end=? WHERE id=1", (time.time() + pause,))
    if pause:
        time.sleep(pause)
    return row


def finish(db, cfg, row, outcome):
    now = time.time()
    with db:
        if isinstance(outcome, Exception):
            status = getattr(outcome, "status", None)
            fails = row["failures"] + 1
            wait = min(cfg.retry * 2**min(fails - 1, 30), cfg.retry_cap)
            if status is not None and 400 <= status < 500 and status not in (408, 425, 429):
                wait = cfg.revisit
            after = getattr(outcome, "retry_after", 0)
            if after and status in (429, 503):
                db.execute("INSERT INTO cooldown VALUES(?,?) ON CONFLICT(host) DO UPDATE "
                           "SET until=max(until,excluded.until)", (row["host"], now + after))
            db.execute("UPDATE queue SET due=?,failures=?,checked_at=?,http_status=?,result=?,error=? "
                       "WHERE url=?", (now + max(wait, after), fails, int(now), status, "error",
                                       str(outcome)[:1000], row["url"]))
            return "error", row["url"]
        code, final, headers, html = outcome
        etag, modified = headers.get("ETag"), headers.get("Last-Modified")
        if code == 304:
            result = "not-modified"
            etag, modified = etag or row["etag"], modified or row["last_modified"]
        else:
            digest = hashlib.sha256(html).hexdigest()
            if digest == row["digest"]:
                result = "same-digest"
            else:
                result = "changed" if row["digest"] is not None else "new"
                db.execute("""INSERT INTO documents VALUES(?,?,?,?,?,?,?)
                    ON CONFLICT(url) DO UPDATE SET html=excluded.html, sha256=excluded.sha256,
                    fetched_at=excluded.fetched_at, final_url=excluded.final_url,
                    content_type=excluded.content_type""",
                           (row["url"], row["source"], html, digest, int(now), final,
                            headers["Content-Type"]))
        db.execute("""UPDATE queue SET due=?,failures=0,checked_at=?,http_status=?,result=?,
            error=NULL,validator_url=?,etag=?,last_modified=? WHERE url=?""",
                   (now + cfg.revisit, int(now), code, result, final, etag, modified, row["url"]))
        return result, row["url"]


def process_one(db, cfg, opener, cutoff, gate):
    row = claim(db, cfg, cutoff, gate)
    if row is None:
        return None
    try:
        outcome = fetch(opener, row, cfg)
    except (FetchFailure, OSError, EOFError, http.client.HTTPException, ValueError, zlib.error) as exc:
        outcome = exc
    return finish(db, cfg, row, outcome)


def crawl_loop(cfg, cutoff, gate, watch):
    with closing(sqlite3.connect(cfg.db, timeout=30)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        opener = build_opener(ManualRedirects)
        while True:
            outcome = process_one(db, cfg, opener, time.time() if watch else cutoff, gate)
            if outcome:
                print(*outcome, flush=True)
            elif not watch:
                break
            else:
                due, = db.execute("SELECT min(max(q.due,coalesce(c.until,0))) FROM queue q "
                                  "LEFT JOIN cooldown c ON c.host=q.host").fetchone()
                if due is None:
                    break
                time.sleep(max(0, min(60, due - time.time())))


def run(cfg):
    cfg.db.parent.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(cfg.db, timeout=30)) as db:
        initialize(db, cfg)
        db.execute("UPDATE queue SET due=0, result=NULL, error=NULL WHERE result='fetching'")
        db.commit()
    cutoff = time.time()
    gate = threading.Lock()
    if cfg.workers == 1:
        crawl_loop(cfg, cutoff, gate, cfg.watch)
    else:
        threads = [threading.Thread(target=crawl_loop, args=(cfg, cutoff, gate, cfg.watch), daemon=True)
                   for _ in range(cfg.workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    with closing(sqlite3.connect(cfg.db, timeout=30)) as db:
        errors, = db.execute("SELECT count(*) FROM queue WHERE failures>0").fetchone()
    print(f"Pending after errors: {errors}")
    return int(errors > 0)


class ArticleText(HTMLParser):
    VOID = set("area base br col embed hr img input link meta param source track wbr".split())
    SKIP_TAG = set("script style noscript template nav aside header footer figure form button".split())
    SKIP_CLASS = set("""navbox vertical-navbox sidebar infobox toc noprint noexport
                       mw-editsection navigation-not-searchable hatnote reference references
                       mw-references-wrap printfooter""".split())
    BLOCK = set("""address article blockquote br caption dd div dl dt h1 h2 h3 h4 h5 h6
                  hr li ol p pre section table td th tr ul""".split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = set((attr.get("class") or "").split())
        _, inside, hidden = self.stack[-1] if self.stack else (None, False, False)
        inside |= "mw-parser-output" in classes
        hidden |= bool(tag in self.SKIP_TAG or classes & self.SKIP_CLASS or "hidden" in attr
                       or attr.get("aria-hidden") == "true" or attr.get("role") == "navigation")
        if inside and not hidden and tag in self.BLOCK:
            self.text.append(" ")
        if tag not in self.VOID:
            self.stack.append((tag, inside, hidden))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            name, inside, hidden = self.stack[i]
            if name == tag:
                del self.stack[i:]
                if inside and not hidden and name in self.BLOCK:
                    self.text.append(" ")
                return

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_data(self, data):
        if self.stack and self.stack[-1][1] and not self.stack[-1][2]:
            self.text.append(data)


class PageText(HTMLParser):
    VOID = ArticleText.VOID
    SKIP_TAG = set("script style noscript template".split())
    BLOCK = ArticleText.BLOCK

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = []
        self.title = []

    def handle_starttag(self, tag, attrs):
        hidden = bool(self.stack and self.stack[-1][1]) or tag in self.SKIP_TAG
        if not hidden and tag in self.BLOCK:
            self.text.append(" ")
        if tag not in self.VOID:
            self.stack.append((tag, hidden))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            name, hidden = self.stack[i]
            if name == tag:
                del self.stack[i:]
                if not hidden and name in self.BLOCK:
                    self.text.append(" ")
                return

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_data(self, data):
        hidden = bool(self.stack and self.stack[-1][1])
        if self.stack and self.stack[-1][0] == "title" and not hidden:
            self.title.append(data)
        elif self.stack and not hidden:
            self.text.append(data)


def page_title(html, content_type):
    parser = PageText()
    parser.feed(decode_html(html, content_type))
    parser.close()
    return " ".join("".join(parser.title).split())


def extract(html, content_type, url=""):
    host = urlsplit(url).hostname or ""
    text_html = decode_html(html, content_type)
    if host.endswith("wikipedia.org") or host.endswith("wikisource.org") or "mw-parser-output" in text_html:
        parser = ArticleText()
        parser.feed(text_html)
        parser.close()
        text = " ".join("".join(parser.text).split())
        if not text:
            raise ValueError("no text inside .mw-parser-output")
        return text.encode("utf-8")
    parser = PageText()
    parser.feed(text_html)
    parser.close()
    text = " ".join("".join(parser.text).split())
    for marker in ("РУССКОЕ ПОЛЕ", "Родственные проекты:"):
        cut = text.find(marker)
        if cut >= 0:
            text = text[cut + len(marker):].strip()
            break
    for marker in ("Далее читайте", "ХРОНОС существует с"):
        cut = text.find(marker)
        if cut > 0:
            text = text[:cut].strip()
    if not text:
        raise ValueError("no text in HTML")
    return text.encode("utf-8")


def measure(path, stream):
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow("source url final_url fetched_at utc html_bytes text_utf8_bytes "
                    "html_sha256 text_sha256".split())
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for r in db.execute("SELECT * FROM documents ORDER BY url"):
            digest = hashlib.sha256(r["html"]).hexdigest()
            if digest != r["sha256"]:
                raise ValueError(f"{r['url']}: stored digest differs from HTML")
            text = extract(r["html"], r["content_type"], r["final_url"] or r["url"])
            utc = datetime.fromtimestamp(r["fetched_at"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            writer.writerow((r["source"], r["url"], r["final_url"], r["fetched_at"], utc,
                             len(r["html"]), len(text), digest, hashlib.sha256(text).hexdigest()))


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "measure":
        ap = argparse.ArgumentParser()
        ap.add_argument("database", type=Path)
        ap.add_argument("--output", type=Path)
        args = ap.parse_args(sys.argv[2:])
        with (args.output.open("w", encoding="utf-8", newline="") if args.output
              else nullcontext(sys.stdout)) as output:
            measure(args.database, output)
        return 0
    parser = argparse.ArgumentParser()
    parser.add_argument("config", metavar="CONFIG.yaml")
    args = parser.parse_args()
    try:
        return run(load_config(args.config))
    except KeyboardInterrupt:
        return 130
    except (ValueError, TypeError, KeyError, OSError, sqlite3.Error, yaml.YAMLError) as exc:
        print(f"crawler: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
