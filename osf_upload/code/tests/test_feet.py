"""Syllabifier rules (feet.py) and their validation on verse of known meter (PROTOCOL O6)."""

import re
from pathlib import Path

import pytest

from cipher_test.config import ROOT
from cipher_test.feet import count_syllables, foot_chunks, foot_pieces, line_feet, line_syllables, syllabify


@pytest.mark.parametrize(
    "word, n",
    [
        # rule 2: u as v, v as u
        ("euer", 2), ("Grauer", 2), ("hauing", 2), ("heauenly", 3), ("selues", 1),
        ("Seruing", 2), ("vnder", 2), ("vp", 1), ("true", 1), ("louer", 2),
        # rule 3: silent final e and its exceptions
        ("pale", 1), ("waile", 1), ("gentle", 2), ("table", 2), ("agree", 2), ("thee", 1),
        # rule 4: -es
        ("streames", 1), ("thornes", 1), ("Roses", 2), ("places", 2), ("ages", 2),
        # rule 5: suffix boundary
        ("makelesse", 2), ("darkely", 2), ("louely", 2), ("featurelesse", 3),
        # rule 6: compound boundary (frozen lexicon)
        ("Shakespeare", 2), ("something", 2), ("therefore", 2),
        # rule 1: hyphens and apostrophes
        ("ore-snow'd", 2), ("out-doo", 2), ("confin'de", 2), ("distil'd", 2),
    ],
)
def test_rule_examples(word, n):
    assert count_syllables(word) == n, syllabify(word)


def test_chunks_match_count():
    for w in ["Grauer", "heauenly", "Shakespeare", "featurelesse", "ore-snow'd"]:
        assert len(syllabify(w)) == count_syllables(w)


def test_feet_cross_word_boundaries():
    # pieces of a longer word carry "·" on the side where the word goes on
    assert line_feet("Wherein the Grauer had a strife") == ["Whe·rein", "the Gra·", "·uer had", "a strife"]


def test_foot_chunks_and_pieces():
    feet = line_feet("the louing heauenly out-doo")
    assert feet == ["the lo·", "·uing hea·", "·uen·ly", "out doo"]
    assert [foot_pieces(f) for f in feet] == [1, 2, 2, 0]
    assert foot_chunks("·uing hea·") == ["uing", "hea"]
    assert foot_chunks("lo·uing") == ["lo", "uing"]
    # same syllables as before the marks
    assert [c for f in feet for c in foot_chunks(f)] == line_syllables("the louing heauenly out-doo")


SONNETS = ROOT / "side_analyses" / "data" / "raw" / "shakespeare_sonnets.txt"


@pytest.mark.skipif(not SONNETS.exists(), reason="validation text not present (data folders are git-ignored)")
def test_pentameter_accuracy_on_sonnets():
    """Frozen gate: >= 0.90 of 1609-quarto sonnet lines count as 10 or 11 syllables.

    Baseline before the O6 rules: 0.80 (odd sonnets) / 0.81 (even sonnets).
    """
    text = SONNETS.read_text(encoding="utf-8")
    lines: list[str] = []
    for rec in re.findall(r"^<<<WORK$(.*?)^WORK>>>$", text, re.M | re.S):
        head, body = rec.split("\n---\n", 1)
        if "spelling: original" in head and "kind: verse\n" in head + "\n":
            lines.extend(x for x in body.splitlines() if x.strip())
    assert len(lines) > 2000
    words = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
    ok = sum(sum(count_syllables(w) for w in words.findall(x)) in (10, 11) for x in lines)
    assert ok / len(lines) >= 0.90
