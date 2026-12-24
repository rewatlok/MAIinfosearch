import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from corpus_audit import scan, words


def write_wiki(folder, number, title, body):
    url = "https://ru.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="")
    path = folder / f"p{number:09d}.txt"
    path.write_text(
        f"@url {url}\n@title {title}\n\n{body}\n",
        encoding="utf-8",
    )


def write_hrono(folder, number, title, url, body):
    path = folder / f"h{number:09d}.txt"
    path.write_text(
        f"@url {url}\n@title {title}\n\n{body}\n",
        encoding="utf-8",
    )


def read_totals(output):
    totals = {}
    text = (output / "01-2-proverka-korpusa.txt").read_text(encoding="utf-8")
    for line in text.splitlines():
        key, value = line.split("=", 1)
        totals[key] = value
    return totals


def main():
    samples = [
        ("123 42", 0),
        ("Москва́ 1812 СССР", 2),
        ("12km foo-bar", 3),
        ("x́y 3.14", 1),
    ]
    for text, expected in samples:
        assert words(text) == expected, text

    work = Path(tempfile.mkdtemp(prefix="infosearch-unit-"))
    try:
        folder = work / "fixture"
        output = work / "result"
        folder.mkdir()

        write_wiki(folder, 1, "Порог", "сло́во " * 2000)
        write_wiki(folder, 2, "Отдельные цифры", ("год " * 1999) + ("1776 " * 500))
        write_wiki(folder, 3, "Иное название", "сло́во " * 2000)
        write_wiki(folder, 4, "Порог", "другое " * 2001)
        (folder / "p000000005.txt").write_text("неполный документ", encoding="utf-8")
        write_hrono(
            folder,
            1,
            "Брестский мир",
            "http://hrono.ru/dokum/brest.php",
            "слово " * 2000,
        )
        write_hrono(
            folder,
            2,
            "Чужой адрес",
            "http://example.org/page.php",
            "слово " * 2000,
        )

        bad = [row.split("\t") for row in scan(folder, output, 2000)]
        totals = read_totals(output)

        assert totals["valid"] == "2"
        assert totals["rejected"] == "5"
        assert totals["min_words"] == "2000"
        assert totals["total_words"] == "4000"

        reasons = [row[2] for row in bad]
        assert reasons == ["metadata", "short", "duplicate", "duplicate", "format"]
        assert bad[1][1] == "1999"
        print("Unicode length, uniqueness, format and Chronos URL tests passed")
    finally:
        shutil.rmtree(work)


if __name__ == "__main__":
    main()
