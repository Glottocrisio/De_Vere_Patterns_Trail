from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterator

from cipher_test.keys.features import feature_values
from cipher_test.keys.templates import kt1_keys, kt2_keys
from cipher_test.schema import TextRecord
from cipher_test.tokenize import Convention, mirror_conventions, unique_conventions_for


@dataclass(frozen=True)
class KeyCandidate:
    key: tuple[int, ...]
    source: str  # KT1 / KT2 / fixed / broad
    start: int = 0
    direction: str = "forward"
    alphabet: int = 24


@dataclass
class SearchItem:
    key: tuple[int, ...]
    convention: Convention
    start: int
    direction: str
    source: str
    alphabet: int = 24


def _candidates_from_features(
    rec: TextRecord,
    menu: dict[str, Any],
    lexicon: dict[int, list[str]],
) -> list[KeyCandidate]:
    lo = int(menu.get("key_value_min", 1))
    hi = int(menu.get("key_value_max", 30))
    alphabets = list(menu.get("gematria_alphabets") or [24])
    cands: list[KeyCandidate] = []
    seen: set[tuple] = set()
    for alph in alphabets:
        feats = feature_values(
            rec,
            lexicon,
            alphabet=int(alph),
            include_counts=bool(menu.get("include_counts")),
            include_date_digits=bool(menu.get("include_date_digits")),
            include_syllable_mode=bool(menu.get("include_syllable_mode")),
        )
        if menu.get("include_kt1", True):
            for k in kt1_keys(
                feats,
                reverse=bool(menu.get("include_kt1_reversed")),
                rotate=bool(menu.get("include_kt1_rotated")),
            ):
                if all(lo <= x <= hi for x in k):
                    cands.append(KeyCandidate(key=k, source="KT1", alphabet=int(alph)))
        kt2 = kt2_keys(
            feats,
            lengths=list(menu.get("key_lengths") or [2, 3]),
            allow_singly_attested=bool(menu.get("allow_singly_attested")),
            allow_repeats=bool(menu.get("allow_repeats")),
            lo=lo,
            hi=hi,
        )
        for k in kt2:
            cands.append(KeyCandidate(key=k, source="KT2", alphabet=int(alph)))
        if menu.get("include_counts") or menu.get("include_date_digits") or menu.get("include_syllable_mode"):
            extra_vals: list[int] = []
            for fid, vals in feats.items():
                if fid.startswith("B_"):
                    extra_vals.extend(vals)
            extra_vals = [v for v in extra_vals if lo <= v <= hi]
            from itertools import permutations
            lengths = list(menu.get("key_lengths") or [2, 3])
            uniq = sorted(set(extra_vals))
            for L in lengths:
                if L > len(uniq):
                    continue
                for tup in permutations(uniq, L):
                    cands.append(KeyCandidate(key=tup, source="broad", alphabet=int(alph)))
    out: list[KeyCandidate] = []
    starts = list(menu.get("start_offsets") or [0])
    directions = ["forward"]
    if menu.get("reverse_direction"):
        directions.append("reverse")
    for c in cands:
        for s in starts:
            for d in directions:
                ident = (c.key, c.source, int(s), d, c.alphabet)
                if ident in seen:
                    continue
                seen.add(ident)
                out.append(
                    KeyCandidate(
                        key=c.key,
                        source=c.source,
                        start=int(s),
                        direction=d,
                        alphabet=c.alphabet,
                    )
                )
    return out


def conventions_for_menu(menu: dict[str, Any]) -> list[Convention]:
    conv_cfg = menu.get("conventions") or {}
    hy = conv_cfg.get("hyphen") or ["split", "join"]
    ini = conv_cfg.get("initials") or ["split", "join"]
    ti = conv_cfg.get("title") or ["include", "exclude"]
    si = conv_cfg.get("signature") or ["include", "exclude"]
    amp = conv_cfg.get("ampersand") or ["token"]
    out: list[Convention] = []
    for h in hy:
        for i in ini:
            for t in ti:
                for s in si:
                    for a in amp:
                        out.append(
                            Convention(hyphen=h, initials=i, title=t, signature=s, ampersand=a)
                        )
    return out


def key_search_space(
    rec: TextRecord,
    menu: dict[str, Any],
    lexicon: dict[int, list[str]],
) -> list[SearchItem]:
    """Search space for one text. Identical function for targets and controls."""
    convs = unique_conventions_for(rec, conventions_for_menu(menu))
    items: list[SearchItem] = []
    for cand in _candidates_from_features(rec, menu, lexicon):
        for conv in convs:
            items.append(
                SearchItem(
                    key=cand.key,
                    convention=conv,
                    start=cand.start,
                    direction=cand.direction,
                    source=cand.source,
                    alphabet=cand.alphabet,
                )
            )
    return items


def k_tried(rec: TextRecord, menu: dict[str, Any], lexicon: dict[int, list[str]]) -> int:
    return len(key_search_space(rec, menu, lexicon))
