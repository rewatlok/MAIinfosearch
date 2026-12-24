import json
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITES = [
    ("ru.wikipedia.org", "Википедия"),
    ("hrono.ru", "Хронос"),
]


def wiki_search(query):
    url = (
        "https://ru.wikipedia.org/w/api.php?action=query&list=search"
        "&srnamespace=0&srlimit=5&format=json&utf8=1&srsearch="
        + urllib.parse.quote(query)
    )
    request = urllib.request.Request(url, headers={"User-Agent": "MAI-IR-LabSearch/1.0"})
    last = None
    for _ in range(3):
        with urllib.request.urlopen(request, timeout=30) as reply:
            data = json.loads(reply.read().decode("utf-8"))
        if "query" in data:
            return [hit["title"] for hit in data["query"]["search"]]
        last = data
    raise SystemExit("Википедия не вернула выдачу: " + json.dumps(last, ensure_ascii=False)[:300])


def saved_titles(item, site):
    for source in item["sources"]:
        if source["site"] == site:
            return [hit["title"] for hit in source["top"]]
    return []


def main():
    saved = json.loads((HERE / "top5.json").read_text(encoding="utf-8"))
    same = 0
    total = 0
    for item in saved:
        print("Запрос:", item["query"])
        print("  Википедия")
        titles = wiki_search(item["query"])
        old = saved_titles(item, "ru.wikipedia.org")
        for number, title in enumerate(titles, 1):
            print("   ", str(number) + ".", title)
            total += 1
            if number <= len(old) and title == old[number - 1]:
                same += 1
        print("  Хронос, Google site:hrono.ru")
        print("   ", item["sources"][1]["search_url"])
        for hit in item["sources"][1]["top"]:
            print("   ", str(hit["rank"]) + ".", hit["title"])
        print()
    print("Совпало с сохранённой выдачей Википедии:", str(same) + "/" + str(total))
    print("Выдача Google по Хроносу сохранена в top5.json: скрипт Google не отдаёт HTML результатов.")


if __name__ == "__main__":
    main()
