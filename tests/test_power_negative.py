"""Power (planted messages) and negative controls (shuffled targets, other keys). Synthetic texts only."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from cipher_test import cli
from cipher_test.engine import PLANT_KEY, body_span, extract_item, unit_tokens
from cipher_test.keys.gematria import gematria, letter_count
from cipher_test.keys.menus import SearchItem
from cipher_test.schema import Group, Line, TextRecord
from cipher_test.stats.negative import (
    keys_of_form,
    other_keys_summary,
    permuted_record,
    score_keys,
)
from cipher_test.stats.power import host_items, natural_phrase, plant, power_at_length
from cipher_test.tokenize import C_A, Convention

WITH_TITLE = Convention(hyphen="split", initials="split", title="include", signature="include")


class LengthLM:
    """Stand-in LM: longer tokens score higher, so a message of long words beats the null."""

    def mean_log10p(self, tokens, bos=True, eos=False):
        return float(np.mean([len(t) for t in tokens])) if tokens else float("nan")


def _rec(n_words=48, title="To the Reader", sig="N. N."):
    words = [f"w{i}" for i in range(n_words)]
    lines = [Line(n=i + 1, text=" ".join(words[j : j + 6])) for i, j in enumerate(range(0, n_words, 6))]
    return TextRecord("x", "test", 1600, "to_the_reader", "manual", title, sig, "", groups=[Group(1, lines)],
                      layout_fidelity="verse_lines")


def test_gematria_ignores_letters_outside_a_to_z():
    assert gematria("ΦB") == gematria("B") == 2
    assert letter_count("Cæsar") == 6 and gematria("É") == 5


def test_plant_writes_phrase_at_key_positions_in_every_convention():
    rec = _rec()
    item = SearchItem(key=(6, 2, 4), convention=C_A, start=0, direction="forward", source="fixed")
    L = extract_item(rec, item).L
    phrase = [f"PLANT{i}" for i in range(L)]
    planted = plant(rec, item, "words", phrase, tag="t")
    assert planted is not None and planted.id == "x#t" and PLANT_KEY not in rec.extra
    assert extract_item(planted, item).message == phrase
    # with the title included the same body words carry the plant, shifted by the title
    head, _ = body_span(rec, WITH_TITLE, "words")
    assert head == 3
    toks = unit_tokens(planted, WITH_TITLE, "words")
    assert [toks[head + p - 1] for p in extract_item(rec, item).positions] == phrase
    assert toks[:3] == ["To", "the", "Reader"] and toks[-2:] == ["N", "N"]
    # a phrase of the wrong length is refused
    assert plant(rec, item, "words", phrase[:-1], tag="t") is None


def test_plant_in_feet_and_host_items():
    rec = _rec()
    item = SearchItem(key=(11, 9), convention=C_A, start=0, direction="forward", source="fixed")
    L = extract_item(rec, item, counting_unit="metrical_feet").L
    assert host_items([item], rec, "metrical_feet", L) == [item]
    assert host_items([item], rec, "metrical_feet", L + 1) == []
    feet = [f"uer had{i}" for i in range(L)]
    planted = plant(rec, item, "metrical_feet", feet, tag="f")
    assert extract_item(planted, item, counting_unit="metrical_feet").message == feet
    assert unit_tokens(planted, C_A, "words") == unit_tokens(rec, C_A, "words")


def test_natural_phrase_words_and_feet():
    docs = [[f"word{i}" for i in range(60)], ["and", "the", "lord", "of", "all", "his", "house"] * 10]
    rng = np.random.default_rng(0)
    w = natural_phrase(docs, 7, "words", rng)
    assert len(w) == 7
    f = natural_phrase(docs, 5, "metrical_feet", rng)
    assert len(f) == 5 and all(len(x.split()) == 2 for x in f)


def test_power_at_length_detects_and_flags_unattainable():
    rec = _rec()
    item = SearchItem(key=(6, 2, 4), convention=C_A, start=0, direction="forward", source="fixed")
    L = extract_item(rec, item).L
    docs = [[f"word{i}" for i in range(80)]]
    hosts = {f"c{i}": (rec, [item]) for i in range(3)}
    reference = {f"c{i}": 0.0 for i in range(40)}
    row = power_at_length(hosts, reference, L, "words", 5, docs, lambda r: 9.0, alpha=0.05, seed=[1])
    assert row["tried"] == 5 and row["detected"] == 5 and row["rate"] == 1.0 and row["attainable"]
    assert all(t["phrase"].startswith("word") for t in row["trials"])
    miss = power_at_length(hosts, reference, L, "words", 5, docs, lambda r: -1.0, alpha=0.05, seed=[1])
    assert miss["rate"] == 0.0
    # four controls with a statistic: p can never fall below 1/4, so nothing is planted
    small = power_at_length(hosts, {f"c{i}": 0.0 for i in range(4)}, L, "words", 5, docs, lambda r: 9.0,
                            alpha=0.05, seed=[1])
    assert small["attainable"] is False and small["tried"] == 0 and small["rate"] == 0.0
    none = power_at_length(hosts, reference, L + 5, "words", 5, docs, lambda r: 9.0, alpha=0.05, seed=[1])
    # items that do not read L units are refused at planting, so nothing is tried
    assert none["hosts"] == 3 and none["tried"] == 0 and none["rate"] is None
    empty = power_at_length({"c0": (rec, [])}, reference, L, "words", 5, docs, lambda r: 9.0, alpha=0.05, seed=[1])
    assert empty["hosts"] == 0 and empty["rate"] is None


def test_permuted_record_keeps_layout_and_vocabulary():
    rec = _rec(n_words=40)
    perm = permuted_record(rec, np.random.default_rng(3), tag="p0")
    assert perm.id == "x#p0" and perm.title_as_printed == rec.title_as_printed
    assert perm.signature_as_printed == rec.signature_as_printed
    assert [len(ln.text.split()) for ln in perm.all_lines()] == [len(ln.text.split()) for ln in rec.all_lines()]
    assert sorted(perm.body_text().split()) == sorted(rec.body_text().split())
    assert perm.body_text() != rec.body_text()


def test_keys_of_form_and_other_keys_ranking():
    assert len(keys_of_form(3, 1, 30)) == 27000 and len(keys_of_form(2, 1, 30)) == 900
    per_key = {(6, 2, 4): {"z": 2.0}, (4, 2, 6): {"z": 3.0}, (1, 1, 1): {"z": 1.0}, (5, 5, 2): {"z": 2.5},
               (30, 30, 30): {"z": None}}
    s = other_keys_summary(per_key, (6, 2, 4))
    assert s["claimed_z"] == 2.0 and s["all"]["n"] == 4
    assert s["all"]["keys_at_or_above_claimed"] == 2
    assert s["same_sum"]["n"] == 3 and s["same_sum"]["keys_at_or_above_claimed"] == 2
    assert s["top"][0]["key"] == [4, 2, 6]


def test_score_keys_scores_every_key_once_per_convention():
    rec = _rec()
    keys = [(6, 2, 4), (1, 1, 1), (30, 30, 30)]
    out = score_keys(rec, keys, [C_A, WITH_TITLE], "words", LengthLM(), np.random.default_rng(0),
                     min_len=4, null_draws=30, bos=True, eos=False)
    assert set(out) == set(keys)
    assert out[(30, 30, 30)]["z"] is None  # too short to score
    assert out[(6, 2, 4)]["z"] is not None and out[(6, 2, 4)]["L"] >= 4


def test_negative_other_keys_needs_unblinding(tmp_path, monkeypatch):
    (tmp_path / "FROZEN").write_text("hash\n", encoding="utf-8")
    monkeypatch.setattr(cli, "_run_dir", lambda cfg, run_id: tmp_path)
    args = SimpleNamespace(config=None, run_id=None, arm="other-keys", permutations=None, null_draws=None)
    with pytest.raises(SystemExit, match="unblind"):
        cli.cmd_negative(args)


def test_report_text_marks_power_below_080_inconclusive():
    cfg = cli.load_config()
    pn = {
        "power": {
            "meta": {"alpha": 0.05, "n_plant": 40},
            "S1": {"n_controls": 114, "plant_unit": "words",
                   "derived": {"n_with_statistic": 4, "curve": {"7": {"hosts": 4, "tried": 0, "detected": 0,
                                                                     "rate": 0.0, "note": "p cannot fall"}}},
                   "fixed": {"n_with_statistic": 110, "curve": {"7": {"hosts": 30, "tried": 40, "detected": 20,
                                                                   "rate": 0.5, "rate_holm_first": 0.4}}},
                   # 90% detected at p <= 0.05 but only 70% at the Holm level p <= 0.025
                   "orders": {"n_with_statistic": 114, "curve": {"7": {"hosts": 40, "tried": 40, "detected": 36,
                                                                      "rate": 0.9, "rate_holm_first": 0.7}}}},
        },
        "negative_perm": {"T1_sonnets_dedication": {"n": 2, "mean": 1.5, "p95": 2.0, "zmax": [1.0, 2.0, None]}},
        "deviations": ["power: n_plant=5 (spec 40)"],
    }
    p = cli._power_text(cfg, pn)
    assert "7 (target)" in p and "n_plant=5" in p
    # H1's primary arm is every order of the key numbers: its power decides "inconclusive"; the other arms are supporting
    assert "**S1, key-orders arm, primary**" in p and "**S1, fixed arm, supporting**" in p
    assert "**S1, derived arm, supporting**" in p
    assert p.index("key-orders arm, primary") < p.index("fixed arm, supporting") < p.index("derived arm, supporting")
    # the rule reads detection at the Holm level (0.7), not at 0.05 (0.9)
    assert ("Power at T1's L = 7 is 0.700 at p <= 0.025 (< 0.80): a non-significant H1 result is "
            "**inconclusive**") in p
    assert "Supporting arm: power at T1's L = 7 is 0.400 at p <= 0.025." in p
    assert "| 7 (target) | 40 | 40 | 36 | 0.900 | 0.700 |  |" in p
    n = cli._negative_text(pn, {"T1_sonnets_dedication": 1.5})
    # 3 permutations, 2 with a key, one of them at or above the target's 1.5
    assert "| T1_sonnets_dedication | 3 | 2 | 1.500 | 2.000 | 1.500 | 0.500 |" in n
    assert "Other-keys control not stored" in n
    json.dumps(pn)


def test_primary_arms_from_config_and_validation():
    assert cli._primary_arms(cli.load_config()) == {"H1": "orders", "H2": "orders"}
    assert cli._primary_arms({}) == {"H1": "derived", "H2": "derived"}
    with pytest.raises(SystemExit):
        cli._primary_arms({"primary_arm": {"H1": "other"}})


PUB_T1 = "hy-split_in-split_ti-exclude_si-include"  # a splitting of T1's published readings
PUB_T2 = "hy-split_in-split_ti-exclude_si-exclude"  # T2's published reading


def test_report_tests_both_in_key_orders_arm_and_shows_other_arms_as_supporting(tmp_path, monkeypatch):
    import pandas as pd

    cfg = cli.load_config()
    cfg = dict(cfg, paths=dict(cfg["paths"], reports=str(tmp_path / "reports"), runs=str(tmp_path / "runs")))
    run = tmp_path / "runs" / "r1"
    run.mkdir(parents=True)
    (run / "FROZEN").write_text("hash\n", encoding="utf-8")
    (run / "bundle.json").write_text(json.dumps({"decisions_log": "- 2026-10-18: targets scored once."}),
                                     encoding="utf-8")

    def row(tid, source, z, unit="words", conv=None, key=(6, 2, 4)):
        conv = conv or (PUB_T2 if unit == "metrical_feet" else PUB_T1)
        return {"text_id": tid, "source": source, "z": z, "dropped_short": False, "key": list(key),
                "convention": conv, "L": 7, "unit": unit, "exhaustion": False, "closure": False,
                "multiplier": None, "message": "m"}

    other_split = "hy-join_in-join_ti-exclude_si-exclude"  # outside the published readings
    s1, s2 = [f"c{i}" for i in range(5)], [f"d{i}" for i in range(5)]
    # key-orders arm (primary for both): the same keys and splittings for every text
    ctrl = [row(c, "orders", z) for c, z in zip(s1, [0.5, 1.0, 1.5, 2.0, 4.0])]
    ctrl += [row("c0", "orders", 5.0, conv=other_split)]  # never part of the key-orders statistic
    # S2 is tested in feet only; words are scored for the sensitivity rows (d2's 2.6 is in words)
    ctrl += [row(d, "orders", z, "metrical_feet", key=(9, 2)) for d, z in zip(s2, [0.0, 0.5, 1.0, 1.5, 1.8])]
    ctrl += [row(d, "orders", z, conv=PUB_T2, key=(9, 2)) for d, z in zip(s2, [0.2, 0.3, 2.6, 0.1, 0.4])]
    # fixed arm (supporting)
    ctrl += [row(c, "fixed", z) for c, z in zip(s1, [0.5, 1.0, 1.5, 2.0, 2.5])]
    ctrl += [row("c0", "fixed", 5.0, conv=other_split)]  # used only in the "all 16" row
    ctrl += [row(d, "fixed", z, "metrical_feet") for d, z in zip(s2, [0.0, 0.1, 0.2, 0.3, 0.4])]
    # derived arm (supporting)
    ctrl += [row("c0", "KT1", 1.0), row("c1", "KT2", 3.0)]  # only 2 S1 controls have a derived key
    ctrl += [row(d, "KT2", z, "metrical_feet") for d, z in zip(s2, [0.0, 0.5, 1.0, 1.5, 2.5])]
    ctrl += [row("d0", "KT2", 9.0, conv=PUB_T2)]  # words: sensitivity only, never in the derived statistic
    pd.DataFrame(ctrl).to_parquet(run / "control_scores.parquet", index=False)
    pd.DataFrame([row("T1_sonnets_dedication", "KT1", 2.5), row("T2_to_the_reader", "KT2", 2.0, "metrical_feet")]).to_parquet(
        run / "target_derived.parquet", index=False)
    pd.DataFrame([row("T1_sonnets_dedication", "claimed", 3.0),
                  row("T2_to_the_reader", "claimed", 1.0, "metrical_feet")]).to_parquet(
        run / "target_claimed.parquet", index=False)
    pd.DataFrame([row("T1_sonnets_dedication", "orders", 3.0, key=(4, 6, 2)),
                  row("T2_to_the_reader", "orders", 2.0, "metrical_feet", key=(11, 9)),
                  row("T2_to_the_reader", "orders", 0.35, conv=PUB_T2, key=(9, 2))]).to_parquet(
        run / "target_orders.parquet", index=False)
    man = pd.DataFrame({"id": s1 + s2, "stratum": ["S1"] * 5 + ["S2"] * 5,
                        "layout_fidelity": ["verse_lines"] * 8 + ["none"] * 2, "genre_evidence": "title_regex",
                        "source": ["V1", "V1", "V2", "V3", "V4"] + [f"W{i}" for i in range(5)],
                        "author_attributed": ["A", "B", "A", None, ""] + [None] * 5})
    recs = {i: SimpleNamespace(author_attributed="") for i in s1 + s2}
    monkeypatch.setattr(cli, "_cfg", lambda args: cfg)
    monkeypatch.setattr(cli, "_run_dir", lambda c, r: run)
    monkeypatch.setattr(cli, "_load_manifest", lambda c: man)
    monkeypatch.setattr(cli, "_recs_by_id", lambda c: recs)
    cli.cmd_report(SimpleNamespace(config=None, run_id=None, no_pdf=True))
    md = (tmp_path / "reports" / "report.md").read_text(encoding="utf-8")
    # H1 primary: key-orders best z 3.0 against S1 [0.5, 1, 1.5, 2, 4] (c0's 5.0 is outside the published
    # splittings) -> p = 2/6
    assert "| H1 | T1 | every order of 6, 2, 4 (6 keys) | 3.000 | 5 | 0.3333 |" in md
    # H2 primary: key-orders best z 2.0 in feet against [0, 0.5, 1, 1.5, 1.8] in feet -> p = 1/6
    assert "| H2 | T2 | every order of 2, 9, 11 (12 keys) | 2.000 | 5 | 0.1667 |" in md
    # supporting arms: fixed key alone, and the derived search
    assert "| H1 | T1 | fixed key 6-2-4 | 3.000 | 5 | 0.1667 | 0.167 |" in md
    assert "| H1 | T1 | derived keys (Zmax) | 2.500 | 2 | 0.6667 | 0.333 |" in md
    assert "| H2 | T2 | fixed key 11-9 | 1.000 | 5 | 0.1667 | 0.167 |" in md
    assert "| H2 | T2 | derived keys (Zmax) | 2.000 | 5 | 0.3333 | 0.167 |" in md
    assert "H1: key-orders, H2: key-orders" in md and "| primary min_len=4 | 0.3333 | 0.1667 | 5 | 5 |" in md
    # poem sensitivity rows (H2 only): best of words and feet (d2's 2.6 in words beats 2.0) -> 2/6;
    # words alone, T2 0.35 against [0.2, 0.3, 2.6, 0.1, 0.4] -> 3/6; verse texts d0-d2 in feet -> 1/4
    assert "| poem in words and feet, best of both (S2/T2) | — | 0.3333 | — | 5 |" in md
    assert "| poem in words only (S2/T2) | — | 0.5000 | — | 5 |" in md
    assert "| poem group: verse texts only (S2) | — | 0.2500 | — | 3 |" in md
    # the claimed key alone, best of all 16 splittings: c0 now 5.0 -> p = 2/6 for H1; H2 1/6
    assert "| fixed key alone (supporting): best of all 16 splittings | 0.3333 | 0.1667 | 5 | 5 |" in md
    # where the statistic comes from: another order of 6, 2, 4 can give T1's best string
    assert f"T1's statistic comes from key 4-6-2 in words, splitting `{PUB_T1}`" in md
    assert f"T2's statistic comes from key 11-9 in metrical_feet, splitting `{PUB_T2}`" in md
    # one control per volume: c0 and c1 share V1 -> 4 clusters, only c4 at or above 3.0 -> p = 2/5
    assert "| H1 | volume | 5 | 4 | 0.4000 | 0.4000–0.4000 | 0.200 |" in md
    assert "picked at random 1000 times" in md
    # authors: c0 and c2 are both "A"; unattributed c3, c4 are their own -> 4 clusters
    assert "| H1 | author | 5 | 4 |" in md
    # no combined p; the full-claim rule covers both hypotheses; the history section is filled
    assert "Fisher" not in md and "combined p" in md
    assert "H1 is not significant: this test supports neither the narrow nor the full claim for T1." in md
    assert "H2 is not significant: this test supports neither the narrow nor the full claim for T2." in md
    assert "the 12 orders of 2, 9, 11, counted in metrical feet, give T2" in md
    assert "tested in the derived arm" not in md
    # highest-scoring controls come from the primary arm, one best string per text
    assert "| S1 | key-orders | 1 | c4 | 6-2-4 | words |" in md and "| S2 | key-orders | 1 | d4 | 9-2 |" in md
    assert "| id | K_tried (key orders) | K_tried (derived) |" in md
    assert "- 2026-10-18: targets scored once." in md
    assert "reader check" not in md.lower()  # dropped 2026-12-23
