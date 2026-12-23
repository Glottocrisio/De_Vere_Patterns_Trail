"""PROTOCOL O8: printed indentation is recorded and F7 (acrostic of flush / indented
lines) is offered to every text by the same code."""

from cipher_test.config import load_lexicon
from cipher_test.ingest.clean import INDENT_MARK, strip_greg_markup
from cipher_test.ingest.plaintext import parse_plaintext_body
from cipher_test.ingest.targets import t1_record, t2_record
from cipher_test.keys.acrostic import indent_subset_acrostic
from cipher_test.keys.features import MIRROR_FEATURE_IDS, feature_values
from cipher_test.keys.templates import attested_values, kt2_keys
from cipher_test.schema import Group, Line, TextRecord

# Dataset 8.2.1's own transcription of T2 (Berger & Massai), with its "[i]" indent marks.
GREG_T2 = (
    "This Figure, that thou here seest put, | [i] It was for gentle Shakespeare cut; | "
    "Wherein the Grauer had a strife | [i] with Nature, to out-doo the life: | O, could he but haue "
    "drawne his wit | [i] As well in brasse, as he hath hit | His face; the Print would then surpasse "
    "| [i] All, that vvas euer vvrit in brasse. | But, since he cannot, Reader, looke | [i] Not on "
    "his Picture, but his Booke."
)


def _greg_lines(raw: str) -> list[Line]:
    groups = parse_plaintext_body(strip_greg_markup(raw, keep_indent=True), indent_marked=True)
    return [ln for g in groups for ln in g.lines]


def test_greg_bare_i_marks_indent_and_matches_reference_t2():
    lines = _greg_lines(GREG_T2)
    assert [ln.indent for ln in lines] == [ln.indent for ln in t2_record().all_lines()]
    assert all(INDENT_MARK not in ln.text for ln in lines)


def test_greg_italic_span_is_not_indent():
    lines = _greg_lines("A plain line | [i Written in French i] | [i] An indented line")
    assert [(ln.indent, ln.text) for ln in lines][-1] == (1, "An indented line")
    assert all(ln.indent == 0 for ln in lines[:-1])


def test_plain_text_leaves_indent_unknown():
    groups = parse_plaintext_body("one line\nanother line")
    assert all(ln.indent is None for g in groups for ln in g.lines)


def test_schema_round_trips_indent():
    rec = t2_record()
    again = TextRecord.from_dict(rec.to_dict())
    assert [ln.indent for ln in again.all_lines()] == [ln.indent for ln in rec.all_lines()]
    assert again.indent_known()


def test_t2_flush_lines_spell_two():
    rec = t2_record()
    assert indent_subset_acrostic(rec, 3, indented=False) == "two"
    feats = feature_values(rec, load_lexicon())
    assert 2 in feats["F7"]
    assert "F7" in MIRROR_FEATURE_IDS
    assert attested_values(rec, load_lexicon()) == {2, 9, 11}


def test_t1_has_no_f7_without_recorded_indentation():
    assert not t1_record().indent_known()
    assert "F7" not in feature_values(t1_record(), load_lexicon())


def test_f7_applies_to_any_text_by_the_same_code():
    """A control whose flush lines spell THREE gets 3 from F7 exactly as T2 gets 2."""
    texts = ["Thus I begin", "and so on", "Hereafter come", "and more", "Rest here", "the end", "Even so"]
    lines = [Line(n=i + 1, text=t, indent=i % 2) for i, t in enumerate(texts)]
    rec = TextRecord(
        id="ctrl", source="test", date=1600, genre="to_the_reader", genre_evidence="manual",
        title_as_printed="", signature_as_printed="", author_attributed="",
        layout_fidelity="verse_lines", groups=[Group(group_id=1, lines=lines)],
    )
    assert indent_subset_acrostic(rec, 4, indented=False) == "thre"
    assert 3 in feature_values(rec, load_lexicon()).get("F7", [])


def test_t2_kt2_space_now_includes_three_number_keys_with_2():
    feats = feature_values(t2_record(), load_lexicon())
    keys = kt2_keys(feats, lengths=[2, 3], allow_singly_attested=False, allow_repeats=False, lo=1, hi=30)
    assert (11, 9) in keys and (11, 9, 2) in keys
