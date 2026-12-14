"""Create a new local paper backup or restore to a fresh path from a pinned backup."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from services.ledger.audit import verify_existing


def verified_copy(source: Path, destination: Path, expected_head: str) -> str:
    if not expected_head or verify_existing(source, expected_head) != expected_head:
        raise ValueError("Expected a pinned ledger")
    destination.touch(exist_ok=False)
    with (
        closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(destination)) as target,
    ):
        src.backup(target)
        if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Copy failed integrity check")
    if verify_existing(destination, expected_head) != expected_head:
        raise ValueError("Backup head mismatch")
    return expected_head


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    print(verified_copy(args.source, args.destination, args.expected_head))
