"""Greg PDF parser (PROTOCOL step 1b).

The synthetic tests use made-up text in the Berger & Massai markup. The regression tests read
the PDFs themselves when they are present (data folders are git-ignored) and check structure
only, without storing any of the transcribed text here.
"""

from __future__ import annotations

import pytest

from cipher_test.config import ROOT
from cipher_test.corpus.select import select_candidates
from cipher_test.ingest.clean import INDENT_MARK
from cipher_test.ingest.greg_layout import Entry, Layout
from cipher_test.ingest.greg_pdf import (
    _catchword_matches,
    _is_next_leaf,
    _leaf_lines,
    clean_greg_text,
    ingest_greg_pdf,
    parse_greg_layout,
)
from cipher_test.schema import TextRecord

PDF_DIR = ROOT / "data" / "raw" / "pdfs"
PDF_811 = next(PDF_DIR.glob("Dataset 8.1.1*.pdf"), None) if PDF_DIR.exists() else None
PDF_821 = next(PDF_DIR.glob("Dataset 8.2.1*.pdf"), None) if PDF_DIR.exists() else None


# --- markup ---------------------------------------------------------------------------------


def test_clean_keeps_text_and_drops_markup():
    raw = (
        "[ornament] | [c] A Heading. | [p First line of prose, | [i] an indented line with a "
        "mark[mn a marginal note mn] in it, and knele[th] here. p] | [s] | second group"
    )
    out = clean_greg_text(raw).split("\n")
    assert out[0] == "A Heading."
    assert out[1] == ""  # a paragraph tag starts a new group
    assert out[2] == "First line of prose,"
    assert out[3].startswith(INDENT_MARK)
    assert "marginal" not in out[3] and "kneleth here." in out[3]
    assert out[-2:] == ["", "second group"]


def test_clean_joins_original_line_end_hyphens_and_drops_glued_note_digits():
    assert clean_greg_text("a bro= | ken word and a note5 here") == "a broken word and a note here"


def test_leaf_foot_signature_mark_and_catchword():
    lines, cw = _leaf_lines("text one | text two | a.ij. [cw] next,")
    assert lines == ["text one", "text two"] and cw == "next,"
    lines, cw = _leaf_lines("text one | last words A3 [cw] The")
    assert lines == ["text one", "last words"] and cw == "The"
    lines, cw = _leaf_lines("text one | T. K.")
    assert lines == ["text one", "T. K."] and cw == ""


def test_catchword_matching_allows_variant_spelling():
    assert _catchword_matches("swete", "sweete sappe")
    assert _catchword_matches("First", "Fyrst how")
    assert _catchword_matches("Expecta-", "Expectation.")
    assert not _catchword_matches("Enter", "Fortune")
    assert _catchword_matches("na-", "ture I haue")  # a word split across the page
    assert not _catchword_matches("na-", "The next")


def test_next_leaf_order():
    assert _is_next_leaf("a2", "a2v")
    assert _is_next_leaf("a2v", "a3")
    assert _is_next_leaf("A4v", "B1")
    assert not _is_next_leaf("a2", "a3")
    assert not _is_next_leaf("πA1v", "πA1+1")


# --- assembling paratexts from entries ------------------------------------------------------


def _layout(*entries: Entry, notes: dict[int, dict[int, str]] | None = None) -> Layout:
    return Layout(list(entries), notes or {0: {1: "12 Mar. 1600, 1600; STC 1; 4°"}})


def _leaf(loc: str, text: str, page: int = 0) -> Entry:
    return Entry("leaf", text, page, 0, loc=loc, pages=[page])


HEAD = Entry("work", "Greg 999, A Made-up Play, Nobody", 0, 0, pages=[0])
ED = Entry("edition", "", 0, 0, loc="999a", notes=[(0, 1)], pages=[0])
BODY = "one two three four five six seven eight nine ten"


def test_paratext_runs_over_leaves_joined_by_catchword_and_running_head():
    lay = _layout(
        HEAD,
        ED,
        _leaf("A1", "[ct] A MADE-UP PLAY | 1600."),
        _leaf("A2", f"[c] To the Reader. | {BODY} | and so it goes | A2 [cw] onward"),
        _leaf("A2v", f"[c] To the Reader. | onward still {BODY} | Farewell. | N. N."),
        Entry("leaf", "[c] A MADE-UP PLAY", 0, 0, loc="B1", part="HT", pages=[0]),
    )
    lay.entries[2].part = "TP"
    recs = parse_greg_layout(lay, "src")
    assert len(recs) == 1
    r = recs[0]
    assert r.id == "src_999a_A2" and r.genre == "to_the_reader" and r.date == 1600
    assert r.extra["leaves"] == ["A2", "A2v"] and r.extra["complete"]
    text = r.body_text()
    assert "To the Reader" not in text  # the running head is dropped
    assert "and so it goes onward still" in " ".join(text.split())
    assert r.signature_as_printed == "N. N."


def test_paratext_found_by_running_head_starts_at_its_real_heading():
    # The first heading names only the dedicatee and is not classified; the running head on
    # the next leaf ("The Epistle.") is, and the catchword ties the two leaves together.
    lay = _layout(
        HEAD,
        ED,
        _leaf("a2", f"[c To the good Lady Nobody. c] | {BODY} | so | a.ij. [cw] nanimous"),
        _leaf("a2v", f"[c] The Epistle. | nanimous words {BODY} | T. K."),
        Entry("omission", "", 0, 0, pages=[0]),
    )
    recs = parse_greg_layout(lay, "src")
    assert len(recs) == 1
    r = recs[0]
    assert r.extra["leaves"] == ["a2", "a2v"]
    assert r.title_as_printed == "To the good Lady Nobody."
    assert r.genre == "dedication" and r.genre_evidence == "running_head"
    assert "Epistle" not in r.body_text() and r.signature_as_printed == "T. K."


def test_paratext_ends_at_end_mark_and_unfinished_text_is_incomplete():
    lay = _layout(
        HEAD,
        ED,
        _leaf("A2", f"[c] To the Reader. | {BODY} | [c] The Prologue. | not part of it"),
        _leaf("A3", f"[c] The Epistle. | {BODY} and then | A3 [cw] lost"),
        Entry("omission", "", 0, 0, pages=[0]),
    )
    recs = parse_greg_layout(lay, "src")
    assert [r.genre for r in recs] == ["to_the_reader", "dedication"]
    assert "Prologue" not in recs[0].body_text() and recs[0].extra["complete"]
    assert recs[1].extra["complete"] is False  # its catchword leads into an omitted leaf


def test_target_volume_and_incomplete_records_are_not_controls():
    def rec(i: str, **extra) -> TextRecord:
        r = TextRecord(i, "Greg:x", 1600, "dedication", "title_regex", "To the Right Honourable", "", "")
        r.extra = dict(extra)
        r.groups = []
        return r

    genre_map = {"title_regex": [{"pattern": "to the (right|most)", "genre": "dedication"}]}
    recs = [rec("a", complete=True), rec("b", complete=False), rec("c", complete=True, excluded="target_volume")]
    for r in recs:
        r.body_text = lambda: "the and of to in that is his my"  # English enough
    assert [r.id for r in select_candidates(recs, genre_map, 1590, 1640)] == ["a"]


# --- regression on the PDFs -----------------------------------------------------------------


@pytest.mark.skipif(PDF_811 is None, reason="Greg PDFs not present (data folders are git-ignored)")
def test_cornelia_dedication_is_one_record():
    recs = [r for r in ingest_greg_pdf(PDF_811) if r.extra.get("edition") == "116AI"]
    ded = [r for r in recs if r.genre == "dedication"]
    assert len(ded) == 1
    r = ded[0]
    assert r.extra["leaves"] == ["a2", "a2v"]
    assert r.extra["printed_pages"] == [167]
    assert r.date == 1594 and r.extra["complete"]
    assert r.signature_as_printed == "T. K."
    assert r.title_as_printed.startswith("To the vertuously Noble")
    words = r.body_text().split()
    assert 240 <= len(words) <= 275
    assert "Epistle" not in " ".join(words)  # the running head of a2v is not in the text
    assert not any(w.rstrip(".,").isdigit() for w in words[:5])


@pytest.mark.skipif(PDF_821 is None, reason="Greg PDFs not present (data folders are git-ignored)")
def test_folio_to_the_reader_is_found_and_excluded():
    recs = ingest_greg_pdf(PDF_821)
    t2 = [r for r in recs if r.extra.get("loc") == "πA1v" and r.date == 1623]
    assert len(t2) == 1
    r = t2[0]
    assert r.genre == "to_the_reader" and r.extra.get("excluded") == "target_volume"
    assert r.signature_as_printed == "B. I."
    assert 60 <= len(r.body_text().split()) <= 80
    assert all(x.extra.get("excluded") for x in recs if "shakespeare_1623" in x.id)
