from datetime import UTC, datetime

import pytest

from docs.benchmarks import macro_v2
from docs.benchmarks.macro import Example
from docs.benchmarks.spy_qualification import reconcile
from docs.benchmarks.tatqa_multidoc import fuse


def test_selection_never_sees_unmatured_labels(monkeypatch):
    def example(year, maturity, label):
        return Example(datetime(year, 10, 27, tzinfo=UTC), maturity, (), label, ())

    rows = [
        example(year, datetime(year, 11, 6, tzinfo=UTC), year % 2) for year in (2015, 2016, 2017, 2018, 2019)
    ]
    rows.append(example(2018, datetime(2018, 12, 31, tzinfo=UTC), 1))
    received = []

    def forecast(past, target):
        received.extend(target)
        assert max(r.at for r in past) < target[0].at
        return {"fixture": [0.6 if r.y else 0.3 for r in target]}

    monkeypatch.setattr(macro_v2, "forecasts", forecast)
    thresholds, count = macro_v2.validation(rows, 2019)
    assert count == 3
    assert thresholds == {"fixture": 0.6}
    assert received == rows[1:4]


def test_fusion_stays_in_paragraph_corpus():
    assert fuse([(0, 1), (1, 1), (0, 2)], [1, 0]) == [(0, 1), (1, 1), (0, 2)]


def test_modified_corporate_receipt_is_rejected():
    with pytest.raises(ValueError, match="Unverified"):
        reconcile(dict(body="{}", received="2026-12-14T00:00:00Z", sha256="wrong", url=""), set())
