"""Sensitivity analysis wrappers (length windows, min_len, exclusions)."""

from __future__ import annotations

from cipher_test.corpus.strata import build_strata, in_window, word_count_ca
from cipher_test.schema import TextRecord


def is_jonson(rec: TextRecord) -> bool:
    blob = " ".join(
        [rec.author_attributed, rec.signature_as_printed, rec.title_as_printed, rec.source]
    ).lower()
    return "jonson" in blob or "johnson" in blob and "ben" in blob


def exclude_jonson(recs: list[TextRecord]) -> list[TextRecord]:
    return [r for r in recs if not is_jonson(r)]


def exclude_title_regex(recs: list[TextRecord]) -> list[TextRecord]:
    return [r for r in recs if r.genre_evidence != "title_regex"]
