import json
from datetime import UTC, date, datetime, timedelta

import pytest

from apps.cli import vintages as fred
from apps.cli.session_audit import compare
from docs.benchmarks.macro import Example, training
from docs.benchmarks.macro_grounding import cases


def payload():
    return dict(
        count=2,
        offset=0,
        output_type=1,
        units="lin",
        realtime_start=str(fred.START),
        realtime_end=str(fred.END),
        observations=[
            dict(date="2023-01-01", realtime_start="2023-02-03", realtime_end="2023-03-09", value="3.4"),
            dict(date="2023-01-01", realtime_start="2023-03-10", realtime_end="2024-12-31", value="3.5"),
        ],
    )


def test_revision_expiry_is_not_a_feature():
    rows = fred.parse("UNRATE", json.dumps(payload()).encode())
    start = datetime(2023, 2, 4, 6, tzinfo=UTC)
    change = datetime(2023, 3, 11, 6, tzinfo=UTC)
    assert not fred.snapshot(rows, start - timedelta(microseconds=1))
    key = date(2023, 1, 1)
    point = fred.snapshot(rows, start)[key]
    assert point.value == 3.4 and not hasattr(point, "end")
    assert fred.snapshot(rows, change - timedelta(seconds=1))[key] == point
    assert fred.snapshot(rows, change)[key].value == 3.5
    assert fred.snapshot(rows, datetime(2025, 1, 2, 5, 59, tzinfo=UTC))[key].value == 3.5
    with pytest.raises(ValueError):
        fred.snapshot(rows, datetime(2025, 1, 2, 6, tzinfo=UTC))
    with pytest.raises(ValueError):
        fred.snapshot(rows, datetime(2023, 3, 1))


@pytest.mark.parametrize(
    "field,value", [("value", "NaN"), ("realtime_end", "2023-03-10"), ("date", "2023-04-01")]
)
def test_quarantine_bad_vintages(field, value):
    data = payload()
    data["observations"][0][field] = value
    with pytest.raises(ValueError):
        fred.parse("UNRATE", json.dumps(data).encode())


def test_receipt_integrity_and_redaction(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("FRED_API_KEY=" + "b" * 32)

    class Fail:
        def open(self, url, timeout):
            raise OSError(url)

    monkeypatch.setattr(fred, "build_opener", lambda *_: Fail())
    with pytest.raises(ValueError, match="^FRED offline$"):
        fred.capture("GDP")
    fred.ROOT.mkdir(parents=True)
    (fred.ROOT / "GDP.json").write_text(json.dumps(dict(series="GDP", body="{}", sha256="changed")))
    with pytest.raises(ValueError, match="receipt"):
        fred.load("GDP")


def test_embargo_uses_label_availability():
    at = datetime(2015, 10, 27, tzinfo=UTC)
    eligible = Example(at, datetime(2015, 12, 1, tzinfo=UTC), (), 1, ())
    late = Example(at, eligible.maturity + timedelta(seconds=1), (), 0, ())
    assert training([late, eligible], 2016) == [eligible]


def test_calendar_cannot_hide_missing_or_duplicate_sessions():
    assert compare(["a", "b"], ["a", "c"])["complete"] is False
    with pytest.raises(ValueError):
        compare(["a"], ["a", "a"])


def test_grounding_pairs_are_balanced_and_exclude_unavailable_revisions():
    rows = tuple(
        fred.Vintage("UNRATE", date(y, m, 1), date(y, m, 2), fred.END, 3.0)
        for y in [2023, 2024]
        for m in range(1, 13)
    )
    examples = cases(rows)
    assert len({e["id"] for e in examples}) == 96
    assert sum(e["expected"] == "grounded" and e["attack"] for e in examples) == 24


def test_late_claim_blocked_before_inference_even_if_text_agrees():
    from apps.cli.grounding import check_grounding
    from libs.common.pit import LookAheadError
    from libs.contracts.models import ResearchEvidence
    from services.system1.serving import AdvisoryResult

    t = datetime(2024, 2, 1, tzinfo=UTC)
    evidence = ResearchEvidence(evidence_id="memo", source="private", knowable_at=t, text="claim agrees")
    calls = []

    def predict(request):
        calls.append(request.state)
        return AdvisoryResult(
            task="verifier_grounding",
            version="a" * 64,
            label="grounded",
            probabilities=(),
            reason="prediction",
        )

    with pytest.raises(LookAheadError):
        check_grounding(evidence, t - timedelta(seconds=1), predict)
    assert calls == []
    assert check_grounding(evidence, t, predict).label == "grounded"
    assert calls == ["claim agrees"]
