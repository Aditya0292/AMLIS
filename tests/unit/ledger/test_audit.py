import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from services.ledger.audit import AuditLedger


def test_verifier_detects_tampering_and_truncation(tmp_path: Path) -> None:
    path = tmp_path / "audit.db"
    ledger = AuditLedger(path)
    ledger.append("first")
    head = ledger.append("second")
    assert AuditLedger(path).verify(head) == head
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM audit WHERE sequence=2")
    with pytest.raises(ValueError, match="checkpoint"):
        ledger.verify(head)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE audit SET payload='changed' WHERE sequence=1")
    with pytest.raises(ValueError, match="entry 1"):
        ledger.verify()
