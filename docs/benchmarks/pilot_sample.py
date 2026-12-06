"""Sample decision dates from an ordered calendar without reading market outcomes."""

import argparse
from datetime import date
from hashlib import sha256
from pathlib import Path


def draw(sessions: tuple[date, ...], count: int, seed: int, debate_seed: int) -> tuple[bytes, bytes]:
    if tuple(sorted(set(sessions))) != sessions:
        raise ValueError("Supply unique exchange sessions in chronological order")
    if count < 25:
        raise ValueError("The pilot requires at least 25 decisions for the debate subset")
    # The forecast uses closes at t+1 and t+2. Reserve the last two sessions
    # for labels and keep decision/label windows disjoint.
    gap = 3
    compressed_size = len(sessions) - 2 - (gap - 1) * (count - 1)
    if compressed_size < count:
        raise ValueError("The calendar cannot fit the requested sample with non-overlapping labels")

    def ranked(indices: range, draw_seed: int) -> list[int]:
        return sorted(indices, key=lambda i: sha256(f"amlis-pilot-v1:{draw_seed}:{i}".encode()).digest())

    compressed = sorted(ranked(range(compressed_size), seed)[:count])
    decisions = tuple(sessions[index + j * (gap - 1)] for j, index in enumerate(compressed))
    debate = tuple(decisions[i] for i in sorted(ranked(range(count), debate_seed)[:25]))
    return (
        "".join(f"{day.isoformat()}\n" for day in decisions).encode("ascii"),
        "".join(f"{day.isoformat()}\n" for day in debate).encode("ascii"),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("calendar", type=Path, help="One eligible-range exchange session per line")
    parser.add_argument("output_directory", type=Path, help="New directory for the date-only manifests")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--seed", type=int, default=2026120601)
    parser.add_argument("--debate-seed", type=int, default=2026120602)
    args = parser.parse_args()
    dates = tuple(date.fromisoformat(line) for line in args.calendar.read_text(encoding="ascii").splitlines())
    decisions, debate = draw(dates, args.count, args.seed, args.debate_seed)
    args.output_directory.mkdir()
    for name, payload in (("decisions.txt", decisions), ("debate.txt", debate)):
        (args.output_directory / name).write_bytes(payload)
        print(f"{name} SHA-256 {sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
