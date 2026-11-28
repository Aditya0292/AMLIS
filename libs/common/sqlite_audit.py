"""Transaction helpers shared by audit storage and paper fills."""

import json
import sqlite3
from hashlib import sha256

GENESIS = "0" * 64


def initialize_audit(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS audit (
        sequence INTEGER PRIMARY KEY, previous TEXT NOT NULL,
        digest TEXT NOT NULL, payload TEXT NOT NULL)""")


def _digest(previous: str, sequence: int, payload: str) -> str:
    return sha256(json.dumps([previous, sequence, payload], separators=(",", ":")).encode()).hexdigest()


def append_audit(db: sqlite3.Connection, payload: str) -> str:
    if not db.in_transaction:
        raise ValueError("Audit append requires a write transaction")
    tail = db.execute("SELECT sequence, digest FROM audit ORDER BY sequence DESC LIMIT 1").fetchone()
    sequence, previous = (int(tail[0]) + 1, str(tail[1])) if tail else (1, GENESIS)
    digest = _digest(previous, sequence, payload)
    db.execute("INSERT INTO audit VALUES (?, ?, ?, ?)", (sequence, previous, digest, payload))
    return digest


def verify_audit(db: sqlite3.Connection, expected_head: str | None = None) -> str:
    previous = GENESIS
    rows = db.execute("SELECT sequence, previous, digest, payload FROM audit ORDER BY sequence")
    for index, (sequence, parent, digest, payload) in enumerate(rows, 1):
        if sequence != index or parent != previous or digest != _digest(previous, index, payload):
            raise ValueError(f"Invalid audit chain at entry {index}")
        previous = str(digest)
    if expected_head is not None and previous != expected_head:
        raise ValueError("Audit head does not match checkpoint")
    return previous
