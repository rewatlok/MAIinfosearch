import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
QUERIES = ["история", "(история || летопись) !война", "!(в && и) || (история && (город || год))"]
ROUNDS = 21


def search(index, queries):
    return subprocess.run([str(ROOT / "bin/search.exe"), index], cwd=ROOT,
                          input=queries, check=True, capture_output=True, timeout=300).stdout


def check_fixture():
    idx = "tests/07-index/idx"
    output = search(idx, (HERE / "queries.txt").read_bytes())
    if output != (HERE / "expected.txt").read_bytes():
        raise SystemExit("Выдача отличается от tests/08-search/expected.txt")
    print("6 запросов: побайтовое совпадение с expected.txt")
    query = "московский авиационный институт"
    answer = search(idx, (query + "\n").encode()).decode().splitlines()
    if answer != ["QUERY " + query, "COUNT 1", "DOC Московский авиационный институт\thttps://example.test/a1", "END"]:
        raise SystemExit("Ошибка неявного И для трёх слов")
    print("Дополнительный запрос\n" + "\n".join(answer))


def bench(index, output):
    if not output.is_absolute():
        output = ROOT / output
    text = (("\n".join(QUERIES) + "\n") * (ROUNDS + 1)).encode("utf-8")
    done = subprocess.run(
        [str(ROOT / "bin" / "search.exe"), index],
        cwd=ROOT,
        input=text,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=180,
    )
    if done.returncode:
        raise SystemExit("Search failed")
    rows = done.stderr.decode("utf-8").strip().splitlines()
    if len(rows) != (ROUNDS + 1) * len(QUERIES):
        raise SystemExit("Unexpected timing count")
    lines = ["query\trepeats\tmedian_ms\tsamples_ms"]
    for i, query in enumerate(QUERIES):
        samples = []
        for round_no in range(1, ROUNDS + 1):
            row = rows[round_no * len(QUERIES) + i]
            match = re.fullmatch(r"MS ([0-9.]+)\t(.+)", row)
            if match is None or match.group(2) != query:
                raise SystemExit("Unexpected measurement: " + row)
            samples.append(float(match.group(1)))
        median = sorted(samples)[ROUNDS // 2]
        lines.append(
            "\t".join(
                [
                    query,
                    str(ROUNDS),
                    f"{median:.3f}",
                    " ".join(f"{sample:.3f}" for sample in samples),
                ]
            )
        )
    output.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\r\n")
    print("\n".join(lines))


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "bench":
        index = sys.argv[2] if len(sys.argv) > 2 else "idx"
        output = Path(sys.argv[3]) if len(sys.argv) > 3 else HERE / "08-vremya-poiska.tsv"
        bench(index, output)
        return
    check_fixture()
    if (ROOT / "idx").is_dir():
        body = search("idx", "история\nистория && !история\n".encode("utf-8")).decode()
        counts = re.findall(r"(?m)^COUNT (\d+)\r?$", body)
        if len(counts) != 2 or int(counts[0]) <= 0 or counts[1] != "0":
            raise SystemExit("Full-index control query failed")
        count = search("idx", "реформа 1861\n".encode()).decode().splitlines()[1]
        if count != "COUNT 907":
            raise SystemExit("реформа 1861: " + count)
        print("реформа 1861: " + count)
    else:
        print("Без idx: проверка полного индекса пропущена.")


if __name__ == "__main__":
    main()
