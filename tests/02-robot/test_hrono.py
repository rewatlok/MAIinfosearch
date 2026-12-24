import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "robot"))
sys.path.insert(0, str(ROOT / "tools"))

from export_hrono import export, unique_title
from robot import extract, load_config, page_title, seeds


HRONO_HTML = """
<html>
<head><title>Брестский мир</title></head>
<body>
<p>РУССКОЕ ПОЛЕ</p>
<p>Текст договора о мире.</p>
<p>Далее читайте другие документы.</p>
</body>
</html>
""".encode("utf-8")

WIKI_HTML = """
<div class="mw-parser-output">
<p>Текст статьи Википедии.</p>
</div>
""".encode("utf-8")


def long_page(title, words):
    body = " ".join(["слово"] * words)
    html = (
        "<html><head><title>"
        + title
        + "</title></head><body><p>РУССКОЕ ПОЛЕ</p><p>"
        + body
        + "</p><p>ХРОНОС существует с 2000 года</p></body></html>"
    )
    return html.encode("utf-8")


class SitemapHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = self.server.pages[self.path]
        self.send_response(200)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class HronoTests(unittest.TestCase):
    def test_hrono_config_uses_sitemaps(self):
        config = load_config(ROOT / "robot" / "hrono.yaml")
        self.assertEqual(config.sources["hrono.ru"], "Хронос")
        self.assertEqual(config.sources["www.hrono.ru"], "Хронос")
        self.assertGreaterEqual(len(config.sitemaps), 1)
        self.assertEqual(config.urls, [])
        self.assertGreater(config.delay, 0)

    def test_extract_keeps_hrono_text_and_drops_site_chrome(self):
        text = extract(HRONO_HTML, "text/html; charset=utf-8", "http://hrono.ru/dokum/brest.php")
        self.assertEqual(text.decode("utf-8"), "Текст договора о мире.")
        self.assertEqual(page_title(HRONO_HTML, "text/html; charset=utf-8"), "Брестский мир")

    def test_extract_keeps_wikipedia_article_text(self):
        text = extract(WIKI_HTML, "text/html; charset=utf-8", "https://ru.wikipedia.org/wiki/Test")
        self.assertEqual(text.decode("utf-8"), "Текст статьи Википедии.")

    def test_sitemap_gives_only_source_urls(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), SitemapHandler)
        port = server.server_port
        page = f"http://127.0.0.1:{port}/page.php"
        sitemap = (
            '<?xml version="1.0"?>'
            "<urlset>"
            f"<url><loc>{page}</loc></url>"
            f"<url><loc>{page}</loc></url>"
            "</urlset>"
        ).encode("utf-8")
        server.pages = {"/sitemap.xml": sitemap}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        config_path = folder / "sitemap.yaml"
        config_path.write_text(
            "db:\n"
            "  path: crawl.sqlite3\n"
            "logic:\n"
            "  delay_seconds: 0\n"
            "  revisit_seconds: 60\n"
            "  sources:\n"
            "    127.0.0.1: Хронос\n"
            "  sitemaps:\n"
            f"    - 'http://127.0.0.1:{port}/sitemap.xml'\n",
            encoding="utf-8",
        )
        found = list(seeds(load_config(config_path)))
        self.assertEqual(found, [(page, "Хронос"), (page, "Хронос")])

    def test_foreign_sitemap_url_is_rejected(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), SitemapHandler)
        sitemap = (
            '<?xml version="1.0"?>'
            "<urlset><url><loc>http://example.org/page.php</loc></url></urlset>"
        ).encode("utf-8")
        server.pages = {"/sitemap.xml": sitemap}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        config_path = folder / "sitemap.yaml"
        config_path.write_text(
            "db:\n"
            "  path: crawl.sqlite3\n"
            "logic:\n"
            "  delay_seconds: 0\n"
            "  revisit_seconds: 60\n"
            "  sources:\n"
            "    127.0.0.1: Хронос\n"
            "  sitemaps:\n"
            f"    - 'http://127.0.0.1:{server.server_port}/sitemap.xml'\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            list(seeds(load_config(config_path)))

    def test_title_gets_hrono_mark_when_wikipedia_has_same_title(self):
        seen = {"Брестский мир"}
        title = unique_title("Брестский мир", "http://hrono.ru/dokum/brest.php", seen)
        self.assertEqual(title, "Брестский мир (Хронос)")

    def test_export_keeps_long_hrono_page_and_skips_the_rest(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        db_path = folder / "crawl.sqlite3"
        out_dir = folder / "docs"
        out_dir.mkdir()
        (out_dir / "p000000001.txt").write_text(
            "@url https://ru.wikipedia.org/wiki/Брестский_мир\n"
            "@title Брестский мир\n"
            "\n"
            "статья википедии\n",
            encoding="utf-8",
        )

        db = sqlite3.connect(db_path)
        db.execute(
            "CREATE TABLE documents ("
            "url TEXT PRIMARY KEY, final_url TEXT, html BLOB, content_type TEXT)"
        )
        rows = [
            ("http://hrono.ru/long.php", long_page("Брестский мир", 2000)),
            ("http://hrono.ru/short.php", long_page("Короткая", 10)),
            ("http://example.org/other.php", long_page("Чужой сайт", 2000)),
        ]
        for url, html in rows:
            db.execute(
                "INSERT INTO documents(url, final_url, html, content_type) VALUES (?, ?, ?, ?)",
                (url, url, html, "text/html; charset=utf-8"),
            )
        db.commit()
        db.close()

        kept, skipped = export(db_path, out_dir)
        self.assertEqual(kept, 1)
        self.assertEqual(skipped, 2)

        saved = (out_dir / "h000000001.txt").read_text(encoding="utf-8")
        self.assertTrue(saved.startswith("@url http://hrono.ru/long.php\n"))
        self.assertIn("@title Брестский мир (Хронос)\n", saved)
        self.assertIn("слово слово", saved)
        self.assertFalse((out_dir / "h000000002.txt").exists())


if __name__ == "__main__":
    unittest.main()
