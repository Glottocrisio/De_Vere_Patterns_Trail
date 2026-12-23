from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from cipher_test.coherence.kneser_ney import KneserNeyLM
from cipher_test.coherence.score import mean_log10p_batch
from cipher_test.feet import foot_chunks


def foot_chunks_of(feet: list[str]) -> list[str]:
    """Feet as the LM scores them: every foot split into its syllable chunks, marks dropped."""
    return [c for f in feet for c in foot_chunks(f)]


@dataclass
class NullDist:
    mean: float
    sd: float
    scores: np.ndarray

    def z(self, score: float) -> float:
        if self.sd <= 0:
            return 0.0
        return (score - self.mean) / self.sd

    def percentile(self, score: float) -> float:
        if len(self.scores) == 0:
            return float("nan")
        return float(np.mean(self.scores <= score) * 100.0)


def order_preserving_subsequences(
    n: int,
    L: int,
    R: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """R draws of L increasing positions in 0..n-1."""
    if L > n or L < 1:
        return np.empty((0, L), dtype=int)
    # sample without replacement per draw
    out = np.empty((R, L), dtype=int)
    for i in range(R):
        idx = rng.choice(n, size=L, replace=False)
        idx.sort()
        out[i] = idx
    return out


def matched_subsequences(
    classes: np.ndarray,
    counts: dict[int, int],
    R: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """R order-preserving draws that take ``counts[c]`` positions of each class c.

    ``classes[j]`` is the class of token j (for feet: how many of its chunks are word
    pieces). Each draw picks its positions class by class, without replacement, then
    sorts them, so every draw has the same class mix as the message it is compared with.
    """
    L = int(sum(counts.values()))
    pools = [(np.flatnonzero(classes == c), int(k)) for c, k in sorted(counts.items()) if k > 0]
    if L < 1 or any(len(pool) < k for pool, k in pools):
        return np.empty((0, L), dtype=int)
    out = np.empty((R, L), dtype=int)
    for i in range(R):
        idx = np.concatenate([rng.choice(pool, size=k, replace=False) for pool, k in pools])
        idx.sort()
        out[i] = idx
    return out


def null_distribution(
    tokens: list[str],
    L: int,
    lm: KneserNeyLM,
    rng: np.random.Generator,
    R: int = 2000,
    bos: bool = True,
    eos: bool = False,
    cache: dict | None = None,
    cache_key: tuple | None = None,
    flatten: bool = False,
    classes: np.ndarray | None = None,
    counts: dict[int, int] | None = None,
) -> NullDist:
    """Score R order-preserving draws of L tokens.

    With ``flatten`` (metrical feet) each drawn foot is split into its syllable chunks
    before scoring, exactly as the extracted message is (engine.lm_tokens).
    With ``classes`` and ``counts`` the draws are matched: each takes ``counts[c]`` tokens
    of class c (matched_subsequences). ``cache_key`` must then include ``counts``.
    """
    if cache is not None and cache_key in cache:
        return cache[cache_key]
    n = len(tokens)
    if classes is not None and counts:
        draws = matched_subsequences(np.asarray(classes), counts, R, rng)
    else:
        draws = order_preserving_subsequences(n, L, R, rng)
    seqs = []
    for idx in draws:
        seq = [tokens[j] for j in idx]
        if flatten:
            seq = foot_chunks_of(seq)
        seqs.append(seq)
    scores = mean_log10p_batch(lm, seqs, bos=bos, eos=eos) if seqs else np.empty(0, dtype=float)
    scores = scores[np.isfinite(scores)]
    dist = NullDist(
        mean=float(np.mean(scores)) if len(scores) else 0.0,
        sd=float(np.std(scores, ddof=1)) if len(scores) > 1 else 0.0,
        scores=scores,
    )
    if cache is not None and cache_key is not None:
        cache[cache_key] = dist
    return dist
