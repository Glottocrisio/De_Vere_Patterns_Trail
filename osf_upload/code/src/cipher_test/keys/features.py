from __future__ import annotations

from collections import defaultdict
from typing import Any

from cipher_test.keys.acrostic import indent_subset_acrostic, line_initial_acrostic, match_number_word
from cipher_test.keys.gematria import gematria, initials_from_signature, letter_count
from cipher_test.schema import TextRecord
from cipher_test.tokenize import C_A, tokenize_record, tokenize_text

# Features whose values count toward KT2 "attested by at least two features".
# F7 (acrostic of flush / indented lines) was added for PROTOCOL O8.
MIRROR_FEATURE_IDS = frozenset({"F2", "F3", "F4", "F5", "F6", "F7"})


def feature_values(
    rec: TextRecord,
    lexicon: dict[int, list[str]],
    *,
    alphabet: int = 24,
    include_counts: bool = False,
    include_date_digits: bool = False,
    include_syllable_mode: bool = False,
) -> dict[str, list[int]]:
    """Compute mirror (and optional broad) features. Same code for every text."""
    feats: dict[str, list[int]] = {}

    if rec.layout_fidelity != "none":
        sizes = [len(g.lines) for g in rec.groups if g.lines]
        if 2 <= len(sizes) <= 4:
            feats["F1"] = sizes

    if rec.title_as_printed.strip():
        n = letter_count(rec.title_as_printed)
        if n:
            feats["F2"] = [n]

    if rec.author_attributed.strip():
        n = letter_count(rec.author_attributed)
        if n:
            feats["F3"] = [n]

    if rec.signature_as_printed.strip():
        g = gematria(rec.signature_as_printed, alphabet=alphabet)
        if g:
            feats["F4"] = [g]
        inits = initials_from_signature(rec.signature_as_printed)
        vals = [gematria(ch, alphabet=alphabet) for ch in inits]
        vals = [v for v in vals if v]
        if vals:
            feats["F5"] = vals

    if rec.layout_fidelity != "none" and rec.all_lines():
        f6: list[int] = []
        nlines = len(rec.all_lines())
        for j in range(2, min(5, nlines) + 1):
            acr = line_initial_acrostic(rec, j)
            f6.extend(match_number_word(acr, lexicon))
        if f6:
            feats["F6"] = sorted(set(f6))

    # F7: line-initial acrostic of the flush lines only, and of the indented lines only,
    # first j lines of that level (j = 2-5). Needs recorded indentation and both levels
    # present (PROTOCOL O8). Offered to every text, target or control.
    if rec.indent_known():
        levels = {ln.indent > 0 for ln in rec.all_lines() if ln.indent is not None}
        if levels == {False, True}:
            f7: list[int] = []
            for indented in (False, True):
                n_level = sum(1 for ln in rec.all_lines() if ((ln.indent or 0) > 0) == indented)
                for j in range(2, min(5, n_level) + 1):
                    f7.extend(match_number_word(indent_subset_acrostic(rec, j, indented), lexicon))
            if f7:
                feats["F7"] = sorted(set(f7))

    if include_counts:
        tokens = tokenize_record(rec, C_A)
        feats.setdefault("B_wordcount", [len(tokens)])
        lines = rec.all_lines()
        if lines:
            feats.setdefault("B_linecount", [len(lines)])
            feats.setdefault("B_firstline_letters", [letter_count(lines[0].text)])
            feats["B_firstline_words"] = [len(tokenize_text(lines[0].text, C_A))]
        feats.setdefault("B_lettercount", [letter_count(rec.body_text())])

    if include_date_digits and rec.date:
        ds = [int(ch) for ch in str(int(rec.date)) if ch.isdigit() and ch != "0"]
        if ds:
            feats["B_date_digits"] = ds
            feats["B_date_digitsum"] = [sum(int(ch) for ch in str(int(rec.date)) if ch.isdigit())]

    if include_syllable_mode:
        syl = [ln.syllables for ln in rec.all_lines() if ln.syllables]
        if syl:
            # modal syllables per line
            counts: dict[int, int] = defaultdict(int)
            for s in syl:
                counts[s] += 1
            mode = max(counts.values())
            modes = sorted(k for k, v in counts.items() if v == mode)
            feats["B_syllable_mode"] = modes

    return feats


def attestation_map(feats: dict[str, list[int]], feature_ids: set[str] | None = None) -> dict[int, set[str]]:
    """value -> set of feature ids that attest it."""
    out: dict[int, set[str]] = defaultdict(set)
    for fid, vals in feats.items():
        if feature_ids is not None and fid not in feature_ids:
            continue
        for v in vals:
            out[int(v)].add(fid)
    return dict(out)
