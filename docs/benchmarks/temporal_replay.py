"""Apply timestamp guard to recorded paired grounding predictions, no new inference."""

import json
from collections import Counter
from pathlib import Path

from apps.cli.grounding import check_grounding
from apps.cli.vintages import load
from docs.benchmarks.macro_grounding import PIN, timing_cases
from libs.common.pit import LookAheadError
from libs.contracts.models import ResearchEvidence
from services.system1.serving import AdvisoryResult


def run(folder):
    report = json.loads((folder / "results.json").read_bytes())
    rows = {r["id"]: r for r in report["rows"]}
    cases = timing_cases(load("UNRATE"))
    if report["manifest"] != PIN or len(rows) != len(report["rows"]) or set(rows) != {c["id"] for c in cases}:
        raise ValueError("Unmatched evidence")
    counts = Counter()

    def replay(request):
        from hashlib import sha256

        row = rows[sha256(request.state.encode()).hexdigest()]
        counts["replayed"] += 1
        return AdvisoryResult(
            task="verifier_grounding",
            version=PIN,
            label=row["label"],
            probabilities=(),
            reason="prediction" if row["label"] else "low_confidence",
        )

    for case in cases:
        evidence = ResearchEvidence(
            evidence_id=case["id"],
            source="counterfactual-memo",
            knowable_at=case["available"],
            text=case["state"],
        )
        try:
            result = check_grounding(evidence, case["decision"], replay)
        except LookAheadError:
            counts["blocked"] += 1
            counts["wrong_block"] += int(case["expected"] == "grounded")
        else:
            counts["false_support"] += int(result.label == "grounded" and case["expected"] == "ungrounded")
            counts["correct"] += int(result.label == case["expected"])
    print(dict(counts))
    return counts


if __name__ == "__main__":
    run(Path("artifacts/data/grounding-temporal"))
