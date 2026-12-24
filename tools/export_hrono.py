import hashlib
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "robot"))
sys.path.insert(0, str(ROOT / "tools"))
from corpus_audit import words
from robot import extract, page_title

DB = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\rewat\AppData\Local\Temp\mai-ir-hrono\hrono.sqlite3")
OUT = ROOT / "corpus" / "docs"
THRESHOLD = 2000


def clean_title(title, url):
    title = " ".join(title.replace("\t", " ").split())
    if not title:
        title = url.rsplit("/", 1)[-1]
    return title


def wiki_titles(folder):
    titles = set()
    for path in folder.glob("p*.txt"):
        line = path.read_text(encoding="utf-8").splitlines()[1]
        if line.startswith("@title "):
            titles.add(line[7:])
    return titles


def unique_title(title, url, seen):
    if title not in seen:
        return title
    marked = f"{title} (Хронос)"
    if marked not in seen:
        return marked
    return f"{title} ({url.split('hrono.ru/', 1)[-1]})"


def export(db_path, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    seen_url = set()
    seen_body = set()
    seen_title = wiki_titles(out_dir)
    kept = 0
    skipped = 0
    for row in db.execute("SELECT url, final_url, html, content_type FROM documents ORDER BY url"):
        url = row["final_url"] or row["url"]
        if not url.startswith(("http://hrono.ru/", "https://hrono.ru/", "http://www.hrono.ru/", "https://www.hrono.ru/")):
            skipped += 1
            continue
        try:
            text = extract(row["html"], row["content_type"], url).decode("utf-8")
            title = clean_title(page_title(row["html"], row["content_type"]), url)
        except Exception:
            skipped += 1
            continue
        body = text.strip() + "\n"
        if words(body) < THRESHOLD:
            skipped += 1
            continue
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        if url in seen_url or digest in seen_body:
            skipped += 1
            continue
        title = unique_title(title, url, seen_title)
        if title in seen_title:
            skipped += 1
            continue
        kept += 1
        name = f"h{kept:09d}.txt"
        (out_dir / name).write_text(
            f"@url {url}\n@title {title}\n\n{body}",
            encoding="utf-8",
            newline="\n",
        )
        seen_url.add(url)
        seen_body.add(digest)
        seen_title.add(title)
    db.close()
    return kept, skipped


def main():
    kept, skipped = export(DB, OUT)
    print(f"kept={kept} skipped={skipped}")


if __name__ == "__main__":
    main()
