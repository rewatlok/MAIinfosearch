import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PYTHON = [sys.executable, "-B"]
TESTS = ROOT / "tests"
sys.path.insert(0, str(TESTS))
from compiler import compiler_env
from metrics import check_metrics

LABS = {
    "01": ("01-corpus", "stats", ["test_audit.py"]),
    "02": ("02-robot", None, ["test_robot.py", "test_hrono.py"]),
    "03": ("03-tokens", "tokstat", []),
    "04": ("04-stemming", "stemstat", ["quality/evaluate.py"]),
    "05": ("05-zipf", "zipf", ["check_zipf.py"]),
    "07": ("07-index", "index", ["check_index.py"]),
    "08": ("08-search", None, ["check.py"]),
}


def run(command):
    result = subprocess.run(command, capture_output=True, cwd=ROOT)
    output = (result.stdout + result.stderr).decode("utf-8", errors="replace").replace("\r\n", "\n").strip()
    if result.returncode:
        raise SystemExit("Ошибка: " + " ".join(map(str, command)) + "\n" + output)
    return output


def build():
    compiler_env()
    (ROOT / "bin").mkdir(exist_ok=True)
    shared = ["00-obshchee"]
    stems = shared + ["04-1-stemmer"]
    query = stems + ["08-1-zapros"]
    programs = {
        "stats": shared + ["01-razmer-korpusa"],
        "tokstat": shared + ["03-tokeny"],
        "stemstat": stems + ["04-2-osnovy"],
        "zipf": stems + ["05-cipf"],
        "index": stems + ["07-indeks"],
        "search": query + ["08-2-poisk"],
    }
    flags = ["cl", "/nologo", "/O2", "/W3", "/utf-8", "/D_CRT_SECURE_NO_WARNINGS"]
    with tempfile.TemporaryDirectory() as temp:
        objects = Path(temp)
        sources = sorted({name for names in programs.values() for name in names})
        run(flags + ["/std:c11", "/c", "/Fo:" + temp + "\\"] + [f"src/{s}.c" for s in sources])
        for name, modules in programs.items():
            args = [str(objects / (s + ".obj")) for s in modules]
            run(flags + ["/Fe:bin/" + name + ".exe"] + args)
        run(flags + ["/std:c++17", "/EHsc", "/Fo:" + temp + "\\", "/Fe:bin/labs.exe",
                     "tests/labs.cpp", "winsqlite3.lib"] + [str(objects / (s + ".obj")) for s in query])


def run_lab(number, standalone, record):
    name, program, scripts = LABS[number]
    folder = TESTS / name
    if standalone and number == "01":
        scripts = scripts + ["source-search/repeat.py"]
    if standalone and number == "08":
        program = "index"
    if program:
        corpus = f"tests/{name}/corpus"
        command = [f"bin/{program}.exe", corpus]
        if program == "index":
            command.append("tests/07-index/idx")
        elif program == "zipf":
            command.append("tests/05-zipf")
        output = run(command)
        record(f"[{program}]\n{output}")
        if program != "zipf":
            check_metrics(program, output, corpus)
    record(run(["bin/labs.exe", number]))
    for script in scripts:
        record(f"\n[{script}]")
        args = ["-v"] if script in ("test_robot.py", "test_hrono.py") else []
        record(run(PYTHON + [folder / script] + args))
    record("PASS")


def main():
    parser = argparse.ArgumentParser(description="Сборка и проверка лабораторных работ")
    parser.add_argument("lab", nargs="?", type=lambda s: s.zfill(2), choices=LABS)
    selected = parser.parse_args().lab
    os.chdir(ROOT)
    os.environ["PYTHONIOENCODING"] = "utf-8"
    summary = TESTS / "verification.txt"
    if not selected:
        summary.write_text("Сборка и автотесты. Python " + sys.version.split()[0] + "\n", encoding="utf-8")
    build()
    for number in [selected] if selected else LABS:
        folder = TESTS / LABS[number][0]
        with (folder / "results.txt").open("w", encoding="utf-8") as log:
            def record(text):
                print(text, flush=True)
                print(text, file=log)
                if not selected:
                    with summary.open("a", encoding="utf-8") as combined:
                        print(text, file=combined)

            record(f"ЛР {number} — {folder.name}")
            try:
                run_lab(number, bool(selected), record)
            except (Exception, SystemExit) as error:
                record(f"FAIL: {error}")
                raise
    if not selected:
        totals = f"C++: {len(LABS)}/{len(LABS)}\nPASS"
        print(totals)
        with summary.open("a", encoding="utf-8") as log:
            print(totals, file=log)


if __name__ == "__main__":
    main()
