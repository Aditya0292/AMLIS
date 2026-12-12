import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from apps.cli.main import main
from services.ledger.audit import AuditLedger


def test_verified_cli_is_read_only_and_locates_first_broken_entry(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "audit.db"
    with pytest.raises(SystemExit, match="2"):
        main(["ledger", "verify", str(path)])
    assert not path.exists()
    ledger = AuditLedger(path)
    ledger.append("first")
    head = ledger.append("second")
    before = path.read_bytes()
    assert main(["ledger", "verify", str(path), "--expected-head", head]) == 0
    assert head in capsys.readouterr().out and before == path.read_bytes()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("update audit set payload='modified' where sequence=2")
    with pytest.raises(SystemExit, match="2"):
        main(["ledger", "verify", str(path)])
    assert "entry 2" in capsys.readouterr().err
