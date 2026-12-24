import csv
import json
import sys
import subprocess
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from compiler import compiler_env

SRC = HERE.parents[2] / "src"
FLAGS = ["cl", "/nologo", "/O2", "/utf-8", "/std:c11", "/D_CRT_SECURE_NO_WARNINGS", f"/I{SRC}"]


def compile_program(folder, sources, exe):
    result = subprocess.run(FLAGS + ["/Fe:" + exe] + sources, cwd=folder, capture_output=True, text=True)
    if result.returncode:
        print(result.stdout)
        print(result.stderr)
        raise SystemExit("не собралось: " + exe)


def search(mode, work, queries):
    folder = work / mode
    folder.mkdir()
    stem = str(HERE / "exact.c" if mode == "exact" else SRC / "04-1-stemmer.c")
    compile_program(folder, [str(SRC / "07-indeks.c"), str(SRC / "00-obshchee.c"), stem], "index.exe")
    compile_program(folder, [str(SRC / "08-2-poisk.c"), str(SRC / "00-obshchee.c"), stem, str(SRC / "08-1-zapros.c")], "search.exe")
    subprocess.run([str(folder / "index.exe"), str(work / "docs"), "idx"], cwd=folder, check=True, capture_output=True)
    done = subprocess.run([str(folder / "search.exe"), "idx"], cwd=folder, input=queries, check=True, capture_output=True)
    return done.stdout.decode("utf-8").replace("\r\n", "\n")


def titles_by_query(output):
    found = {}
    query = None
    for line in output.splitlines():
        if line.startswith("QUERY "):
            query = line[6:]
            found[query] = []
        elif line.startswith("DOC "):
            found[query].append(line[4:].split("\t")[0])
    return found


def main():
    compiler_env()

    docs = json.loads((HERE / "fixtures" / "passages.json").read_text(encoding="utf-8"))
    with (HERE / "fixtures" / "queries.tsv").open(encoding="utf-8", newline="") as file:
        queries = list(csv.DictReader(file, delimiter="\t"))
    with (HERE / "fixtures" / "qrels.tsv").open(encoding="utf-8", newline="") as file:
        marks = list(csv.DictReader(file, delimiter="\t"))

    need = {}
    for mark in marks:
        need[(mark["qid"], mark["docid"])] = mark["relevant"] == "1"

    work = Path(tempfile.mkdtemp(prefix="stem-check-"))
    (work / "docs").mkdir()
    for doc in docs:
        (work / "docs" / (doc["id"] + ".txt")).write_text(
            f"@url {doc['url']}\n@title {doc['title']}\n\n{doc['text']}\n", encoding="utf-8"
        )
    query_text = "\n".join(item["query"] for item in queries) + "\n"

    totals = {}
    for mode, label in (("exact", "Без стемминга"), ("stem", "Со стеммингом")):
        print(label)
        found = titles_by_query(search(mode, work, query_text.encode("utf-8")))
        yes = extra = miss = 0
        for item in queries:
            print("  Запрос:", item["query"])
            got = found[item["query"]]
            if got:
                for title in got:
                    print("   ", title)
            else:
                print("    ничего не найдено")
            for doc in docs:
                wanted = need[(item["qid"], doc["id"])]
                hit = doc["title"] in got
                if wanted and hit:
                    yes += 1
                elif hit:
                    extra += 1
                elif wanted:
                    miss += 1
        print(f"  Нужных найдено: {yes}")
        print(f"  Лишних найдено: {extra}")
        print(f"  Нужных пропущено: {miss}")
        print(f"  Точность: {yes}/{yes + extra}")
        print(f"  Полнота: {yes}/{yes + miss}")
        print()
        totals[mode] = (yes, extra, miss)

    if totals["exact"] != (3, 0, 4) or totals["stem"] != (6, 1, 1):
        raise SystemExit("числа не совпали с отчётом")
    print("PASS")


if __name__ == "__main__":
    results = HERE / "results.txt"
    try:
        with results.open("w", encoding="utf-8") as file, redirect_stdout(file):
            main()
    finally:
        print(results.read_text(encoding="utf-8"), end="")
