from __future__ import annotations

import numpy as np
from sklearn.metrics import roc_auc_score

from cipher_test.coherence.kneser_ney import KneserNeyLM
from cipher_test.coherence.normalize import normalize_tokens
from cipher_test.coherence.null import order_preserving_subsequences
from cipher_test.coherence.score import mean_log10p_batch
from cipher_test.schema import TextRecord
from cipher_test.tokenize import C_A, tokenize_record


def contiguous_vs_random_auc(
    holdout: list[TextRecord],
    lm: KneserNeyLM,
    rng: np.random.Generator,
    lengths: list[int],
    n_pos: int = 200,
    n_neg: int = 200,
    bos: bool = True,
    eos: bool = False,
    kind: str = "modified",
) -> dict[int, float]:
    """ROC AUC: natural contiguous sequences vs random order-preserving subsequences."""
    docs = [normalize_tokens(tokenize_record(r, C_A)) for r in holdout]
    docs = [d for d in docs if len(d) >= max(lengths)]
    aucs: dict[int, float] = {}
    if not docs:
        return {L: float("nan") for L in lengths}
    for L in lengths:
        usable = [d for d in docs if len(d) >= L]
        if not usable:
            aucs[L] = float("nan")
            continue
        y = []
        seqs = []
        for _ in range(n_pos):
            doc = usable[int(rng.integers(0, len(usable)))]
            start = int(rng.integers(0, len(doc) - L + 1))
            seqs.append(doc[start : start + L])
            y.append(1)
        for _ in range(n_neg):
            doc = usable[int(rng.integers(0, len(usable)))]
            idx = order_preserving_subsequences(len(doc), L, 1, rng)[0]
            seqs.append([doc[j] for j in idx])
            y.append(0)
        s_arr = mean_log10p_batch(lm, seqs, bos=bos, eos=eos, kind=kind)
        y_arr = np.array(y)
        mask = np.isfinite(s_arr)
        if mask.sum() < 10 or len(set(y_arr[mask])) < 2:
            aucs[L] = float("nan")
        else:
            aucs[L] = float(roc_auc_score(y_arr[mask], s_arr[mask]))
    return aucs
