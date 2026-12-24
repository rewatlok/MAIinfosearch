import re
from pathlib import Path

def check_metrics(program, output, corpus):
    values = []
    for line in output.splitlines():
        match = re.search(r":\s*([0-9.]+)$", line)
        if match is None:
            raise SystemExit("Unexpected metric: " + line)
        values.append(match.group(1))
    if program == "stats":
        size = sum(p.stat().st_size for p in Path(corpus).glob("*.txt") if p.is_file())
        if values[:2] != ["5", str(size)]:
            raise SystemExit("Fixture size mismatch")
    if program == "tokstat" and values[:4] != ["5", "20", "2", "5"]:
        raise SystemExit("Token count mismatch")
    if program == "stemstat" and values[3:4] != ["17"]:
        raise SystemExit("Stem count mismatch")
    if program == "index" and values[:2] != ["5", "17"]:
        raise SystemExit("Index count mismatch")
