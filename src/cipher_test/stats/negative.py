"""Negative controls (PROTOCOL step 2, kinds 2 and 3; README §8.6).

* Shuffled targets: the target's words in random order, same lines, same title and
  signature, run through the whole derived procedure. This shows what the search finds in
  scrambled versions of the same vocabulary and layout.
* Other keys: the real target read with every key of the claimed form (T1: all 3-number
  keys 1-30 in words; T2: all 2-number skip cycles on the feet), each under every mirror
  convention. This asks whether the claimed key is special, or whether many keys give
  something as readable. Keys with the claimed key's sum are summarised apart (README's
  "random keys matched in length and sum", done exhaustively).
"""
from __future__ import annotations

import dataclasses
from itertools import product

import numpy as np

from cipher_test.schema import TextRecord


def permute_tokens(tokens: list[str], rng: np.random.Generator) -> list[str]:
    idx = rng.permutation(len(tokens))
    return [tokens[i] for i in idx]


def permuted_record(rec: TextRecord, rng: np.random.Generator, tag: str) -> TextRecord:
    """The body's words shuffled across the whole body; every line keeps its word count.

    Title, signature, line groups and indentation stay as printed, so the layout features
    (and the keys they give) are those of the original. Features read from the words, such
    as acrostics, change with the words. Words are whitespace-separated as printed, so
    punctuation travels with its word.
    """
    lines = [ln for g in rec.groups for ln in g.lines]
    words = [ln.text.split() for ln in lines]
    pool = permute_tokens([w for ws in words for w in ws], rng)
    groups = []
    k = 0
    for g in rec.groups:
        new_lines = []
        for ln in g.lines:
            n = len(ln.text.split())
            new_lines.append(dataclasses.replace(ln, text=" ".join(pool[k : k + n])))
            k += n
        groups.append(dataclasses.replace(g, lines=new_lines))
    return dataclasses.replace(rec, id=f"{rec.id}#{tag}", groups=groups)


def keys_of_form(length: int, lo: int = 1, hi: int = 30) -> list[tuple[int, ...]]:
    """Every key of ``length`` values in lo..hi (repeats allowed)."""
    return [tuple(k) for k in product(range(lo, hi + 1), repeat=length)]


def summarise(values: list[float]) -> dict:
    a = np.array([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    if not len(a):
        return {"n": 0}
    return {
        "n": int(len(a)),
        "mean": float(a.mean()),
        "sd": float(a.std(ddof=1)) if len(a) > 1 else 0.0,
        "p50": float(np.percentile(a, 50)),
        "p90": float(np.percentile(a, 90)),
        "p95": float(np.percentile(a, 95)),
        "max": float(a.max()),
    }


def other_keys_summary(per_key: dict[tuple[int, ...], dict], claimed: tuple[int, ...], top: int = 10) -> dict:
    """Rank of the claimed key among all keys of its form, by best z over conventions.

    ``per_key`` maps a key to {"z": best z or None, "L": message length, "message": ...};
    keys whose message is shorter than min_len have z None and are left out of the ranks.
    """
    scored = {k: v for k, v in per_key.items() if v.get("z") is not None}
    zc = (per_key.get(tuple(claimed)) or {}).get("z")
    out: dict = {"claimed": list(claimed), "claimed_z": zc, "all": summarise([v["z"] for v in scored.values()])}
    same_sum = {k: v for k, v in scored.items() if sum(k) == sum(claimed)}
    out["same_sum"] = summarise([v["z"] for v in same_sum.values()])
    if zc is not None:
        for name, pool in (("all", scored), ("same_sum", same_sum)):
            others = [v["z"] for k, v in pool.items() if k != tuple(claimed)]
            ge = sum(z >= zc for z in others)
            out[name]["keys_at_or_above_claimed"] = ge
            out[name]["share_at_or_above_claimed"] = ge / len(others) if others else None
            # rank p of the claimed key among the keys of its form: (1 + at or above) / (1 + others)
            out[name]["rank_p"] = (1 + ge) / (1 + len(others))
    best = sorted(scored.items(), key=lambda kv: kv[1]["z"], reverse=True)[:top]
    out["top"] = [{"key": list(k), **v} for k, v in best]
    return out


def score_keys(
    rec: TextRecord,
    keys: list[tuple[int, ...]],
    conventions: list,
    unit: str,
    lm,
    rng: np.random.Generator,
    *,
    min_len: int,
    null_draws: int,
    bos: bool,
    eos: bool,
    feet_null: str = "matched",
) -> dict[tuple[int, ...], dict]:
    """Best z of each key over ``conventions``, read forwards from the start, in ``unit``.

    The same scoring as the fixed-key arm (engine.score_search_space), batched: messages are
    scored in one LM call per convention, and every key whose message has the same length
    under a convention (and, for a matched feet null, the same mix of word-piece feet)
    shares that null distribution.
    """
    from cipher_test.cipher import extract
    from cipher_test.coherence.null import null_distribution
    from cipher_test.coherence.score import mean_log10p_batch
    from cipher_test.engine import counts_key, lm_tokens, null_classes, null_counts, unit_tokens

    best: dict[tuple[int, ...], dict] = {}
    cache: dict = {}
    for conv in conventions:
        tokens = unit_tokens(rec, conv, unit)
        classes = null_classes(tokens, unit, feet_null)
        ok = []
        for k in keys:
            e = extract(tokens, k)
            if e.L >= min_len:
                ok.append((k, e))
        if not ok:
            continue
        raws = mean_log10p_batch(lm, [lm_tokens(e.message, unit) for _, e in ok], bos=bos, eos=eos)
        for (k, e), raw in zip(ok, raws):
            if not np.isfinite(raw):
                continue
            counts = null_counts(e.message, unit, feet_null)
            nd = null_distribution(
                tokens, e.L, lm, rng, R=null_draws, bos=bos, eos=eos,
                cache=cache, cache_key=(conv.name, unit, e.L, counts_key(counts)),
                flatten=unit == "metrical_feet", classes=classes, counts=counts,
            )
            z = nd.z(float(raw))
            cur = best.get(k)
            if cur is None or z > cur["z"]:
                best[k] = {"z": z, "L": e.L, "message": e.message_str, "convention": conv.name}
    for k in keys:
        best.setdefault(tuple(k), {"z": None})
    return best
