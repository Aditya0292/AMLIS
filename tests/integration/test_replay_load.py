import pytest

from docs.benchmarks.replay_load import run, summarize


def test_isolated_traces_verify_and_exclude_content(tmp_path):
    root = tmp_path / "load"
    result = run(root, 2)
    first, second = result["decisions"]
    assert first["attempts"] == second["attempts"] == 2
    assert second["failures"] == 2 and second["outcome"] == "abstain"
    assert "report" not in first and "rationale" not in first
    with pytest.raises(ValueError):
        summarize(root / "0", "0" * 64)
    with pytest.raises(FileExistsError):
        run(root, 2)
