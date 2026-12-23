from __future__ import annotations

from itertools import permutations, product

from cipher_test.keys.features import MIRROR_FEATURE_IDS, attestation_map, feature_values
from cipher_test.schema import TextRecord


def _in_range(seq: list[int], lo: int, hi: int) -> bool:
    return all(lo <= x <= hi for x in seq)


def kt1_keys(feats: dict[str, list[int]], *, reverse: bool = False, rotate: bool = False) -> list[tuple[int, ...]]:
    keys: list[tuple[int, ...]] = []
    seq = feats.get("F1")
    if not seq:
        return keys
    t = tuple(seq)
    keys.append(t)
    if reverse:
        keys.append(tuple(reversed(t)))
    if rotate:
        for i in range(1, len(t)):
            keys.append(t[i:] + t[:i])
    # unique, keep order
    seen: set[tuple[int, ...]] = set()
    out: list[tuple[int, ...]] = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            out.append(k)
    return out


def kt2_keys(
    feats: dict[str, list[int]],
    *,
    lengths: list[int],
    allow_singly_attested: bool,
    allow_repeats: bool,
    lo: int,
    hi: int,
    mirror_feature_ids: set[str] | None = None,
) -> list[tuple[int, ...]]:
    ids = mirror_feature_ids or set(MIRROR_FEATURE_IDS)
    attested = attestation_map(feats, ids)
    if allow_singly_attested:
        values = sorted(v for v in attested if lo <= v <= hi)
    else:
        values = sorted(v for v, src in attested.items() if len(src) >= 2 and lo <= v <= hi)
    keys: list[tuple[int, ...]] = []
    seen: set[tuple[int, ...]] = set()
    for L in lengths:
        if L < 1:
            continue
        if allow_repeats:
            pool = product(values, repeat=L)
        else:
            if L > len(values):
                continue
            pool = permutations(values, L)
        for tup in pool:
            if not _in_range(list(tup), lo, hi):
                continue
            if tup not in seen:
                seen.add(tup)
                keys.append(tup)
    return keys


def attested_values(
    rec: TextRecord,
    lexicon: dict[int, list[str]],
    *,
    min_sources: int = 2,
    mirror_feature_ids: set[str] | None = None,
    alphabet: int = 24,
) -> set[int]:
    """Values attested by at least ``min_sources`` distinct mirror features (F2-F7).

    Same rule as KT2. Used to flag the "key sum x attested value == N" coincidence
    (T2: (11 + 9) x 2 = 40 feet) on every text, target or control.
    """
    ids = mirror_feature_ids or set(MIRROR_FEATURE_IDS)
    feats = feature_values(rec, lexicon, alphabet=alphabet)
    return {v for v, src in attestation_map(feats, ids).items() if len(src) >= min_sources}
