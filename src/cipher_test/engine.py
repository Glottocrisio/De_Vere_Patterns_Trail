from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

import numpy as np

from cipher_test.cipher import Extraction, extract
from cipher_test.coherence.kneser_ney import KneserNeyLM
from cipher_test.coherence.null import NullDist, foot_chunks_of, null_distribution
from cipher_test.coherence.score import mean_log10p
from cipher_test.feet import foot_pieces, line_feet, record_feet
from cipher_test.keys.menus import SearchItem, key_search_space
from cipher_test.schema import TextRecord
from cipher_test.tokenize import C_A, Convention, tokenize_record, tokenize_text


@dataclass
class ScoredExtraction:
    text_id: str
    key: tuple[int, ...]
    convention: str
    source: str
    start: int
    direction: str
    message: str
    positions: list[int]
    L: int
    N: int
    key_sum: int
    exhaustion: bool
    closure: bool
    coverage_gap: int
    score: float | None
    z: float | None
    percentile: float | None
    dropped_short: bool = False
    unit: str = "words"
    # attested value m with key_sum * m == N (the "(11+9) x 2 = 40" kind of coincidence)
    multiplier: int | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["key"] = list(self.key)
        return d


COUNTING_UNITS = ("words", "metrical_feet")

# Power analysis only (stats/power.py): a planted message is stored on a copy of a record as
# extra[PLANT_KEY] = {unit: {body_index: token}}. Body indices count from the first body
# token, so the plant stays on the same body slots whichever title/signature switch is used.
PLANT_KEY = "_plant"


def _unit_head_tail(rec: TextRecord, convention: Convention, unit: str) -> tuple[int, int]:
    """Number of title tokens before the body and signature tokens after it."""
    def count(text: str) -> int:
        if not text.strip():
            return 0
        return len(line_feet(text)) if unit == "metrical_feet" else len(tokenize_text(text, convention))

    head = count(rec.title_as_printed) if convention.title == "include" else 0
    tail = count(rec.signature_as_printed) if convention.signature == "include" else 0
    return head, tail


def body_span(rec: TextRecord, convention: Convention, unit: str) -> tuple[int, int]:
    """(first body index, number of body tokens) in ``unit_tokens(rec, convention, unit)``."""
    head, tail = _unit_head_tail(rec, convention, unit)
    return head, len(unit_tokens(rec, convention, unit)) - head - tail


def unit_tokens(rec: TextRecord, convention: Convention, unit: str) -> list[str]:
    """The token stream a key counts over. Shared by extraction and the null draws."""
    if unit == "metrical_feet":
        tokens = record_feet(rec)
        if convention.title == "include" and rec.title_as_printed:
            tokens = line_feet(rec.title_as_printed) + tokens
        if convention.signature == "include" and rec.signature_as_printed:
            tokens = tokens + line_feet(rec.signature_as_printed)
    elif unit == "words":
        tokens = tokenize_record(rec, convention)
    else:
        raise ValueError(f"unknown counting unit {unit!r}")
    plant = (rec.extra or {}).get(PLANT_KEY, {}).get(unit)
    if plant:
        head, tail = _unit_head_tail(rec, convention, unit)
        tokens = list(tokens)
        for i, tok in plant.items():
            j = head + int(i)
            if head <= j < len(tokens) - tail:
                tokens[j] = tok
    return tokens


def lm_tokens(seq: list[str], unit: str) -> list[str]:
    """Tokens the LM scores: a foot ("·uer had") is scored as its syllable chunks ("uer", "had")."""
    if unit == "metrical_feet":
        return foot_chunks_of(seq)
    return list(seq)


FEET_NULLS = ("matched", "plain")


def _matched(unit: str, feet_null: str) -> bool:
    if feet_null not in FEET_NULLS:
        raise ValueError(f"feet_null must be one of {FEET_NULLS}, not {feet_null!r}")
    return unit == "metrical_feet" and feet_null == "matched"


def null_classes(tokens: list[str], unit: str, feet_null: str) -> np.ndarray | None:
    """Class of each token for a matched null (feet: number of word-piece chunks), else None.

    Matched (config ``feet_null: matched``): every null draw has as many feet with 0, 1 and
    2 word-piece chunks as the message, so a message is neither rewarded nor penalised for
    landing on whole words (PROTOCOL, "Review of 2026-12-16", point 4). Words: always plain.
    """
    if not _matched(unit, feet_null):
        return None
    return np.fromiter((foot_pieces(t) for t in tokens), dtype=int, count=len(tokens))


def null_counts(message: list[str], unit: str, feet_null: str) -> dict[int, int] | None:
    """How many message tokens fall in each class (see null_classes), or None for a plain null."""
    if not _matched(unit, feet_null):
        return None
    counts: dict[int, int] = {}
    for t in message:
        c = foot_pieces(t)
        counts[c] = counts.get(c, 0) + 1
    return counts


def counts_key(counts: dict[int, int] | None) -> tuple:
    return tuple(sorted(counts.items())) if counts else ()


def attested_multiplier(N: int, key_sum: int, attested: set[int] | None) -> int | None:
    if not attested or key_sum <= 0 or N % key_sum:
        return None
    m = N // key_sum
    return m if m in attested else None


def extract_item(
    rec: TextRecord,
    item: SearchItem,
    *,
    counting_unit: str = "words",
    closure_alt_enabled: bool = False,
) -> Extraction:
    tokens = unit_tokens(rec, item.convention, counting_unit)
    return extract(
        tokens,
        item.key,
        start=item.start,
        closure_alt_enabled=closure_alt_enabled,
        direction=item.direction,
    )


def score_search_space(
    rec: TextRecord,
    items: list[SearchItem],
    lm: KneserNeyLM | None,
    rng: np.random.Generator,
    *,
    min_len: int,
    null_draws: int,
    bos: bool,
    eos: bool,
    counting_unit: str = "words",
    closure_alt_enabled: bool = False,
    cache: dict | None = None,
    score: bool = True,
    attested: set[int] | None = None,
    feet_null: str = "matched",
) -> list[ScoredExtraction]:
    cache = cache if cache is not None else {}
    out: list[ScoredExtraction] = []
    token_cache: dict[str, list[str]] = {}
    class_cache: dict[str, np.ndarray | None] = {}
    for item in items:
        ext = extract_item(
            rec, item, counting_unit=counting_unit, closure_alt_enabled=closure_alt_enabled
        )
        dropped = ext.L < min_len
        raw = z = pct = None
        if score and lm is not None and not dropped:
            conv_key = item.convention.name + "|" + counting_unit + "|" + item.direction
            if conv_key not in token_cache:
                token_cache[conv_key] = unit_tokens(rec, item.convention, counting_unit)
            tokens = token_cache[conv_key]
            if conv_key not in class_cache:
                class_cache[conv_key] = null_classes(tokens, counting_unit, feet_null)
            counts = null_counts(ext.message, counting_unit, feet_null)
            raw = mean_log10p(lm, lm_tokens(ext.message, counting_unit), bos=bos, eos=eos)
            nd = null_distribution(
                tokens,
                ext.L,
                lm,
                rng,
                R=null_draws,
                bos=bos,
                eos=eos,
                cache=cache,
                cache_key=(rec.id, conv_key, ext.L, counts_key(counts)),
                flatten=counting_unit == "metrical_feet",
                classes=class_cache[conv_key],
                counts=counts,
            )
            z = nd.z(raw)
            pct = nd.percentile(raw)
        out.append(
            ScoredExtraction(
                text_id=rec.id,
                key=item.key,
                convention=item.convention.name,
                source=item.source,
                start=item.start,
                direction=item.direction,
                message=ext.message_str,
                positions=ext.positions,
                L=ext.L,
                N=ext.N,
                key_sum=ext.key_sum,
                exhaustion=ext.exhaustion,
                closure=ext.closure,
                coverage_gap=ext.coverage_gap,
                score=raw,
                z=z,
                percentile=pct,
                dropped_short=dropped,
                unit=counting_unit,
                multiplier=attested_multiplier(ext.N, ext.key_sum, attested),
            )
        )
    return out


def zmax_of(rows: Iterable[ScoredExtraction]) -> float | None:
    zs = [r.z for r in rows if r.z is not None and not r.dropped_short]
    if not zs:
        return None
    return max(zs)


def best_row(rows: list[ScoredExtraction]) -> ScoredExtraction | None:
    scored = [r for r in rows if r.z is not None and not r.dropped_short]
    if not scored:
        return None
    return max(scored, key=lambda r: r.z or float("-inf"))
