import tempfile
from pathlib import Path

import pytest

from apps.cli.main import main


def test_default_routing_registry_is_reported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(tempfile, "mkdtemp", lambda **_: str(tmp_path))

    def run(directory: Path, device: str) -> str:
        assert directory == tmp_path and device == "cpu"
        return "Fixture result"

    monkeypatch.setattr("apps.cli.routing.routing_benchmark", run)
    assert main(["report", "routing"]) == 0
    assert str(tmp_path.resolve()) in capsys.readouterr().out
