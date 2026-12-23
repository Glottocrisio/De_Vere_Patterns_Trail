from __future__ import annotations

import numpy as np

from cipher_test.coherence.kneser_ney import KneserNeyLM
from cipher_test.coherence.normalize import normalize_tokens


def mean_log10p(
    lm: KneserNeyLM,
    tokens: list[str],
    *,
    bos: bool = True,
    eos: bool = False,
    kind: str = "modified",
) -> float:
    normed = normalize_tokens(tokens)
    if not normed:
        return float("nan")
    if kind == "modified":
        return lm.mean_log10p(normed, bos=bos, eos=eos)
    return lm.mean_log10p(normed, bos=bos, eos=eos, kind=kind)


def mean_log10p_batch(
    lm,
    seqs: list[list[str]],
    *,
    bos: bool = True,
    eos: bool = False,
    kind: str = "modified",
) -> np.ndarray:
    """mean_log10p for many sequences; one vectorised call when the LM offers it (compact model)."""
    if kind == "modified" and hasattr(lm, "mean_log10p_batch"):
        return np.asarray(lm.mean_log10p_batch([normalize_tokens(s) for s in seqs], bos=bos, eos=eos), dtype=float)
    return np.array([mean_log10p(lm, s, bos=bos, eos=eos, kind=kind) for s in seqs], dtype=float)
