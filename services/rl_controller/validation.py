"""Fit-free CSCV diagnostic and paired block intervals."""

from itertools import combinations
from math import isfinite
from random import Random
from statistics import fmean


def overfit_probability(candidates: tuple[tuple[float, ...], ...]) -> float:
    if len(candidates) < 2:
        raise ValueError("Expected multiple candidate return vectors")
    length = len(candidates[0])
    if (
        length < 6
        or length % 6
        or any(len(row) != length or not all(map(isfinite, row)) for row in candidates)
    ):
        raise ValueError("Expected finite aligned candidate vectors divisible into six blocks")
    width = length // 6
    blocks = [tuple(fmean(row[i : i + width]) for i in range(0, length, width)) for row in candidates]
    failures = splits = 0
    for train in combinations(range(6), 3):
        validation = set(range(6)).difference(train)
        winner = max(range(len(blocks)), key=lambda candidate: sum(blocks[candidate][i] for i in train))
        scores = [sum(row[i] for i in validation) for row in blocks]
        chosen = scores[winner]
        rank = 1 + sum(s < chosen for s in scores) + (scores.count(chosen) - 1) / 2
        failures += rank / (len(scores) + 1) < 0.5
        splits += 1
    return failures / splits


def paired_interval(deltas: tuple[float, ...]) -> tuple[float, float]:
    if len(deltas) < 5 or not all(map(isfinite, deltas)):
        raise ValueError("Expected five or more finite held-out differences")
    rng = Random(111)
    size = len(deltas)
    means = []
    for _ in range(2000):
        sample: list[float] = []
        while len(sample) < size:
            start = rng.randrange(size)
            sample.extend(deltas[(start + i) % size] for i in range(5))
        means.append(fmean(sample[:size]))
    means.sort()
    return means[49], means[1949]
