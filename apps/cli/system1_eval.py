"""Measure held-out local System 1 decisions and their synchronous call latency."""

from collections import Counter, defaultdict
from hashlib import sha256
from time import perf_counter_ns

from services.system1.dataset import LABELS, Dataset
from services.system1.serving import AdvisoryRequest, ModelAdvisory


def summarize_latency(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    n = len(ordered)
    return {f"p{q}_ms": ordered[(q * n + 99) // 100 - 1] for q in (50, 95, 99)}


def evaluate(model: ModelAdvisory, bundle: bytes) -> dict[str, object]:
    if model.dataset_digest != sha256(bundle).hexdigest():
        raise ValueError("Evaluation dataset does not match the training manifest")
    dataset = Dataset.model_validate_json(bundle)
    rows = [example for example in dataset.examples if example.observation.task == model.task]
    test = [example for example in rows if example.partition == "test"]
    train = Counter(example.observation.label for example in rows if example.partition == "train")
    validation = next((example for example in rows if example.partition == "validation"), None)
    labels = LABELS[model.task]
    if validation is None or not train or {row.observation.label for row in test} != set(labels):
        raise ValueError("Evaluation requires a validation warm-up and every class in the test split")
    model.predict(AdvisoryRequest(state=validation.observation.state))
    majority = max(labels, key=lambda label: train[label])
    latencies = []
    raw = []
    class_correct: Counter[str] = Counter()
    class_total: Counter[str] = Counter()
    bins: Counter[int] = Counter()
    bin_correct: Counter[int] = Counter()
    bin_confidence: dict[int, float] = defaultdict(float)
    abstentions = 0
    for example in test:
        row = example.observation
        if dataset.split.assign(row) != "test":
            raise ValueError("Held-out row does not match the chronological split")
        request = AdvisoryRequest(state=row.state)
        before = perf_counter_ns()
        prediction = model.predict(request)
        elapsed = (perf_counter_ns() - before) / 1_000_000
        class_total[row.label] += 1
        class_correct[row.label] += int(prediction.label == row.label)
        abstentions += int(prediction.label is None)
        if prediction.probabilities:
            best, confidence = max(prediction.probabilities, key=lambda item: item[1])
            index = min(int(confidence * 10), 9)
            bins[index] += 1
            bin_correct[index] += int(best == row.label)
            bin_confidence[index] += confidence
        latencies.append(elapsed)
        raw.append(
            {
                "receipt": example.receipt,
                "label": row.label,
                "prediction": prediction.model_dump(mode="json"),
                "elapsed_ms": elapsed,
            }
        )
    total = len(test)
    predictions = sum(bins.values())
    ece = sum(abs(bin_confidence[i] - bin_correct[i]) for i in bins) / predictions if predictions else None
    return {
        "task": model.task,
        "manifest_sha256": model.digest,
        "dataset_sha256": model.dataset_digest,
        "window": [test[0].observation.decision_at.isoformat(), test[-1].observation.decision_at.isoformat()],
        "test_boundary": dataset.split.test_start.isoformat(),
        "embargo_seconds": dataset.split.embargo_seconds,
        "cost_basis": "offline inference; model compute and energy costs unmeasured; no market execution",
        "samples": total,
        "accuracy_with_abstentions_in_denominator": sum(class_correct.values()) / total,
        "abstentions": abstentions,
        "ece_of_probability_rows": ece,
        "probability_rows": predictions,
        "majority_accuracy": class_total[majority] / total,
        "classes": {
            label: {"support": class_total[label], "correct": class_correct[label]} for label in labels
        },
        "warm_latency": summarize_latency(latencies),
        "raw": raw,
    }
