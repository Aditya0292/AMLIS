import json
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import Request

import pytest

from apps.cli import market_sample
from apps.cli.main import main


@pytest.mark.parametrize("adjusted", [False, True])
def test_private_sample_preserves_source_and_rejects_adjusted_bars(
    adjusted: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("MASSIVE_API_KEY=fixture-only\n", encoding="utf-8")
    output = tmp_path / "artifacts" / "sample"
    output.parent.mkdir()
    raw = json.dumps(
        {
            "ticker": "SPY",
            "adjusted": adjusted,
            "status": "OK",
            "resultsCount": 1,
            "results": [{"t": 1735794000000, "o": 100.0, "h": 104.0, "l": 99.0, "c": 103.0, "v": 1200.5}],
        }
    ).encode()

    class FakeEndpoint:
        def open(self, request: Request, timeout: int) -> BytesIO:
            assert request.full_url.startswith("https://api.massive.com/")
            assert "adjusted=false" in request.full_url
            assert request.get_header("Authorization") == "Bearer fixture-only"
            return BytesIO(raw)

    monkeypatch.setattr(market_sample, "build_opener", lambda *args: FakeEndpoint())
    args = [
        "report",
        "market-sample",
        "--start",
        "2025-01-02",
        "--end",
        "2025-01-03",
        "--output",
        str(output),
    ]
    if adjusted:
        with pytest.raises(SystemExit) as error:
            main(args)
        assert error.value.code == 2
        assert not output.exists()
        return
    assert main(args) == 0
    evidence = json.loads(capsys.readouterr().out)
    assert evidence["bar_count"] == 1
    assert datetime.fromisoformat(evidence["observed_at"]).utcoffset() == UTC.utcoffset(None)
    assert evidence["response_sha256"] == sha256(raw).hexdigest()
    assert (output / "bars.json").read_bytes() == raw
    assert "fixture-only" not in (output / "evidence.json").read_text()
    snapshot = output / "bars.json"
    market_sample.verified_snapshot(snapshot)
    snapshot.write_bytes(raw + b" ")
    with pytest.raises(ValueError, match="checksum"):
        market_sample.verified_snapshot(snapshot)
