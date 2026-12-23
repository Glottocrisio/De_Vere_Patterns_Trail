from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import beta


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    # 95% CI
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def analytic_exhaustion_moduli(key: tuple[int, ...]) -> list[int]:
    """N mod S values for which skip-counting with s=0 exhausts the text."""
    s = sum(key)
    if s <= 0:
        return []
    acc = 0
    mods = []
    for k in key:
        acc += k
        mods.append(acc % s)
    return sorted(set(mods))


def analytic_rates(key: tuple[int, ...]) -> dict[str, float]:
    s = sum(key)
    ex_mods = analytic_exhaustion_moduli(key)
    # closure: N ≡ 0 (mod S)
    return {
        "key_sum": s,
        "exhaustion_rate": len(ex_mods) / s if s else float("nan"),
        "closure_rate": 1 / s if s else float("nan"),
        "exhaustion_moduli": ex_mods,
    }


def rate_with_ci(flags: list[bool], alpha: float = 0.05) -> dict:
    n = len(flags)
    k = sum(1 for x in flags if x)
    lo, hi = clopper_pearson(k, n, alpha=alpha)
    return {"k": k, "n": n, "rate": (k / n) if n else float("nan"), "ci95": [lo, hi]}


def rate_with_cluster_ci(
    flags: dict[str, bool],
    cluster_of: dict[str, str],
    *,
    B: int,
    rng: np.random.Generator,
    alpha: float = 0.05,
) -> dict:
    """Share of texts with a flag, with a 95% interval that resamples whole clusters (volumes).

    Texts from one volume are not independent, so the interval resamples volumes with
    replacement (B times) and takes the share over the texts they hold. A text with no
    cluster is its own cluster.
    """
    groups: dict[str, list[bool]] = {}
    for tid, f in flags.items():
        groups.setdefault(str(cluster_of.get(tid) or tid), []).append(bool(f))
    n, k = len(flags), sum(1 for f in flags.values() if f)
    out = {"k": k, "n": n, "clusters": len(groups), "rate": (k / n) if n else float("nan"),
           "ci95": [float("nan"), float("nan")]}
    if not groups:
        return out
    ks = np.array([sum(g) for g in groups.values()], dtype=float)
    ns = np.array([len(g) for g in groups.values()], dtype=float)
    idx = rng.integers(0, len(groups), size=(B, len(groups)))
    rates = ks[idx].sum(axis=1) / ns[idx].sum(axis=1)
    out["ci95"] = [float(np.quantile(rates, alpha / 2)), float(np.quantile(rates, 1 - alpha / 2))]
    return out
