"""Append-only SQLite audit chain. Pin the last digest externally to verify completeness."""

import sqlite3
from contextlib import closing
from pathlib import Path

from libs.common.sqlite_audit import append_audit, initialize_audit, verify_audit


def verify_existing(path: Path, expected_head: str | None = None) -> str:
    """Open an existing ledger in read-only mode."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return verify_audit(db, expected_head)


class AuditLedger:
    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        with closing(sqlite3.connect(self.path)) as db, db:
            initialize_audit(db)

    def append(self, payload: str) -> str:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            return append_audit(db, payload)

    def verify(self, expected_head: str | None = None) -> str:
        return verify_existing(self.path, expected_head)
