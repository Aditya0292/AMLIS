"""Reproduce the two independent Tier 3 synthetic holdouts from the repository root."""

from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from random import Random
from statistics import fmean

from services.regime.hmm import ReturnObservation, fit_regime
from services.regime.shock import fit_shocks

START = datetime(2024, 1, 1, 21, tzinfo=UTC)
TRAIN_END = 179
STOP = 300
SHOCKS = {202, 247, 278}


def observations(values: list[float]) -> tuple[ReturnObservation, ...]:
    return tuple(ReturnObservation(START + timedelta(days=i), v) for i, v in enumerate(values))


def regime_replay(seed: int) -> tuple[list[int], list[tuple[float, float, float]], list[int | None]]:
    rng = Random(seed)
    truth = [i // 60 for i in range(180)] + [0] * 40 + [1] * 40 + [2] * 40
    rows = observations([rng.gauss(0, (0.003, 0.012, 0.035)[state]) for state in truth])
    model = fit_regime(rows, rows[TRAIN_END].knowable_at)
    probs = [model.filter(rows, rows[i].knowable_at) for i in range(TRAIN_END + 1, STOP)]
    predicted = [max(range(3), key=values.__getitem__) for values in probs]
    delays = [
        next((d for d in range(40) if predicted[offset + d] == state), None)
        for state, offset in enumerate((0, 40, 80))
    ]
    return truth[180:], probs, delays


def shock_replay(seed: int) -> tuple[list[float], float]:
    rng = Random(seed)
    values = [rng.gauss(0, 0.008) for _ in range(180)]
    values.extend(
        rng.gauss(0, 0.008 + (i - 180) / 24000) + (0.19 if i in SHOCKS else 0.0) for i in range(180, STOP)
    )
    rows = observations(values)
    detector = fit_shocks(rows, rows[TRAIN_END].knowable_at)
    return [detector.score(rows, rows[i].knowable_at).magnitude for i in range(180, STOP)], detector.threshold


def main() -> None:
    accuracies = []
    delays: list[list[int]] = [[], [], []]
    missed = 0
    switches = []
    hits = false_positives = carryover = 0
    for seed in range(10):
        truth, probabilities, seed_delays = regime_replay(seed)
        predicted = [max(range(3), key=values.__getitem__) for values in probabilities]
        accuracies.append(fmean(a == b for a, b in zip(predicted, truth, strict=True)))
        switches.append(sum(a != b for a, b in pairwise(predicted)))
        for group, delay in zip(delays, seed_delays, strict=True):
            if delay is None:
                missed += 1
            else:
                group.append(delay)

        errors, threshold = shock_replay(seed)
        alarms = {i + 180 for i, score in enumerate(errors) if score > threshold}
        post_event = {shock + lag for shock in SHOCKS for lag in range(1, 5)}
        hits += len(alarms & SHOCKS)
        carryover += len(alarms & post_event)
        false_positives += len(alarms - SHOCKS - post_event)
    print(
        f"Regime accuracy mean={fmean(accuracies):.3f}, min={min(accuracies):.3f}, max={max(accuracies):.3f}"
    )
    print(f"Mean argmax regime changes per 120 marks={fmean(switches):.1f}")
    print(f"Mean first-match delays by state={[round(fmean(g), 1) if g else None for g in delays]}")
    print(
        f"Unmatched regime segments={missed}; shock hits={hits}/30; "
        f"carryover={carryover}; off-event={false_positives}"
    )
    print(f"Training cutoff={START + timedelta(days=TRAIN_END)}; OOS start={START + timedelta(days=180)}")


def plots() -> None:
    import matplotlib.pyplot as plt

    directory = Path(__file__).resolve().parent
    truth, probabilities, _ = regime_replay(0)
    fig, ax = plt.subplots(figsize=(9, 3.2), layout="constrained")
    for index, color, label in zip(
        range(3), ("#256c9b", "#c57718", "#923953"), ("Low", "Transition", "High"), strict=True
    ):
        ax.plot([values[index] for values in probabilities], color=color, linewidth=1.25, label=label)
    for i, state in enumerate(truth):
        if i == 0 or truth[i - 1] != state:
            ax.axvline(i, color="#666666", linewidth=0.8, linestyle="--")
    ax.set(
        title="Three-state volatility filter · synthetic holdout, seed 0",
        xlabel="Held-out observation (low, transitional, high blocks)",
        ylabel="Filtered probability",
    )
    ax.legend(loc="upper left", ncol=3)
    fig.savefig(directory / "tier3-regime.png", dpi=160)
    plt.close(fig)

    errors, threshold = shock_replay(0)
    fig, ax = plt.subplots(figsize=(9, 3.2), layout="constrained")
    ax.plot(errors, color="#286c82", linewidth=1.3, label="Reconstruction error")
    ax.axhline(threshold, color="#984454", linestyle="--", linewidth=1.1, label="Frozen threshold")
    for shock in sorted(SHOCKS):
        ax.axvline(shock - 180, color="#808080", linewidth=0.8, linestyle=":")
    ax.set_yscale("symlog", linthresh=1)
    ax.set_ylim(bottom=0)
    ax.set(
        title="Shock detector · gradual drift and three injected jumps, seed 0",
        xlabel="Held-out observation",
        ylabel="Reconstruction error (symlog)",
    )
    ax.legend(loc="upper right")
    fig.savefig(directory / "tier3-shocks.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--plots", action="store_true")
    args = parser.parse_args()
    main()
    if args.plots:
        plots()
