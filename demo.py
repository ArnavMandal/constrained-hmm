"""Paired synthetic alert-decoding experiment. Run with Python 3 and NumPy."""
import argparse
import csv
from pathlib import Path

import numpy as np

STATES = ("initial access", "execution", "persistence", "lateral movement", "exfiltration")
ALERTS = ("entry", "process", "configuration", "cross-host", "transfer")
K = len(STATES)
T = 24
# The baseline expects progress but assigns positive probability to every edge.
BASE = np.full((K, K), 0.04)
for i in range(K - 1):
    BASE[i, i] = 0.65
    BASE[i, i + 1] = 0.23
BASE[-1, -1] = 0.84
ALLOWED = np.eye(K, dtype=bool) | np.eye(K, k=1, dtype=bool)


def simulate(rng, n, bypass):
    """The bypass scenario allows execution to jump directly to lateral movement."""
    paths = np.zeros((n, T), dtype=int)
    for t in range(1, T):
        prev = paths[:, t - 1]
        advance = rng.random(n) < 0.22
        skip = (prev == 1) & (rng.random(n) < bypass)
        paths[:, t] = np.minimum(prev + advance * (1 + skip), K - 1)
    return paths


def decode(obs, error, constrained):
    """Batch log-domain Viterbi. A missing alert contributes zero log evidence."""
    transitions = np.log(BASE)
    if constrained:
        transitions[~ALLOWED] = -np.inf
    emission = np.full((K, K), error / (K - 1))
    np.fill_diagonal(emission, 1 - error)
    with np.errstate(divide="ignore"):
        likelihood = np.vstack((np.log(emission.T), np.zeros(K)))
    n, length = obs.shape
    rows = np.arange(n)
    scores = np.full((n, K), -np.inf)
    scores[:, 0] = likelihood[obs[:, 0], 0]
    parents = np.zeros((n, length, K), dtype=int)
    for t in range(1, length):
        candidates = scores[:, :, None] + transitions
        parents[:, t] = candidates.argmax(axis=1)
        scores = candidates.max(axis=1) + likelihood[obs[:, t]]
    if np.any(~np.isfinite(scores.max(axis=1))):
        raise ValueError("No feasible path for one or more sequences.")
    path = np.empty_like(obs)
    path[:, -1] = scores.argmax(axis=1)
    for t in range(length - 1, 0, -1):
        path[:, t - 1] = parents[rows, t, path[:, t]]
    return path


def experiment(seed, n):
    rng = np.random.default_rng(seed)
    for scenario, bypass in [('ordered', 0), ('optional_persistence', 0.8)]:
        truth = simulate(rng, n, bypass)
        flip, drop = rng.random(truth.shape), rng.random(truth.shape)
        wrong = (truth + rng.integers(1, K, truth.shape)) % K
        for error in (0.05, 0.25, 0.45):
            for missing in (0, 0.3, 0.6):
                obs = np.where(drop < missing, -1, np.where(flip < error, wrong, truth))
                plain = decode(obs, error, False)
                hard = decode(obs, error, True)
                assert ALLOWED[hard[:, :-1], hard[:, 1:]].all()
                a = (plain == truth).mean(axis=1) * 100
                b = (hard == truth).mean(axis=1) * 100
                delta = b - a
                half_width = 1.96 * delta.std(ddof=1) / np.sqrt(n)
                yield dict(scenario=scenario, sequences=n, seed=seed, wrong_rate=error,
                           missing_rate=missing, plain_pct=a.mean(), hard_pct=b.mean(),
                           gain_pp=delta.mean(), ci_low_pp=delta.mean()-half_width,
                           ci_high_pp=delta.mean()+half_width)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=28)
    parser.add_argument("--sequences", type=int, default=2000)
    parser.add_argument("--out", type=Path, default=Path("results.csv"))
    args = parser.parse_args()
    if args.sequences < 2:
        parser.error("Use at least two independent sequences for uncertainty estimates.")
    results = list(experiment(args.seed, args.sequences))
    with args.out.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print(f"Wrote {len(results)} paired comparisons to {args.out}")
