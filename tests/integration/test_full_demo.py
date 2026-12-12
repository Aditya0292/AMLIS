import json
from pathlib import Path

import pytest

from apps.cli.main import main
from services.ledger.audit import verify_existing


def test_complete_demo_smoke(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ledger = tmp_path / "demo.db"
    assert main(["demo", "--db", str(ledger)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["initial"]["quantity"] == 10
    assert result["resumed"]["quantity"] == 5
    assert result["halted"]["fill_id"] is None
    assert result["halted"]["reason"] == "Paper kill switch is active"
    assert result["live_veto"]["reason"] == "LIVE execution is blocked"
    assert verify_existing(ledger, result["audit_head"]) == result["audit_head"]
    with pytest.raises(SystemExit) as repeated:
        main(["demo", "--db", str(ledger)])
    assert repeated.value.code == 2
    assert verify_existing(ledger, result["audit_head"]) == result["audit_head"]
