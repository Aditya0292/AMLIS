import pytest

from docs.benchmarks import tatqa_retrieval as assay


def test_gold_exclusion_and_ties(monkeypatch):
    def doc(text):
        return {
            "paragraphs": [{"order": 2, "text": "debt"}, {"order": 1, "text": "debt"}],
            "questions": [{"question": text, "rel_paragraphs": [2]}],
        }

    monkeypatch.setattr(
        assay,
        "load_split",
        lambda key: [doc("profit")] if key == "train" else [doc("Profit?"), doc("Debt"), doc("debt!")],
    )
    result = assay.evaluate()
    assert result["eligible_dev"] == result["shared_question_keys"] == 1
    for metrics in result["metrics"].values():
        assert metrics == {"recall_at_1": 0, "recall_at_3": 1, "mrr": 0.5}


def test_never_fetch_test_or_replace_corruption(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "artifacts/data/raw/tatqa" / assay.REVISION
    root.mkdir(parents=True)
    (root / "tatqa_dataset_dev.json").write_bytes(b"[]")
    with pytest.raises(ValueError, match="Corrupt"):
        assay.load_split("dev")
    with pytest.raises(KeyError):
        assay.load_split("test")


def test_ranker_excludes_train_keys_and_hides_labels():
    from docs.benchmarks.tatqa_ranker import examples

    doc = {
        "paragraphs": [{"order": 1, "text": "net income"}, {"order": 2, "text": "cost"}],
        "questions": [{"question": "Income?", "rel_paragraphs": [1]}],
    }
    assert not list(examples([doc], {("income",)}))
    before = list(examples([doc], set()))
    doc["questions"][0]["rel_paragraphs"] = [2]
    after = list(examples([doc], set()))
    assert before[0][0] == after[0][0]
    assert before[0][1] != after[0][1]
