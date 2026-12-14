"""Train one fixed paragraph relevance baseline on TAT-QA train only."""

import json
from hashlib import sha256
from pathlib import Path

from docs.benchmarks.tatqa_retrieval import HASHES, REVISION, load_split, rank, tokens


def examples(docs, exclude):
    seen = set(exclude)
    for doc in docs:
        paragraphs = {str(p["order"]): p["text"] for p in doc["paragraphs"]}
        for q in doc["questions"]:
            key = tuple(tokens(q["question"]))
            gold = set(map(str, q["rel_paragraphs"]))
            if not gold or key in seen:
                continue
            if not gold.issubset(paragraphs):
                raise ValueError("Missing annotated paragraph")
            seen.add(key)
            words = set(key)
            rows = {}
            for pos, k in enumerate(rank(q["question"], paragraphs, "bm25"), 1):
                terms = set(tokens(paragraphs[k]))
                common = words & terms
                rows[k] = [
                    1 / pos,
                    len(common) / max(1, len(words)),
                    len(common) / max(1, len(terms)),
                    float(any(t.isdigit() for t in common)),
                ]
            yield rows, gold


def run():
    import sklearn
    from sklearn.linear_model import LogisticRegression

    train = load_split("train")
    excluded = {tuple(tokens(q["question"])) for d in train for q in d["questions"]}
    x, y = [], []
    count = 0
    for rows, gold in examples(train, set()):
        count += 1
        for k, features in rows.items():
            x.append(features)
            y.append(int(k in gold))
    model = LogisticRegression(random_state=17, max_iter=500).fit(x, y)
    if max(model.n_iter_) >= 500:
        raise ValueError("Training did not converge")
    weights = {"coef": model.coef_.tolist(), "intercept": model.intercept_.tolist()}
    totals = [0.0, 0.0, 0.0]
    n = 0
    for rows, gold in examples(load_split("dev"), excluded):
        scores = dict(zip(rows, model.decision_function(list(rows.values())), strict=True))
        order = sorted(rows, key=lambda k: (-scores[k], int(k)))
        totals[0] += len(gold.intersection(order[:1])) / len(gold)
        totals[1] += len(gold.intersection(order[:3])) / len(gold)
        totals[2] += 1 / min(order.index(k) + 1 for k in gold)
        n += 1
    return {
        "weights": weights,
        "weights_sha256": sha256(json.dumps(weights, sort_keys=True).encode()).hexdigest(),
        "revision": REVISION,
        "splits": HASHES,
        "sklearn": sklearn.__version__,
        "train_questions": count,
        "train_pairs": len(y),
        "positive_pairs": sum(y),
        "dev_questions": n,
        "metrics": dict(zip(["recall_at_1", "recall_at_3", "mrr"], [t / n for t in totals], strict=True)),
    }


if __name__ == "__main__":
    output = Path("artifacts/data/manifests/tatqa-ranker.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    report = run()
    with output.open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report))
