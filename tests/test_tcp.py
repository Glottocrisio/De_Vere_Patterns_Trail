"""EEBO-TCP ingest and selection (PROTOCOL D1). No network: synthetic files only."""

import csv
from pathlib import Path

from cipher_test.config import load_genre_map
from cipher_test.corpus.tcp_fetch import select_tcp
from cipher_test.ingest.tei import TARGET_TCP_IDS, ingest_tcp_dir

TEI = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><front>
<!-- a comment that used to crash the ingester -->
<div type="dedication"><head>To the right honourable the Earle</head>
<p>My good Lord, <note place="margin">Ps. 1.</note>accept this poore worke of mine.</p>
<closer><signed>Iohn Smith.</signed></closer></div>
<div type="printer_to_the_reader"><head>The Printer to the Reader.</head><p>Gentle reader, take it.</p></div>
<div type="encomium"><head>In praise of the Author.</head>
<lg><l>Thy verse is sweet,</l><l rend="indent">and so is thine,</l></lg></div>
<div type="chapter"><head>Chap. 1</head><p>Not a paratext.</p></div>
</front></text></TEI>"""


def _meta(path: Path, rows: list[dict]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["TCP", "Status", "Author", "Date", "Title"])
        w.writeheader()
        w.writerows(rows)
    return path


def test_tcp_ingest_paratexts_only_with_clean_body(tmp_path):
    d = tmp_path / "tcp"
    d.mkdir()
    (d / "A99999.xml").write_text(TEI, encoding="utf-8")
    (d / f"{sorted(TARGET_TCP_IDS)[0]}.xml").write_text(TEI, encoding="utf-8")  # target volume: skipped
    meta = _meta(tmp_path / "TCP.csv", [{"TCP": "A99999", "Status": "Free", "Author": "Smith, John, 1570-1630.", "Date": "1601", "Title": "x"}])
    recs = {r.extra["tcp_div_type"]: r for r in ingest_tcp_dir(d, load_genre_map(), meta)}
    assert set(recs) == {"dedication", "printer_to_the_reader", "encomium"}
    assert all(r.id.startswith("A99999") for r in recs.values())
    ded = recs["dedication"]
    body = ded.body_text()
    assert "Ps. 1." not in body and "right honourable" not in body and "Iohn Smith" not in body
    assert ded.title_as_printed.startswith("To the right")
    assert ded.signature_as_printed == "Iohn Smith." and ded.author_attributed == "Iohn Smith"
    assert ded.date == 1601 and ded.source.startswith("EEBO-TCP:")
    assert recs["printer_to_the_reader"].genre == "to_the_reader"
    assert recs["printer_to_the_reader"].author_attributed == ""  # printer, not the book's author
    enc = recs["encomium"]
    assert enc.genre == "commendatory_verse" and enc.layout_fidelity == "verse_lines"
    assert [ln.indent for ln in enc.all_lines()] == [0, 1]


def test_select_tcp_is_seeded_filtered_and_excludes_targets(tmp_path):
    rows = [{"TCP": f"A{i:05d}", "Status": "Free", "Author": "", "Date": str(1585 + i % 60), "Title": ""} for i in range(300)]
    rows += [{"TCP": "A11954", "Status": "Free", "Author": "", "Date": "1623", "Title": "F1"}]
    rows += [{"TCP": "B00001", "Status": "Restricted", "Author": "", "Date": "1600", "Title": ""}]
    meta = _meta(tmp_path / "TCP.csv", rows)
    a = select_tcp(meta, tmp_path / "m1.csv", 1590, 1640, sample=50, seed=1)
    b = select_tcp(meta, tmp_path / "m2.csv", 1590, 1640, sample=50, seed=1)
    assert a == b and len(a) == 50
    full = select_tcp(meta, tmp_path / "m3.csv", 1590, 1640)
    assert "A11954" not in full and "B00001" not in full


def test_lm_corpus_excludes_target_and_control_volumes(tmp_path):
    import numpy as np

    from cipher_test.coherence.train_lm import tcp_lm_corpus

    d = tmp_path / "tcp"
    d.mkdir()
    ids = [f"A{i:05d}" for i in range(20)]
    for i in ids:
        (d / f"{i}.xml").write_text(TEI, encoding="utf-8")
    meta = _meta(tmp_path / "TCP.csv", [{"TCP": i, "Status": "Free", "Author": "", "Date": "1600", "Title": ""} for i in ids])
    excluded = {"A00003", "A00007"}  # e.g. volumes that supply a control paratext
    sents, used, hold, hold_vols = tcp_lm_corpus(d, meta, (1580, 1660), excluded, 0.1, 10**9, np.random.default_rng(0))
    assert excluded.isdisjoint(used) and excluded.isdisjoint(hold_vols)
    assert set(used).isdisjoint(hold_vols)
    assert len(used) + len(hold_vols) == 18 and len(hold_vols) == 2
    assert sents and all(" " not in t for s in sents for t in s)


def test_ambiguous_div_types_count_only_in_front_matter(tmp_path):
    tei = """<TEI xmlns="http://www.tei-c.org/ns/1.0"><text>
    <front><div type="verse"><head>To the Reader</head><lg><l>Front matter verse,</l><l>a real paratext.</l></lg></div></front>
    <body><div type="verse"><head>A Song</head><lg><l>Body poem,</l><l>not a paratext.</l></lg></div></body>
    </text></TEI>"""
    d = tmp_path / "tcp"
    d.mkdir()
    (d / "A99998.xml").write_text(tei, encoding="utf-8")
    recs = ingest_tcp_dir(d, load_genre_map(), None)
    assert [r.body_text() for r in recs] == ["Front matter verse,\na real paratext."]


def test_english_filter_and_gap_placeholders():
    from cipher_test.corpus.select import english_ratio

    assert english_ratio("To the reader, and to all that loue the Muses of this land") > 0.2
    assert english_ratio("Si quid mea carmina possunt, nulla dies vnquam memori") < 0.1


VERSE_TEI = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><front>
<div type="encomium"><head>To the Author.</head>
<l>One line of a poem here,</l>
<l rend="indent">a second line of it,</l>
<l>a third that ends the first.</l>
<lg><l>Then a stanza starts,</l><l>and closes here.</l></lg>
<closer><signed>R. B.</signed></closer></div>
<div type="encomium"><head>In praise of the Booke.</head>
<p>Kind reader, read these lines a friend set down:</p>
<lg><l>A short verse motto,</l><l>two lines long.</l></lg>
<p>And so <lb/>farewell.</p></div>
<div type="encomium"><head>Verse in a quotation.</head>
<q><lg><l>Quoted line one,</l><l>quoted line two.</l></lg></q></div>
<div type="dedication"><head>To my Lord.</head><p>Plain prose, no verse at all.</p></div>
</front></text></TEI>"""


def _verse_recs(tmp_path):
    d = tmp_path / "tcp"
    d.mkdir()
    (d / "A99998.xml").write_text(VERSE_TEI, encoding="utf-8")
    return ingest_tcp_dir(d, load_genre_map(), None)


def test_bare_verse_lines_keep_their_breaks_and_groups(tmp_path):
    # Bare <l> directly in the div used to be flattened into one line (2026-12-18 fix)
    rec = _verse_recs(tmp_path)[0]
    assert rec.title_as_printed == "To the Author." and rec.signature_as_printed == "R. B."
    assert rec.layout_fidelity == "verse_lines"
    assert [len(g.lines) for g in rec.groups] == [3, 2]  # loose run, then the stanza
    assert rec.all_lines()[0].text == "One line of a poem here,"
    assert [ln.indent for ln in rec.all_lines()] == [0, 1, 0, 0, 0]
    assert "R. B." not in rec.body_text()


def test_prose_beside_verse_is_kept_and_line_features_are_withheld(tmp_path):
    # Prose next to an <lg> used to be dropped, leaving only the verse (2026-12-18 fix)
    from cipher_test.feet import line_syllables, record_feet

    rec = _verse_recs(tmp_path)[1]
    texts = [ln.text for ln in rec.all_lines()]
    assert texts == ["Kind reader, read these lines a friend set down:", "A short verse motto,",
                     "two lines long.", "And so", "farewell."]
    assert [len(g.lines) for g in rec.groups] == [1, 2, 2]
    assert rec.layout_fidelity == "none" and not rec.indent_known()  # no F1/F6/F7 on mixed texts
    # feet restart at every line: an odd line ends in a one-syllable foot
    assert len(record_feet(rec)) == sum((len(line_syllables(t)) + 1) // 2 for t in texts)


def test_verse_nested_in_a_quotation_and_prose_only_divs(tmp_path):
    recs = _verse_recs(tmp_path)
    quoted, prose = recs[2], recs[3]
    assert quoted.layout_fidelity == "verse_lines" and [ln.text for ln in quoted.all_lines()] == [
        "Quoted line one,", "quoted line two."]
    assert prose.layout_fidelity == "none" and [ln.text for ln in prose.all_lines()] == ["Plain prose, no verse at all."]
