"""PROTOCOL O7: counting units are applied symmetrically to targets and controls."""

import numpy as np

from cipher_test.cli import _attested, _score_records, _units_for
from cipher_test.config import load_config, load_lexicon, load_menu
from cipher_test.engine import (
    attested_multiplier,
    extract_item,
    lm_tokens,
    score_search_space,
    unit_tokens,
)
from cipher_test.feet import record_feet
from cipher_test.ingest.targets import t2_record
from cipher_test.keys.menus import SearchItem, key_search_space
from cipher_test.tokenize import C_A, Convention


class RecordingLM:
    """Stand-in LM: records every token sequence it is asked to score."""

    def __init__(self) -> None:
        self.seen: list[list[str]] = []

    def mean_log10p(self, tokens, bos=True, eos=False):
        self.seen.append(list(tokens))
        return -float(len(tokens))


def test_s2_is_tested_in_feet_and_scored_in_words_for_sensitivity_only():
    from cipher_test.cli import _scored_units

    cfg = load_config()
    assert _units_for(cfg, "S2") == ["metrical_feet"]  # decided 2026-12-18: the claim is in feet
    assert _scored_units(cfg, "S2") == ["metrical_feet", "words"]
    assert _units_for(cfg, "S1") == ["words"] == _scored_units(cfg, "S1")


def test_unit_tokens_feet_honour_title_switch():
    rec = t2_record()
    with_title = Convention(hyphen="split", initials="split", title="include", signature="exclude")
    base = unit_tokens(rec, C_A, "metrical_feet")
    assert base == record_feet(rec)
    assert len(unit_tokens(rec, with_title, "metrical_feet")) > len(base)


def test_lm_scores_feet_as_syllable_chunks_in_message_and_null():
    rec = t2_record()
    lm = RecordingLM()
    item = SearchItem(key=(11, 9), convention=C_A, start=0, direction="forward", source="claimed")
    rows = score_search_space(
        rec, [item], lm, np.random.default_rng(0),
        min_len=4, null_draws=20, bos=True, eos=False, counting_unit="metrical_feet",
    )
    assert rows[0].unit == "metrical_feet"
    assert rows[0].message == "·uer had his wit ·uer writ his Booke"
    # every scored sequence (message and null draws) is split into chunks, never "a b" tokens
    assert lm.seen and all(" " not in tok for seq in lm.seen for tok in seq)
    assert lm.seen[0] == ["uer", "had", "his", "wit", "uer", "writ", "his", "booke"]


def test_lm_tokens_words_unchanged():
    assert lm_tokens(["a", "b"], "words") == ["a", "b"]
    assert lm_tokens(["uer had", "his wit"], "metrical_feet") == ["uer", "had", "his", "wit"]
    assert lm_tokens(["·uer had", "lo·uing"], "metrical_feet") == ["uer", "had", "lo", "uing"]


def test_attested_multiplier():
    assert attested_multiplier(40, 20, {2, 9, 11}) == 2
    assert attested_multiplier(40, 20, {9, 11}) is None
    assert attested_multiplier(41, 20, {2}) is None


def test_t2_claimed_rule_flags_multiplier_under_liberal_setting():
    cfg = load_config()
    rec = t2_record()
    attested = _attested(rec, load_lexicon(cfg), cfg)
    assert 2 in attested  # B gematria; TWO acrostic needs indentation (PROTOCOL O8)
    item = SearchItem(key=(11, 9), convention=C_A, start=0, direction="forward", source="claimed")
    ext = extract_item(rec, item, counting_unit="metrical_feet")
    assert ext.exhaustion and attested_multiplier(ext.N, ext.key_sum, attested) == 2


def test_score_records_runs_every_unit_and_counts_multiplicity():
    cfg = load_config()
    lexicon = load_lexicon(cfg)
    menu = load_menu("mirror", cfg)
    rec = t2_record()
    n_items = len(key_search_space(rec, menu, lexicon))
    rows, k_tried = _score_records(
        [rec], menu, lexicon, None, np.random.default_rng(0), cfg,
        units=["words", "metrical_feet"], score=False,
    )
    assert {r.unit for r in rows} == {"words", "metrical_feet"}
    assert k_tried[rec.id] == 2 * n_items
    # the derived feet search space contains the claimed reading
    assert any(r.unit == "metrical_feet" and r.key == (11, 9) and r.message.startswith("·uer had") for r in rows)


def test_key_orders_arm_gives_the_target_every_order_in_every_unit():
    """Key-orders arm: the 12 orders of 2, 9, 11 under the published splitting only, tested in feet
    (words scored too, for the sensitivity rows, but not counted in K_tried)."""
    from cipher_test.cli import _score_orders
    from cipher_test.ingest.targets import t1_record

    cfg = load_config()
    lexicon = load_lexicon(cfg)
    lm = RecordingLM()
    rows, k = _score_orders(t2_record(), "T2", "S2", lexicon, lm, np.random.default_rng(0),
                              dict(cfg, null_draws=5))
    assert k == 12 * 1 * 1  # 12 keys x the one published splitting x 1 test unit (feet)
    assert {r.unit for r in rows} == {"words", "metrical_feet"} and {r.source for r in rows} == {"orders"}
    assert len({r.key for r in rows}) == 12 and {r.convention for r in rows} == {"hy-split_in-split_ti-exclude_si-exclude"}
    assert any(r.unit == "metrical_feet" and r.key == (11, 9) and r.message.startswith("·uer had") for r in rows)
    # T1: the 6 orders of 6, 2, 4 in words; hyphens split or joined (T1 has no title) -> 12 tries
    rows1, k1 = _score_orders(t1_record(), "T1", "S1", lexicon, RecordingLM(), np.random.default_rng(0),
                                dict(cfg, null_draws=5))
    assert k1 == 6 * 2 * 1 and {r.unit for r in rows1} == {"words"} and len({r.key for r in rows1}) == 6


def test_power_and_shuffle_statistic_uses_feet_only_and_control_rows_drop_words():
    """The statistic recomputed for power and shuffles, and the control rows it is ranked
    against, use the test units only: no word strings for the poem group (2026-12-18)."""
    import pandas as pd

    from cipher_test.cli import _arm_control_rows, _score_orders

    cfg = load_config()
    rows, k = _score_orders(t2_record(), "T2", "S2", load_lexicon(cfg), RecordingLM(), np.random.default_rng(0),
                            dict(cfg, null_draws=5), units=_units_for(cfg, "S2"))
    assert {r.unit for r in rows} == {"metrical_feet"} and k == 12
    pub = "hy-split_in-split_ti-exclude_si-exclude"
    df = pd.DataFrame([{"text_id": "d0", "source": "orders", "unit": u, "convention": pub, "z": 1.0}
                       for u in ("words", "metrical_feet")])
    assert list(_arm_control_rows(cfg, df, "orders", "T2")["unit"]) == ["metrical_feet"]
