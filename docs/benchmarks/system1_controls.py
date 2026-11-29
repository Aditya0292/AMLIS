"""Reproduce train-only controls on the frozen synthetic System 1 bundle."""

import argparse
import json
import re
from collections import Counter
from hashlib import blake2s, sha256
from pathlib import Path
from time import perf_counter_ns

import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from apps.cli.system1_eval import summarize_latency
from services.system1.dataset import LABELS, Dataset

VOCABULARY_SIZE = 4096
TOKENS = 96


class SmallEncoder(torch.nn.Module):
    def __init__(self, classes: int) -> None:
        super().__init__()
        self.embedding = torch.nn.Embedding(VOCABULARY_SIZE, 32, padding_idx=0)
        self.classifier = torch.nn.Linear(32, classes)

    def forward(self, tokens: torch.Tensor) -> torch.Tensor:
        lengths = tokens.ne(0).sum(1, keepdim=True).clamp_min(1)
        return self.classifier(self.embedding(tokens).sum(1) / lengths)


def encode(text: str) -> list[int]:
    ids = [
        1 + int.from_bytes(blake2s(token.encode(), digest_size=4).digest(), "little") % (VOCABULARY_SIZE - 1)
        for token in re.findall(r"\w+", text.casefold())[:TOKENS]
    ]
    return ids + [0] * (TOKENS - len(ids))


def controls(bundle: bytes, digest: str) -> dict:
    if sha256(bundle).hexdigest() != digest:
        raise ValueError("Controls require the pinned dataset")
    dataset = Dataset.model_validate_json(bundle)
    torch.set_num_threads(2)
    results = {}
    for task, labels in LABELS.items():
        train = [
            example.observation
            for example in dataset.examples
            if example.partition == "train" and example.observation.task == task
        ]
        test = [
            example
            for example in dataset.examples
            if example.partition == "test" and example.observation.task == task
        ]
        if {row.label for row in train} != set(labels) or {item.observation.label for item in test} != set(
            labels
        ):
            raise ValueError("Every class must occur in both control windows")
        majority = Counter(row.label for row in train)
        majority_label = max(labels, key=lambda name: majority[name])
        logistic = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)), LogisticRegression(max_iter=1000))
        logistic.fit([row.state for row in train], [row.label for row in train])
        torch.manual_seed(17)
        model = SmallEncoder(len(labels))
        optimizer = torch.optim.AdamW(model.parameters(), lr=0.02)
        tokens = torch.tensor([encode(row.state) for row in train])
        targets = torch.tensor([labels.index(row.label) for row in train])
        for _ in range(40):
            optimizer.zero_grad()
            torch.nn.functional.cross_entropy(model(tokens), targets).backward()
            optimizer.step()
        records = []
        timings: dict[str, list[float]] = {"logistic": [], "small_encoder": []}
        with torch.inference_mode():
            for item in test:
                row = item.observation
                start = perf_counter_ns()
                linear = str(logistic.predict([row.state])[0])
                timings["logistic"].append((perf_counter_ns() - start) / 1_000_000)
                start = perf_counter_ns()
                encoder = labels[int(model(torch.tensor([encode(row.state)])).argmax(1)[0])]
                timings["small_encoder"].append((perf_counter_ns() - start) / 1_000_000)
                records.append(
                    {
                        "receipt": item.receipt,
                        "target": row.label,
                        "majority": majority_label,
                        "logistic": linear,
                        "small_encoder": encoder,
                    }
                )
        results[task] = {
            "accuracy": {
                name: sum(item[name] == item["target"] for item in records) / len(records)
                for name in ("majority", "logistic", "small_encoder")
            },
            "latency": {name: summarize_latency(values) for name, values in timings.items()},
            "raw": records,
        }
    return {"dataset_sha256": digest, "tasks": results}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("expected_digest")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = controls(args.dataset.read_bytes(), args.expected_digest)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)


if __name__ == "__main__":
    main()
