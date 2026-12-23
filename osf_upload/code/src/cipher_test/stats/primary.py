from __future__ import annotations

import math

import numpy as np
from scipy.stats import combine_pvalues


def one_sided_rank_p(target_stat: float, control_stats: list[float]) -> tuple[float, int, int]:
    """p = (1 + #{c : Zmax(c) >= Zmax(T)}) / (1 + n)"""
    n = len(control_stats)
    ge = sum(1 for z in control_stats if z >= target_stat)
    p = (1 + ge) / (1 + n) if n >= 0 else float("nan")
    return p, ge, n


def holm(pvalues: list[float], alpha: float = 0.05) -> list[float]:
    m = len(pvalues)
    order = np.argsort(pvalues)
    adj = np.empty(m, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, pvalues[idx] * (m - rank))
        running = max(running, val)
        adj[idx] = running
    return [float(x) for x in adj]


def fisher_combine(pvalues: list[float]) -> float:
    finite = [p for p in pvalues if p == p and 0 < p <= 1]
    if len(finite) < 2:
        return float("nan")
    stat, p = combine_pvalues(finite, method="fisher")
    return float(p)


def one_per_cluster_p(
    target_stat: float,
    control_stats: dict[str, float],
    cluster_of: dict[str, str],
    *,
    draws: int,
    rng: np.random.Generator,
) -> dict:
    """Rank p with one control per cluster (volume or author), picked at random, many times.

    Controls from one volume or one author are not independent trials. Each draw keeps one
    control per cluster and computes the usual rank p; the result is the median p over draws
    and its 5th-95th percentile range. A control with no cluster is its own cluster.
    """
    groups: dict[str, list[float]] = {}
    for tid, z in control_stats.items():
        groups.setdefault(str(cluster_of.get(tid) or tid), []).append(z)
    n = len(groups)
    if not n:
        return {"n_clusters": 0, "median": float("nan"), "lo": float("nan"), "hi": float("nan"),
                "min_p": float("nan"), "draws": 0}
    members = list(groups.values())
    ps = np.empty(draws, dtype=float)
    for i in range(draws):
        pick = [g[int(rng.integers(0, len(g)))] if len(g) > 1 else g[0] for g in members]
        ps[i] = one_sided_rank_p(target_stat, pick)[0]
    return {
        "n_clusters": n,
        "median": float(np.median(ps)),
        "lo": float(np.quantile(ps, 0.05)),
        "hi": float(np.quantile(ps, 0.95)),
        "min_p": 1.0 / (1 + n),
        "draws": draws,
    }
