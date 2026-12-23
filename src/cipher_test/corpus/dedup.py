from __future__ import annotations

import re

from datasketch import MinHash, MinHashLSH

from cipher_test.schema import TextRecord
from cipher_test.tokenize import C_A, tokenize_record


def _norm_text(rec: TextRecord) -> str:
    toks = [t.lower() for t in tokenize_record(rec, C_A)]
    return " ".join(toks)


def _minhash(text: str, num_perm: int = 128) -> MinHash:
    m = MinHash(num_perm=num_perm)
    shingles = set()
    words = text.split()
    if len(words) < 3:
        for w in words:
            m.update(w.encode("utf-8"))
        return m
    for i in range(len(words) - 2):
        sh = " ".join(words[i : i + 3])
        shingles.add(sh)
    for s in shingles:
        m.update(s.encode("utf-8"))
    return m


def drop_duplicates(
    recs: list[TextRecord],
    targets: list[TextRecord],
    threshold: float = 0.8,
) -> tuple[list[TextRecord], list[tuple[str, str, float]]]:
    """Drop controls that duplicate a target or another control (Jaccard ≥ threshold)."""
    lsh = MinHashLSH(threshold=threshold, num_perm=128)
    hashes: dict[str, MinHash] = {}
    dropped: list[tuple[str, str, float]] = []

    def add(rec: TextRecord) -> None:
        mh = _minhash(_norm_text(rec))
        hashes[rec.id] = mh
        lsh.insert(rec.id, mh)

    for t in targets:
        add(t)

    kept: list[TextRecord] = []
    for rec in recs:
        mh = _minhash(_norm_text(rec))
        near = lsh.query(mh)
        dup_of = None
        score = 0.0
        for other in near:
            j = mh.jaccard(hashes[other])
            if j >= threshold:
                dup_of = other
                score = j
                break
        if dup_of:
            dropped.append((rec.id, dup_of, score))
            continue
        hashes[rec.id] = mh
        lsh.insert(rec.id, mh)
        kept.append(rec)
    return kept, dropped
