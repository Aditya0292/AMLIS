"""Cross-document financial evidence benchmark on a fixed 100-question development sample."""

import json
from collections import Counter
from hashlib import sha256
from math import log
from pathlib import Path
from random import Random
from statistics import mean

from docs.benchmarks.tatqa_retrieval import HASHES, REVISION, load_split, tokens


def ranked(words, corpus, df, average):
    def score(counts):
        length = 1.2 * (0.25 + 0.75 * counts.total() / average)
        return sum(
            log(1 + (len(corpus) - df[term] + 0.5) / (df[term] + 0.5))
            * counts[term]
            * 2.2
            / (counts[term] + length)
            for term in sorted(words.intersection(counts))
        )

    return sorted(corpus, key=lambda p: (-score(corpus[p]), p))


def fuse(paragraphs, tables):
    table_rank = {doc: pos for pos, doc in enumerate(tables, 1)}
    scores = {key: 1 / (60 + pos) + 1 / (60 + table_rank[key[0]]) for pos, key in enumerate(paragraphs, 1)}
    return sorted(scores, key=lambda key: (-scores[key], key))


def run():
    train = {tuple(tokens(q["question"])) for doc in load_split("train") for q in doc["questions"]}
    dev = load_split("dev")
    passages = {}
    tables = {}
    cases = {}
    for i, doc in enumerate(dev):
        for p in doc["paragraphs"]:
            passages[i, int(p["order"])] = Counter(tokens(p["text"]))
        tables[i] = Counter(tokens(" ".join(str(cell) for row in doc["table"]["table"] for cell in row)))
        for q in doc["questions"]:
            question = tuple(tokens(q["question"]))
            gold = {(i, int(o)) for o in q["rel_paragraphs"]}
            if question not in train and gold:
                if not gold.issubset(passages):
                    raise ValueError("Unknown paragraph")
                cases.setdefault(question, gold)
    selected = Random(17).sample(sorted(cases), 100)
    if set(tables) != {key[0] for key in passages}:
        raise ValueError("Inconsistent report coverage")
    paragraph_df = Counter(term for p in passages.values() for term in p)
    table_df = Counter(term for t in tables.values() for term in t)
    avg_p = mean(c.total() for c in passages.values())
    avg_t = mean(c.total() for c in tables.values())
    comparisons = []
    for question in selected:
        words = set(question)
        b = ranked(words, passages, paragraph_df, avg_p)
        t = ranked(words, tables, table_df, avg_t)
        gold = cases[question]
        row = {}
        for name, ranks in [("bm25", b), ("table_rrf", fuse(b, t))]:
            row[name] = {
                "recall3": len(gold.intersection(ranks[:3])) / len(gold),
                "recall10": len(gold.intersection(ranks[:10])) / len(gold),
                "mrr": 1 / min(ranks.index(key) + 1 for key in gold),
            }
        comparisons.append(row)
    rng = Random(17)
    delta = [r["table_rrf"]["recall10"] - r["bm25"]["recall10"] for r in comparisons]
    means = sorted(mean(rng.choices(delta, k=len(delta))) for _ in range(2000))
    return dict(
        revision=REVISION,
        split_sha256=HASHES,
        sample_sha256=sha256(json.dumps(selected).encode()).hexdigest(),
        queries=len(selected),
        documents=len(dev),
        paragraphs=len(passages),
        recall10_delta95=[means[49], means[1949]],
        metrics={
            m: {k: mean(r[m][k] for r in comparisons) for k in comparisons[0][m]} for m in comparisons[0]
        },
    )


if __name__ == "__main__":
    result = run()
    data = json.dumps(result, sort_keys=True, allow_nan=False).encode()
    path = Path("artifacts/data/manifests") / f"tatqa-multidoc-{sha256(data).hexdigest()}.json"
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(data)
    if path.read_bytes() != data:
        raise ValueError("Changed report")
    print(path)
    print(result)
