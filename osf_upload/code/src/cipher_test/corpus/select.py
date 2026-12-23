from __future__ import annotations

import re
from typing import Any

from cipher_test.schema import TextRecord


def classify_genre(rec: TextRecord, genre_map: dict[str, Any]) -> TextRecord:
    if rec.genre_evidence == "manual" and rec.genre != "other":
        return rec
    if rec.genre_evidence == "tei_div_type" and rec.genre != "other":
        return rec
    # Greg paratexts found through a printed running head ("The Epistle Dedicatory" over a
    # dedication whose own heading names only the dedicatee): the running head is the genre label.
    if rec.genre_evidence == "running_head" and rec.genre != "other":
        return rec
    title = " ".join(
        [
            rec.title_as_printed,
            rec.body_text()[:200],
        ]
    )
    for rule in genre_map.get("title_regex") or []:
        if re.search(rule["pattern"], title, flags=re.I):
            rec.genre = rule["genre"]
            rec.genre_evidence = "title_regex"
            return rec
    return rec


# Frequent English function words in period spelling. Their share of a text's words separates
# English paratexts (typically 0.2-0.35) from Latin or Greek ones (< 0.1).
ENGLISH_FUNCTION_WORDS = frozenset(
    "the and of to in that is his my thy with for not this be but a as thou all your you by it "
    "he which me thee her our their are was so or on from shall i".split()
)


def english_ratio(text: str) -> float:
    words = re.findall(r"[a-z]+", text.lower())
    return sum(w in ENGLISH_FUNCTION_WORDS for w in words) / len(words) if words else 0.0


def select_candidates(
    recs: list[TextRecord],
    genre_map: dict[str, Any],
    date_lo: int,
    date_hi: int,
    min_english_ratio: float = 0.10,
) -> list[TextRecord]:
    """Candidate controls: classified, not a target, dated in range, English (README 6.1).

    Records marked ``extra["excluded"]`` (a Greg paratext from a target volume) or
    ``extra["complete"] = False`` (a Greg transcription that omits part of the text) are
    never controls.
    """
    out: list[TextRecord] = []
    for rec in recs:
        rec = classify_genre(rec, genre_map)
        if rec.is_target:
            continue
        if rec.extra.get("excluded") or rec.extra.get("complete") is False:
            continue
        if rec.date is None or not (date_lo <= rec.date <= date_hi):
            continue
        if english_ratio(rec.body_text()) < min_english_ratio:
            continue
        out.append(rec)
    return out
