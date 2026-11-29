"""Frozen synthetic H10 assay using the Tier 1 long/cash fee ledger."""

from datetime import UTC, datetime, timedelta
from random import Random

from libs.contracts import Direction
from services.calibration.advisory import classify
from services.calibration.reliability import CalibrationSample, Signal, blend, fit_reliability
from services.evaluation.positions import score_positions
from services.quant_ensemble.stacking import calibration_metrics

START = datetime(2024, 1, 1, 21, tzinfo=UTC)
CALIBRATION_END = 500
HOLDOUT_START = 510
HOLDOUT_END = 710
FEE = 5.0
MIN_FIXTURE_ENTRIES = 30


def mark(index: int) -> datetime:
    return START + timedelta(days=index)


def fixture() -> tuple[tuple[float, bool], ...]:
    rng = Random(61)
    groups = (0.22, 0.44, 0.54, 0.71, 0.88)
    return tuple((p, rng.random() < p) for p in (groups[i % len(groups)] for i in range(HOLDOUT_END)))


def main() -> None:
    data = fixture()
    scores = [
        blend((Signal("quant", p, mark(i)), Signal("research", p, mark(i))), mark(i))
        for i, (p, _) in enumerate(data)
    ]
    training = tuple(
        CalibrationSample(scores[i], mark(i), mark(i + 2), data[i][1]) for i in range(CALIBRATION_END)
    )
    model = fit_reliability(training, mark(CALIBRATION_END + 1))
    prices = [100.0]
    active = []
    forced = []
    output = []
    labels = []
    abstentions = missed_wins = avoided_losses = 0
    for i in range(HOLDOUT_START, HOLDOUT_END):
        up = data[i][1]
        estimated = model.estimate(scores[i], mark(i))
        decision = classify(estimated, grounded=True, integrity_ok=True, disagreement=0)
        active.append(decision.direction == Direction.LONG)
        forced.append(estimated.probability > 0.5)
        prices.append(prices[-1] * (1.006 if up else 0.993))
        output.append(estimated.probability)
        labels.append(int(up))
        abstentions += int(decision.abstain)
        missed_wins += int(decision.abstain and forced[-1] and up)
        avoided_losses += int(decision.abstain and forced[-1] and not up)
    print(f"Synthetic SPY | seed 61 | OOS decisions {mark(HOLDOUT_START)} to {mark(HOLDOUT_END - 1)}")
    print(f"Execution {mark(HOLDOUT_START + 1)} to {mark(HOLDOUT_END + 1)}")
    print("Long/cash | 5 bps per side | zero slippage, dividends and cash yield")
    for name, positions in (("forced", forced), ("abstain", active), ("all cash", [False] * len(active))):
        result = score_positions(prices, positions, FEE)
        entries = sum(long and (i == 0 or not positions[i - 1]) for i, long in enumerate(positions))
        print(
            f"{name} net {result.net_return:.2%} | "
            f"drawdown {result.max_drawdown:.2%} | exposure {result.exposure:.2%} | "
            f"entries {entries} (fixture minimum {MIN_FIXTURE_ENTRIES}: "
            f"{'met' if entries >= MIN_FIXTURE_ENTRIES else 'unmet'})"
        )
    brier, ece = calibration_metrics(output, labels)
    print(f"Abstentions {abstentions}/{len(labels)} | missed positive long intervals {missed_wins}")
    print(f"Avoided losing long intervals {avoided_losses} | Brier {brier:.4f} | ECE(10) {ece:.4f}")


if __name__ == "__main__":
    main()
