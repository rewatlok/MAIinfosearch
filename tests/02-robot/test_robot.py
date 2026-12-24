import csv
import gzip
import hashlib
import io
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

ROBOT = Path(__file__).resolve().parents[2] / "robot"
sys.path.insert(0, str(ROBOT))
from robot import extract, initialize, load_config, measure, normalize, seeds


BODY = '<div class="mw-parser-output"><p>A &amp; Б</p></div>\r\n'.encode()
LAST = "Tue, 01 Jan 2019 00:00:00 GMT"


def reply(body=BODY, code=200, **headers):
    return code, {"Content-Type": "text/html; charset=utf-8", "Content-Length": str(len(body)),
                  **headers}, body


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        requests = self.server.requests.setdefault(self.path, [])
        requests.append((self.headers, time.monotonic()))
        code, headers, body = self.server.answer(self.path, len(requests))
        try:
            self.send_response(code)
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def log_message(self, *args):
        pass


class RobotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.db = self.base / "crawl.db"
        self.yaml = self.base / "config.yaml"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        self.server.requests = {}
        self.server.answer = lambda path, n: reply()
        threading.Thread(target=self.server.serve_forever,
                         kwargs={"poll_interval": .025}, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        port = self.server.server_port
        self.a, self.b = f"http://127.0.0.1:{port}", f"http://localhost:{port}"
        self.logic = {"urls": [self.a + "/one"], "sources": {"127.0.0.1": "Википедия",
                      "localhost": "Хронос"}, "delay_seconds": 0, "revisit_seconds": 3600,
                      "timeout_seconds": 5, "retry_seconds": 10, "retry_max_seconds": 20}

    def start(self):
        self.yaml.write_text(yaml.safe_dump({"logic": self.logic, "db": {"path": self.db.name}},
                                            allow_unicode=True), encoding="utf-8")
        return subprocess.Popen([sys.executable, "-B", str(ROBOT / "robot.py"), str(self.yaml)],
                                cwd=self.base, env={**os.environ, "NO_PROXY": "*",
                                "no_proxy": "*", "PYTHONIOENCODING": "utf-8"},
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def crawl(self, expected=0):
        with self.start() as proc:
            out, err = proc.communicate(timeout=15)
            self.assertEqual(proc.returncode, expected, (out, err))

    def sql(self, stmt, *args):
        with closing(sqlite3.connect(self.db)) as db, db:
            return db.execute(stmt, args).fetchall()

    def due(self):
        self.sql("UPDATE queue SET due=0")

    def forbid_document_writes(self):
        for verb in ("INSERT", "UPDATE", "DELETE"):
            self.sql(f"CREATE TRIGGER forbid_{verb} BEFORE {verb} ON documents "
                     "BEGIN SELECT RAISE(FAIL,'unchanged document written'); END")

    def test_kill_during_second_document_then_resume_from_same_url(self):
        self.logic["urls"] += [self.b + "/two", self.a + "/three"]
        entered, release = threading.Event(), threading.Event()

        def answer(path, n):
            if path == "/two" and n == 1:
                entered.set()
                release.wait(timeout=12)
            return reply(path.encode())

        self.server.answer = answer
        with self.start() as proc:
            try:
                self.assertTrue(entered.wait(8), "second URL was not reached")
                self.assertEqual(self.sql("SELECT count(*) FROM documents"), [(1,)])
            finally:
                proc.kill()
                proc.communicate(timeout=5)
                release.set()
        self.crawl()
        self.crawl()
        self.assertEqual({k: len(v) for k, v in self.server.requests.items()},
                         {"/one": 1, "/two": 2, "/three": 1})
        self.assertEqual(self.sql("SELECT source,html FROM documents ORDER BY rowid"),
                         [("Википедия", b"/one"), ("Хронос", b"/two"), ("Википедия", b"/three")])

    def test_304_with_both_validators_no_snapshot_write(self):
        self.server.answer = lambda path, n: (reply(**{"ETag": '"v1"', "Last-Modified": LAST})
                                              if n == 1 else reply(b"", 304, ETag='"v2"'))
        self.crawl()
        original = self.sql("SELECT * FROM documents")
        self.forbid_document_writes()
        self.due()
        self.crawl()
        headers = self.server.requests["/one"][1][0]
        self.assertEqual((headers["If-None-Match"], headers["If-Modified-Since"]), ('"v1"', LAST))
        self.assertEqual(self.sql("SELECT * FROM documents"), original)
        self.assertEqual(self.sql("SELECT http_status,result,etag,last_modified FROM queue"),
                         [(304, "not-modified", '"v2"', LAST)])

    def test_200_same_digest_then_changed_raw_html_and_timestamp(self):
        changed = BODY + b"<!-- changed bytes, same visible text -->"
        responses = [reply(gzip.compress(BODY), **{"Content-Encoding": "gzip", "ETag": '"1"'}),
                     reply(BODY), reply(changed)]
        self.server.answer = lambda path, n: responses[n - 1]
        before = int(time.time())
        self.crawl()
        [(html, digest, stamp)] = self.sql("SELECT html,sha256,fetched_at FROM documents")
        self.assertTrue(before <= stamp <= int(time.time()))
        self.assertEqual((html, digest), (BODY, hashlib.sha256(BODY).hexdigest()))
        self.forbid_document_writes()
        self.due()
        self.crawl()
        self.assertEqual(self.sql("SELECT result,etag FROM queue"), [("same-digest", None)])
        self.assertEqual(self.sql("SELECT fetched_at FROM documents"), [(stamp,)])
        for verb in ("INSERT", "UPDATE", "DELETE"):
            self.sql(f"DROP TRIGGER forbid_{verb}")
        self.sql("UPDATE documents SET fetched_at=1")
        self.due()
        before = int(time.time())
        self.crawl()
        self.assertNotIn("If-None-Match", self.server.requests["/one"][2][0])
        [(html, digest, stamp)] = self.sql("SELECT html,sha256,fetched_at FROM documents")
        self.assertEqual((html, digest), (changed, hashlib.sha256(changed).hexdigest()))
        self.assertTrue(before <= stamp <= int(time.time()))
        self.assertEqual(self.sql("SELECT result FROM queue"), [("changed",)])

    def test_retry_after_503_keeps_snapshot_and_allows_other_source(self):
        self.server.answer = lambda p, n: (reply(b"busy", 503, **{"Retry-After": "120"})
                                           if p == "/one" and n == 2 else reply())
        self.crawl()
        snapshot = self.sql("SELECT * FROM documents")
        self.due()
        self.logic["urls"] += [self.a + "/paused", self.b + "/ok"]
        self.crawl(1)
        self.assertEqual(self.sql("SELECT * FROM documents WHERE url=?", self.a + "/one"), snapshot)
        [(delay, errors, status)] = self.sql("SELECT due-checked_at,failures,http_status FROM queue "
                                             "WHERE url=?", self.a + "/one")
        self.assertGreaterEqual(delay, 120)
        self.assertEqual((errors, status), (1, 503))
        self.assertIn("/ok", self.server.requests)
        self.assertNotIn("/paused", self.server.requests)
        self.crawl(1)
        self.assertEqual(len(self.server.requests["/one"]), 2)
        self.sql("UPDATE cooldown SET until=0")
        self.sql("UPDATE queue SET due=0 WHERE failures>0")
        self.crawl()
        self.assertEqual(len(self.server.requests["/one"]), 3)
        self.assertIn("/paused", self.server.requests)
        self.assertEqual(self.sql("SELECT sum(failures),count(*) FROM queue"), [(0, 3)])

    def test_incomplete_200_is_retried_without_storing_partial_html(self):
        self.server.answer = lambda p, n: (reply(b"cut", **{"Content-Length": "200"})
                                           if n == 1 else reply())
        self.crawl(1)
        self.assertEqual(self.sql("SELECT * FROM documents"), [])
        self.assertEqual(self.sql("SELECT failures FROM queue"), [(1,)])
        self.due()
        self.crawl()
        self.assertEqual(self.sql("SELECT html FROM documents"), [(BODY,)])

    def test_watch_automatically_revisits_and_respects_delay(self):
        self.logic.update(watch=True, revisit_seconds=.12, delay_seconds=.06)
        self.logic["urls"].append(self.b + "/two")
        revisited = threading.Event()

        def answer(path, n):
            if path == "/one" and n == 2:
                revisited.set()
            return reply()

        self.server.answer = answer
        with self.start() as proc:
            try:
                self.assertTrue(revisited.wait(8))
            finally:
                proc.kill()
                proc.communicate(timeout=5)
        first, second = self.server.requests["/one"][:2]
        self.assertGreaterEqual(second[1] - first[1], .11)
        self.assertGreaterEqual(self.server.requests["/two"][0][1] - first[1], .05)

    def test_normalization_manifest_duplicates_and_named_sources(self):
        del self.logic["urls"]
        self.logic["manifest"] = "manifest.tsv"
        (self.base / "manifest.tsv").write_text(
            "title\turl\n" + f'A\t{self.a}/x/../%7eone#top\nА\t{self.a}/~one\nB\t{self.b}/two\n',
            encoding="utf-8-sig")
        self.crawl()
        self.assertEqual(self.sql("SELECT source,url FROM documents ORDER BY rowid"),
                         [("Википедия", self.a + "/~one"), ("Хронос", self.b + "/two")])
        self.assertEqual(normalize("HTTPS://ExAmple.Org:443/é/%2f?q=b%26c&a=1#x"),
                         "https://example.org/%C3%A9/%2F?q=b%26c&a=1")

    def test_extraction_skips_site_chrome_and_preserves_inline_words(self):
        html = ('<header>menu</header><div class="mw-parser-output"><p>Б<i>ук</i>ва &amp; ё</p>'
                '<div class="navbox"><p>skip</p></div><p>ещё<br>раз</p></div><p>footer</p>')
        self.assertEqual(extract(html.encode(), "text/html"), "Буква & ё ещё раз".encode())

    def test_portable_evidence_matches_all_recorded_measurements_and_sample_urls(self):
        buf = io.StringIO()
        measure(ROBOT / "snapshots.sqlite3", buf)
        self.assertEqual(buf.getvalue(), (ROBOT / "measurements.tsv").read_text(encoding="utf-8"))
        rows = list(csv.DictReader(io.StringIO(buf.getvalue()), delimiter="\t"))
        self.assertEqual({(r["url"], r["source"]) for r in rows},
                         set(seeds(load_config(ROBOT / "sample.yaml"))))
        self.assertEqual(len(rows), 2)

    def test_entire_manifest_imports_offline_without_loss(self):
        cfg = load_config(ROBOT / "full.yaml")
        if not cfg.manifest.is_file():
            self.skipTest("full manifest not installed")
        with cfg.manifest.open(encoding="utf-8-sig", newline="") as stream:
            expected = {normalize(row["url"]) for row in csv.DictReader(
                stream, delimiter="\t", quoting=csv.QUOTE_NONE)}
        with closing(sqlite3.connect(":memory:")) as db:
            initialize(db, cfg)
            self.assertEqual({r[0] for r in db.execute("SELECT url FROM queue")}, expected)
            self.assertEqual({r[0] for r in db.execute("SELECT DISTINCT source FROM queue")},
                             set(cfg.sources.values()))
            self.assertEqual(db.execute("SELECT count(*) FROM documents").fetchone()[0], 0)
        self.assertTrue({u for u, _ in seeds(load_config(ROBOT / "sample.yaml"))} <= expected)


if __name__ == "__main__":
    unittest.main()
