"""Canonical target records from the spec's reference transcriptions."""

from __future__ import annotations

from cipher_test.schema import Group, Line, TextRecord

T1_GROUPS = [
    Group(
        group_id=1,
        lines=[
            Line(1, "TO.THE.ONLIE.BEGETTER.OF."),
            Line(2, "THESE.INSVING.SONNETS."),
            Line(3, "Mr.W.H. ALL.HAPPINESSE."),
            Line(4, "AND.THAT.ETERNITIE."),
            Line(5, "PROMISED."),
            Line(6, "BY."),
        ],
    ),
    Group(
        group_id=2,
        lines=[
            Line(7, "OVR.EVER-LIVING.POET."),
            Line(8, "WISHETH."),
        ],
    ),
    Group(
        group_id=3,
        lines=[
            Line(9, "THE.WELL-WISHING."),
            Line(10, "ADVENTVRER.IN."),
            Line(11, "SETTING."),
            Line(12, "FORTH."),
        ],
    ),
]

T2_LINES = [
    "This Figure, that thou here seest put,",
    "It was for gentle Shakespeare cut;",
    "Wherein the Grauer had a strife",
    "With Nature, to out-doo the life:",
    "O, could he but haue drawne his wit",
    "As well in brasse, as he hath hit",
    "His face; the Print would then surpasse",
    "All, that was euer writ in brasse.",
    "But, since he cannot, Reader, looke",
    "Not on his Picture, but his Booke.",
]


def t1_record() -> TextRecord:
    return TextRecord(
        id="T1_sonnets_dedication",
        source="SHAKE-SPEARES SONNETS, 1609 quarto, dedication (reference transcription)",
        date=1609,
        genre="dedication",
        genre_evidence="manual",
        title_as_printed="",
        signature_as_printed="T.T.",
        author_attributed="",
        is_target=True,
        layout_fidelity="typographic_lines",
        groups=T1_GROUPS,
    )


# Printed indentation of T2 in the 1623 Folio: lines 2, 4, 6, 8, 10 are indented. It is
# recorded the same way as for controls: the Berger & Massai transcription (Dataset 8.2.1) marks
# exactly these lines with a bare "[i]", and the facsimile in the proponent's Figure 3 agrees.
# T1 is a centred inscription layout, so its indentation is left unrecorded (None).
T2_INDENT = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1]


def t2_record() -> TextRecord:
    lines = [Line(n=i + 1, text=t, indent=T2_INDENT[i]) for i, t in enumerate(T2_LINES)]
    return TextRecord(
        id="T2_to_the_reader",
        source="Mr. William Shakespeares Comedies, Histories, & Tragedies, 1623 (reference transcription)",
        date=1623,
        genre="to_the_reader",
        genre_evidence="manual",
        title_as_printed="To the Reader.",
        signature_as_printed="B.I.",
        author_attributed="Ben Jonson",
        is_target=True,
        layout_fidelity="verse_lines",
        groups=[Group(group_id=1, lines=lines)],
    )


def target_records() -> list[TextRecord]:
    return [t1_record(), t2_record()]
