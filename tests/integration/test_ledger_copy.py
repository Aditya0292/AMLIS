import json

import pytest

from apps.cli.ledger_copy import verified_copy
from apps.cli.main import main


def test_restore_into_new_file_only(tmp_path):
    source = tmp_path / "capture"
    assert main(["replay", "--run-id", "backup-v1", "--output", str(source)]) == 0
    head = json.loads((source / "evidence.json").read_bytes())["ledger_head"]
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    assert verified_copy(source / "paper.db", backup, head) == head
    assert verified_copy(backup, restored, head) == head
    with pytest.raises(FileExistsError):
        verified_copy(backup, restored, head)
    with pytest.raises(ValueError):
        verified_copy(backup, tmp_path / "bad.db", "0" * 64)
