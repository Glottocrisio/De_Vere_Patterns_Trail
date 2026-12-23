from cipher_test.ingest.targets import t2_record
from cipher_test.keys.gematria import gematria, letter_count


def test_t2_title_name_and_gematria():
    rec = t2_record()
    assert letter_count(rec.title_as_printed) == 11
    assert letter_count("TOTHEREADER") == 11
    assert letter_count("BenJonson") == 9
    assert letter_count(rec.author_attributed) == 9
    for alph in (24, 26):
        assert gematria("B", alph) == 2
        assert gematria("I", alph) == 9
        assert gematria("BI", alph) == 11
        assert gematria(rec.signature_as_printed, alph) == 11


# --- Claimed key 11-9-2 (config claimed.T2; proponent's Supplementary Material B) ---

import pytest

from cipher_test.cipher import extract
from cipher_test.config import load_config
from cipher_test.feet import record_feet


def _t2_claim() -> dict:
    return load_config()["claimed"]["T2"]


def test_t2_key_numbers_and_multiplier_arithmetic():
    c = _t2_claim()
    assert c["key_numbers"] == [11, 9, 2]
    assert c["key"] == [11, 9]  # skip cycle; 2 is a multiplier, not a skip step
    assert sum(c["key"]) * c["multiplier"] == c["claimed_n_units"] == 40


def test_t2_claimed_positions_on_40_units():
    """Positions only (no coherence score): on N = 40 units, 11-9 exhausts and closes."""
    c = _t2_claim()
    ext = extract([f"f{i}" for i in range(1, 41)], tuple(c["key"]), start=0)
    assert ext.positions == c["claimed_positions"] == [11, 20, 31, 40]
    assert ext.exhaustion is True
    assert ext.closure is True


def test_t2_lines_are_tetrameter_by_layout():
    rec = t2_record()
    assert len(rec.all_lines()) == 10  # 10 lines x 4 iambic feet = 40 claimed feet


def test_t2_feet_count_is_40():
    """Fixed by the general syllable rules in feet.py (PROTOCOL O6), not by a T2 special case."""
    feet = record_feet(t2_record())
    assert len(feet) == 40


def test_t2_claimed_feet_read_with_general_rules():
    """Positions only: the tokens at the claimed positions, as produced by the general rules.

    This checks tokenization, not coherence. It must hold for the claimed reading to be
    reproducible at all.
    """
    feet = record_feet(t2_record())
    picked = [feet[p - 1] for p in _t2_claim()["claimed_positions"]]
    # "uer" is the end of "Grauer" and of "euer": two of the four feet hold a word piece
    assert picked == ["·uer had", "his wit", "·uer writ", "his Booke"]
