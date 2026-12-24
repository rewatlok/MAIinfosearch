import struct
import unicodedata
from pathlib import Path


def read_u16(file):
    data = file.read(2)
    if len(data) != 2:
        raise ValueError("truncated index string")
    return struct.unpack("<H", data)[0]


def read_u32(file):
    data = file.read(4)
    if len(data) != 4:
        raise ValueError("truncated index number")
    return struct.unpack("<I", data)[0]


def read_string(file):
    size = read_u16(file)
    data = file.read(size)
    if len(data) != size:
        raise ValueError("truncated index string")
    return data.decode("utf-8")


def read_header(file, magic, count):
    got = file.read(4)
    if got != magic or read_u32(file) != count:
        raise ValueError("invalid " + magic.decode("ascii") + " header")


def check_index(idx, manifest, docs, terms):
    idx = Path(idx)
    with (idx / "docs.bin").open("rb") as file, Path(manifest).open(encoding="utf-8") as table:
        read_header(file, b"DOCS", docs)
        table.readline()
        for i in range(docs):
            cells = table.readline().rstrip("\r\n").split("\t")
            doc_id = read_u32(file)
            title = read_string(file)
            url = read_string(file)
            if doc_id != i or unicodedata.normalize("NFC", title) != cells[4] or url != cells[5]:
                raise ValueError("direct index differs from corpus at " + cells[0])
        if table.readline() or file.read(1):
            raise ValueError("trailing documents")
    with (idx / "terms.bin").open("rb") as file:
        read_header(file, b"TERM", terms)
        if read_u32(file) != 0:
            raise ValueError("TERM flags")
        previous = ""
        for _ in range(terms):
            term = read_string(file)
            if previous >= term:
                raise ValueError("term order")
            previous = term
            count = read_u32(file)
            if count <= 0 or count > docs:
                raise ValueError("posting count")
            last = -1
            for _ in range(count):
                doc_id = read_u32(file)
                if doc_id <= last or doc_id >= docs:
                    raise ValueError("posting ID")
                last = doc_id
        if file.read(1):
            raise ValueError("trailing terms")


if __name__ == "__main__":
    fixture = Path(__file__).resolve().parent / "idx"
    with (fixture / "docs.bin").open("rb") as file:
        read_header(file, b"DOCS", 5)
    with (fixture / "terms.bin").open("rb") as file:
        read_header(file, b"TERM", 17)
    if Path("idx").is_dir():
        check_index("idx", "tests/01-corpus/out/01-1-spisok-dokumentov.tsv", 35037, 1515650)
        print("Полный индекс: 35037 документов, 1515650 основ. OK")
    else:
        print("Без idx: проверен только учебный индекс.")
