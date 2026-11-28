"""Append-only SQLite audit chain. Pin the last digest externally to verify completeness."""

import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path

GENESIS = "0" * 64


def _digest(previous: str, sequence: int, payload: str) -> str:
    return sha256(json.dumps([previous, sequence, payload], separators=(",", ":")).encode()).hexdigest()


class AuditLedger:
    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS audit (
                sequence INTEGER PRIMARY KEY, previous TEXT NOT NULL,
                digest TEXT NOT NULL, payload TEXT NOT NULL)""")

    def append(self, payload: str) -> str:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            tail = db.execute("SELECT sequence, digest FROM audit ORDER BY sequence DESC LIMIT 1").fetchone()
            sequence, previous = (int(tail[0]) + 1, str(tail[1])) if tail else (1, GENESIS)
            digest = _digest(previous, sequence, payload)
            db.execute("INSERT INTO audit VALUES (?, ?, ?, ?)", (sequence, previous, digest, payload))
        return digest

    def verify(self, expected_head: str | None = None) -> str:
        previous = GENESIS
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT sequence, previous, digest, payload FROM audit ORDER BY sequence")
            for index, (sequence, parent, digest, payload) in enumerate(rows, 1):
                if sequence != index or parent != previous or digest != _digest(previous, index, payload):
                    raise ValueError(f"Invalid audit chain at entry {index}")
                previous = digest
        if expected_head is not None and previous != expected_head:
            raise ValueError("Audit head does not match checkpoint")
        return previous
