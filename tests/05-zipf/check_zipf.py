from pathlib import Path


def check_csv(path, terms, tokens, c):
    count = 0
    total = 0
    singles = 0
    last = 0
    with Path(path).open(encoding="utf-8") as file:
        if file.readline().rstrip("\r\n") != "rank,freq,zipf":
            raise ValueError("CSV header")
        for line in file:
            cells = line.rstrip("\r\n").split(",")
            count += 1
            freq = int(cells[1])
            if len(cells) != 3 or int(cells[0]) != count or freq <= 0:
                raise ValueError("CSV rank/frequency")
            if count == 1:
                if freq != c:
                    raise ValueError("CSV rank/frequency")
            elif last < freq:
                raise ValueError("CSV rank/frequency")
            if abs(float(cells[2]) - c / count) > 0.0000501:
                raise ValueError("CSV C/r formula")
            if freq == 1:
                singles += 1
            last = freq
            total += freq
    if count != terms or total != tokens:
        raise ValueError("CSV/stem/token totals differ")
    return singles


if __name__ == "__main__":
    fixture = Path(__file__).resolve().parent / "05-2-tablica-cipfa.csv"
    if check_csv(fixture, 17, 20, 2) != 14:
        raise SystemExit("Zipf singletons mismatch")
    print("Учебный набор: 17 основ, 20 токенов, 14 единичных основ.")
    singles = check_csv(fixture.parent / "out" / fixture.name, 1515650, 161505432, 6710602)
    print(f"Полный корпус: 1515650 рангов, 161505432 вхождений, единичных основ: {singles}")
