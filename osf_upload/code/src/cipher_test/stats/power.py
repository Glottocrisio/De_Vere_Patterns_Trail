"""Positive control (README §8.5): plant a natural message in a control and see if the test finds it.

A trial takes a control text (the host) and one key the procedure itself would try on it,
writes a natural L-unit phrase from the LM's held-out volumes into the positions that key
reads, and runs the scoring again on the planted copy. The trial is a detection when the
planted copy's statistic beats the other controls of the stratum at level alpha, with the
same rank p-value as the primary test.

Three arms, matching the three arms of the main analysis (the CLI builds each arm's
statistic and plant positions):

* orders (primary for H1 and H2): the phrase goes where the claimed key reads, in the
  claimed unit, and the statistic is the best z over every order of the key numbers, in the
  stratum's test units (S1 words, S2 metrical feet), under the published splittings;
* fixed (supporting): the claimed key in the claimed unit; the statistic is the best z of
  that key over the published splittings;
* derived (supporting): the key is drawn from the host's own derived search space and the
  statistic is Zmax over that whole search space, in every counting unit of the stratum.

Only hosts that offer a key whose extraction has exactly L units can carry an L-unit
message, so the power at L is conditional on that, as the target's own key is.
"""
from __future__ import annotations

import dataclasses
from typing import Callable, Sequence

import numpy as np

from cipher_test.engine import PLANT_KEY, body_span, extract_item
from cipher_test.feet import foot_chunks, line_feet
from cipher_test.keys.menus import SearchItem
from cipher_test.schema import TextRecord
from cipher_test.stats.primary import one_sided_rank_p
from cipher_test.tokenize import C_A, tokenize_record


def phrase_docs(holdout: Sequence[TextRecord]) -> list[list[str]]:
    """Word streams of the held-out volumes (never seen by the LM in training)."""
    docs = [tokenize_record(r, C_A) for r in holdout]
    return [d for d in docs if len(d) >= 40]


def natural_phrase(docs: list[list[str]], L: int, unit: str, rng: np.random.Generator) -> list[str]:
    """A contiguous L-unit stretch of a held-out text: L words, or L metrical feet."""
    if not docs:
        raise ValueError("no held-out documents to draw phrases from")
    for _ in range(100):
        d = docs[int(rng.integers(0, len(docs)))]
        if unit == "words":
            if len(d) < L:
                continue
            s = int(rng.integers(0, len(d) - L + 1))
            return d[s : s + L]
        # feet: syllabify a window of words, then take L whole feet from inside it
        width = 2 * L + 4
        if len(d) < width:
            continue
        s = int(rng.integers(0, len(d) - width + 1))
        feet = [f for f in line_feet(" ".join(d[s : s + width])) if len(foot_chunks(f)) == 2]
        if len(feet) < L + 1:
            continue
        f0 = int(rng.integers(0, len(feet) - L))
        return feet[f0 : f0 + L]
    raise ValueError(f"could not draw a {L}-unit phrase in {unit}")


def plant(rec: TextRecord, item: SearchItem, unit: str, phrase: list[str], tag: str) -> TextRecord | None:
    """A copy of ``rec`` with ``phrase`` written at the positions ``item`` reads in ``unit``.

    Returns None when the key does not read exactly len(phrase) units, reads backwards, or
    touches the title or signature (those carry the key's own features and stay as printed).
    The copy gets a new id so no cached null distribution of the original is reused.
    """
    if item.direction != "forward":
        return None
    ext = extract_item(rec, item, counting_unit=unit)
    if ext.L != len(phrase):
        return None
    head, n_body = body_span(rec, item.convention, unit)
    slots = [p - 1 - head for p in ext.positions]
    if any(i < 0 or i >= n_body for i in slots):
        return None
    planted = dict((rec.extra or {}).get(PLANT_KEY, {}))
    planted[unit] = {str(i): tok for i, tok in zip(slots, phrase)}
    extra = dict(rec.extra or {})
    extra[PLANT_KEY] = planted
    return dataclasses.replace(rec, id=f"{rec.id}#{tag}", extra=extra)


def host_items(items: list[SearchItem], rec: TextRecord, unit: str, L: int) -> list[SearchItem]:
    """Items of ``rec`` that read exactly L units of ``unit`` from the body, forwards."""
    out = []
    for it in items:
        if it.direction != "forward":
            continue
        ext = extract_item(rec, it, counting_unit=unit)
        if ext.L != L:
            continue
        head, n_body = body_span(rec, it.convention, unit)
        if all(0 <= p - 1 - head < n_body for p in ext.positions):
            out.append(it)
    return out


def power_at_length(
    hosts: dict[str, tuple[TextRecord, list[SearchItem]]],
    reference: dict[str, float],
    L: int,
    unit: str,
    n_plant: int,
    docs: list[list[str]],
    statistic: Callable[[TextRecord], float | None],
    *,
    alpha: float,
    seed: Sequence[int],
) -> dict:
    """Detection rate of planted L-unit phrases.

    ``hosts`` maps a control id to (record, items that read exactly L units). ``reference``
    maps control ids to their statistic; a trial is compared with every control but its host.
    ``statistic`` recomputes that statistic on a planted record. Each trial has its own seed
    (``seed`` + trial number), so a run can be resumed or repeated exactly.
    """
    usable = {cid: v for cid, v in hosts.items() if v[1]}
    n_ref = max(len(reference) - 1, 0)
    min_p = 1.0 / (1 + n_ref) if n_ref else 1.0
    out: dict = {
        "L": L,
        "unit": unit,
        "hosts": len(usable),
        "n_ref": n_ref,
        "min_p": min_p,
        "attainable": min_p <= alpha,
        "tried": 0,
        "detected": 0,
        "rate": None,
        "trials": [],
    }
    if not usable:
        out["note"] = f"no control offers a key reading {L} {unit}"
        return out
    if not out["attainable"]:
        out["rate"] = 0.0
        out["note"] = (
            f"only {n_ref + 1} controls have a statistic, so p cannot fall below {min_p:.3f} "
            f"(alpha {alpha}); power is 0 without planting"
        )
        return out
    ids = sorted(usable)
    for k in range(n_plant):
        rng = np.random.default_rng([*seed, L, k])
        host_id = ids[int(rng.integers(0, len(ids)))]
        rec, items = usable[host_id]
        item = items[int(rng.integers(0, len(items)))]
        phrase = natural_phrase(docs, L, unit, rng)
        planted = plant(rec, item, unit, phrase, tag=f"plant{L}_{k}")
        if planted is None:
            continue
        z = statistic(planted)
        ref = [v for cid, v in reference.items() if cid != host_id]
        p, _, _ = one_sided_rank_p(z if z is not None else float("-inf"), ref)
        out["trials"].append(
            {"host": host_id, "key": list(item.key), "convention": item.convention.name,
             "phrase": " ".join(phrase), "stat": z, "p": p}
        )
    ps = [t["p"] for t in out["trials"]]
    out["tried"] = len(ps)
    out["detected"] = sum(p <= alpha for p in ps)
    out["rate"] = out["detected"] / len(ps) if ps else None
    # Holm with two hypotheses: the smaller p must clear alpha/2.
    out["rate_holm_first"] = sum(p <= alpha / 2 for p in ps) / len(ps) if ps else None
    return out
