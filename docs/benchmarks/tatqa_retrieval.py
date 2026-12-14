"""Pinned TAT-QA paragraph retrieval assay. No model fitting or test access."""

import json
import re
from collections import Counter
from hashlib import sha256
from math import log
from pathlib import Path
from urllib.request import urlopen

REVISION = "870accc41953dcde885aabeb963d94aabdc0fbc3"
HASHES = {
    "dev": "8da095a819af6db3c14877c6df2d4d29960e41d1a63dd1fa853507bd2a616af5",
    "train": "2df6e722cdbaaa37efcbfb280f5c9a15be29a6ec18f618ef936fe63cc6d07c69",
}


def load_split(split: str) -> list[dict]:
    expected = HASHES[split]
    path = Path("artifacts/data/raw/tatqa") / REVISION / f"tatqa_dataset_{split}.json"
    if not path.exists():
        url = f"https://raw.githubusercontent.com/NExTplusplus/TAT-QA/{REVISION}/dataset_raw/{path.name}"
        with urlopen(url, timeout=30) as response:
            data = response.read(16_000_000)
        if sha256(data).hexdigest() != expected:
            raise ValueError("Unexpected download digest")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Corrupt cached split: {split}")
    return json.loads(data)


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def rank(query: str, paragraphs: dict[str, str], method: str) -> list[str]:
    words = set(tokens(query))
    counts = {key: Counter(tokens(value)) for key, value in paragraphs.items()}
    average = sum(c.total() for c in counts.values()) / len(counts) or 1
    df = Counter(term for c in counts.values() for term in c)

    def score(key: str) -> float:
        c = counts[key]
        if method == "overlap":
            return len(words.intersection(c))
        length = 1.2 * (0.25 + 0.75 * c.total() / average)
        return sum(
            log(1 + (len(counts) - df[t] + 0.5) / (df[t] + 0.5)) * c[t] * 2.2 / (c[t] + length)
            for t in sorted(words.intersection(c))
        )

    return sorted(counts, key=lambda k: (-score(k), int(k)))


def evaluate() -> dict:
    splits = {key: load_split(key) for key in HASHES}
    questions = {
        name: Counter(tuple(tokens(q["question"])) for doc in docs for q in doc["questions"])
        for name, docs in splits.items()
    }
    scores = {"overlap": Counter(), "bm25": Counter()}
    seen = set()
    for doc in splits["dev"]:
        paragraphs = {str(p["order"]): p["text"] for p in doc["paragraphs"]}
        for q in doc["questions"]:
            key = tuple(tokens(q["question"]))
            gold = set(map(str, q["rel_paragraphs"]))
            if not gold or key in questions["train"] or key in seen:
                continue
            if not gold.issubset(paragraphs):
                raise ValueError("Missing annotated paragraph")
            seen.add(key)
            for method, totals in scores.items():
                order = rank(q["question"], paragraphs, method)
                totals["recall_at_1"] += len(gold.intersection(order[:1])) / len(gold)
                totals["recall_at_3"] += len(gold.intersection(order[:3])) / len(gold)
                totals["mrr"] += 1 / min(order.index(k) + 1 for k in gold)
    return {
        "revision": REVISION,
        "sha256": HASHES,
        "documents": {name: len(docs) for name, docs in splits.items()},
        "questions": {name: c.total() for name, c in questions.items()},
        "duplicate_questions": {name: c.total() - len(c) for name, c in questions.items()},
        "shared_question_keys": len(questions["dev"].keys() & questions["train"].keys()),
        "eligible_dev": len(seen),
        "metrics": {m: {k: v / len(seen) for k, v in c.items()} for m, c in scores.items()},
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
