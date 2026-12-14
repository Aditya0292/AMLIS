from io import BytesIO

import pytest

from apps.cli import fred_probe


def test_setup_only_persists_after_valid_response(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    monkeypatch.setattr(fred_probe.getpass, "getpass", lambda _: "a" * 32)
    path = tmp_path / ".env"
    path.write_text("OTHER=existing")

    class Endpoint:
        def open(self, url, timeout):
            assert url.startswith("https://api.stlouisfed.org/fred/series/observations?")
            if fail:
                raise OSError(url)
            return BytesIO(b'{"observations":[{"date":"2024-01-01","value":"12"}]}')

    monkeypatch.setattr(fred_probe, "build_opener", lambda *_: Endpoint())
    fail = True
    with pytest.raises(ValueError) as error:
        fred_probe.check(True)
    assert "api_key" not in str(error.value)
    assert path.read_text() == "OTHER=existing"
    fail = False
    assert fred_probe.check(True) == fred_probe.check(False)
    assert path.read_text().startswith("OTHER=existing\nFRED_API_KEY=")
    with pytest.raises(ValueError, match="Existing"):
        fred_probe.check(True)
