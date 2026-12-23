from __future__ import annotations

from typing import Any

from cipher_test.schema import TextRecord
from cipher_test.tokenize import C_A, tokenize_record


def word_count_ca(rec: TextRecord) -> int:
    return len(tokenize_record(rec, C_A))


def in_window(n: int, n_target: int, window: tuple[float, float]) -> bool:
    lo, hi = window
    return n_target * lo <= n <= n_target * hi


def build_strata(
    recs: list[TextRecord],
    targets: dict[str, TextRecord],
    genre_map: dict[str, Any],
    window: tuple[float, float],
) -> dict[str, list[TextRecord]]:
    t1 = targets["T1_sonnets_dedication"]
    t2 = targets["T2_to_the_reader"]
    n1 = word_count_ca(t1)
    n2 = word_count_ca(t2)
    s1_genres = set(genre_map["strata"]["S1"]["genres"])
    s2_genres = set(genre_map["strata"]["S2"]["genres"])
    s1: list[TextRecord] = []
    s2: list[TextRecord] = []
    for rec in recs:
        n = word_count_ca(rec)
        if rec.genre in s1_genres and in_window(n, n1, window):
            s1.append(rec)
        elif rec.genre in s2_genres and in_window(n, n2, window):
            s2.append(rec)
    return {"S1": s1, "S2": s2}


def target_lengths(targets: dict[str, TextRecord]) -> dict[str, int]:
    return {tid: word_count_ca(rec) for tid, rec in targets.items()}
