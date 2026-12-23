"""Changes after the review of 2026-12-16 (PROTOCOL): published splittings, matched feet null,
clustered p, full-claim rule, decisions log. Synthetic data, except the
target fixtures, which rebuild the published strings without scoring them."""

import hashlib
import json
import re
import shutil

import numpy as np
import pytest

from cipher_test import cli
from cipher_test.cipher import extract
from cipher_test.coherence.null import matched_subsequences, null_distribution
from cipher_test.config import ROOT, load_config
from cipher_test.engine import null_classes, null_counts, score_search_space, unit_tokens
from cipher_test.freeze import freeze_run
from cipher_test.ingest.targets import t1_record, t2_record
from cipher_test.keys.menus import SearchItem
from cipher_test.stats.negative import other_keys_summary
from cipher_test.stats.primary import one_per_cluster_p
from cipher_test.stats.structural import rate_with_cluster_ci
from cipher_test.tokenize import C_A, mirror_conventions, unique_conventions_for


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^A-Za-z\- ]", " ", s).upper().split())


# --- point 2: the fixed arm reads the published splittings ---------------------------------

def test_t1_published_splittings_give_exactly_the_published_readings():
    cfg = load_config()
    rec = t1_record()
    pub = cli._published_conventions(cfg, "T1")
    assert len(pub) == 4
    claimed = {_norm(m) for m in cfg["claimed"]["T1"]["messages_claimed"]}
    got = {_norm(" ".join(extract(unit_tokens(rec, c, "words"), (6, 2, 4)).message)) for c in pub}
    assert got == claimed  # both readings, and nothing else
    # the other 12 splittings never give a published reading
    others = [c for c in mirror_conventions() if c not in pub]
    assert all(_norm(" ".join(extract(unit_tokens(rec, c, "words"), (6, 2, 4)).message)) not in claimed
               for c in others)


def test_t2_published_splitting_counts_the_40_feet():
    cfg = load_config()
    (conv,) = cli._published_conventions(cfg, "T2")
    assert conv == C_A
    ext = extract(unit_tokens(t2_record(), conv, "metrical_feet"), (11, 9))
    assert ext.N == 40 and ext.positions == [11, 20, 31, 40]


def test_fixed_conventions_put_published_first_so_dedup_keeps_their_names():
    cfg = load_config()
    every = cli._fixed_conventions(cfg, "T1", every=True)
    assert len(every) == 16 and every[:4] == cli._published_conventions(cfg, "T1")
    # T1 has no title: include/exclude give the same tokens, and the kept one is published
    kept = {c.name for c in unique_conventions_for(t1_record(), every)}
    assert cli._published_names(cfg, "T1") & kept
    assert len(kept) == 8


# --- point 4: matched null for feet -------------------------------------------------------

def test_matched_draws_keep_the_class_mix_and_order():
    classes = np.array([0, 1, 0, 2, 1, 0, 0, 2, 1, 0])
    draws = matched_subsequences(classes, {0: 2, 1: 1, 2: 1}, 200, np.random.default_rng(0))
    assert draws.shape == (200, 4)
    for d in draws:
        assert list(d) == sorted(d) and len(set(d)) == 4
        assert sorted(classes[d].tolist()) == [0, 0, 1, 2]
    # not enough tokens of a class: no draws
    assert matched_subsequences(classes, {2: 3}, 5, np.random.default_rng(0)).shape == (0, 3)


class RecordingLM:
    def __init__(self):
        self.seen = []

    def mean_log10p(self, tokens, bos=True, eos=False):
        self.seen.append(list(tokens))
        return -float(len(tokens))


def test_null_distribution_scores_matched_draws_as_chunks():
    tokens = ["his wit", "·uer had", "lo·uing", "the man", "·ing the", "and so"]
    classes = null_classes(tokens, "metrical_feet", "matched")
    assert classes.tolist() == [0, 1, 2, 0, 1, 0]
    counts = null_counts(["·uer had", "his wit"], "metrical_feet", "matched")
    assert counts == {1: 1, 0: 1}
    lm = RecordingLM()
    null_distribution(tokens, 2, lm, np.random.default_rng(0), R=50, flatten=True, classes=classes, counts=counts)
    piece = {"uer", "had", "ing", "the"}  # chunks of the class-1 feet
    for seq in lm.seen:
        assert "·" not in " ".join(seq) and len(seq) == 4
        assert sum(t in piece for t in seq[:2] + seq[2:]) >= 2  # one class-1 foot in every draw
        assert "lo" not in seq  # the class-2 foot is never drawn
    assert null_classes(tokens, "words", "matched") is None
    assert null_counts(tokens, "metrical_feet", "plain") is None
    with pytest.raises(ValueError):
        null_classes(tokens, "metrical_feet", "other")


def test_score_search_space_keys_the_null_by_the_message_mix():
    rec = t2_record()
    item = SearchItem(key=(11, 9), convention=C_A, start=0, direction="forward", source="claimed")
    for feet_null, mix in (("matched", ((0, 2), (1, 2))), ("plain", ())):
        cache = {}
        score_search_space(rec, [item], RecordingLM(), np.random.default_rng(0), min_len=4, null_draws=20,
                           bos=True, eos=False, counting_unit="metrical_feet", cache=cache, feet_null=feet_null)
        assert [k[-1] for k in cache] == [mix]


# --- point 5: clustered controls ----------------------------------------------------------

def test_one_per_cluster_p_and_cluster_interval():
    null = {"a": 1.0, "b": 5.0, "c": 2.0, "d": 0.5}
    r = one_per_cluster_p(3.0, null, {"a": "V", "b": "V"}, draws=400, rng=np.random.default_rng(0))
    # clusters V{a, b}, c, d: p = 2/4 when b is picked, 1/4 when a is
    assert r["n_clusters"] == 3 and r["min_p"] == 0.25
    assert r["lo"] == 0.25 and r["hi"] == 0.5
    ci = rate_with_cluster_ci({"a": True, "b": True, "c": False}, {"a": "V", "b": "V"}, B=300,
                              rng=np.random.default_rng(0))
    assert ci["rate"] == pytest.approx(2 / 3) and ci["clusters"] == 2
    assert ci["ci95"][0] == 0.0 and ci["ci95"][1] == 1.0  # two clusters, all or nothing


# --- point 1: full-claim rule -------------------------------------------------------------

def test_other_keys_rank_p():
    per_key = {(6, 2, 4): {"z": 2.0}, (4, 2, 6): {"z": 3.0}, (1, 1, 1): {"z": 1.0}, (5, 5, 2): {"z": 2.5}}
    assert other_keys_summary(per_key, (6, 2, 4))["all"]["rank_p"] == pytest.approx(3 / 4)


@pytest.mark.parametrize("holm_p, rank_p, verdict", [
    (0.2, 0.01, "H1 is not significant"),
    (0.01, None, "the full claim is undetermined"),
    (0.01, 0.01, "this test supports the full claim"),
    (0.01, 0.3, "Only the narrow claim for T1 is supported"),
])
def test_full_claim_rule(holm_p, rank_p, verdict):
    cfg = load_config()
    pn = {} if rank_p is None else {"other_keys": {"T1_sonnets_dedication": {"all": {"rank_p": rank_p, "n": 100}}}}
    txt = cli._full_claim_text(cfg, {"H1": "fixed", "H2": "derived"}, [holm_p, 1.0], pn)
    assert verdict in txt
    assert "derived arm" in cli._full_claim_text(cfg, {"H1": "derived", "H2": "derived"}, [holm_p, 1.0], pn)


def test_full_claim_rule_covers_h2_in_the_fixed_arm():
    cfg = load_config()
    pn = {"other_keys": {"T2_to_the_reader": {"all": {"rank_p": 0.02, "n": 900}}}}
    txt = cli._full_claim_text(cfg, {"H1": "fixed", "H2": "fixed"}, [0.5, 0.01], pn)
    assert "H1 is not significant" in txt
    assert "the key 11-9, counted in metrical feet" in txt and "(1–30; 900 in all)" in txt
    assert "this test supports the full claim for T2" in txt
    assert cli._target_L(cfg, "T2") == 4 and cli._target_L(cfg, "T1") == 7


def test_full_claim_rule_covers_both_in_the_key_orders_arm():
    cfg = load_config()
    pn = {"other_keys": {"T1_sonnets_dedication": {"all": {"rank_p": 0.2, "n": 2360}},
                         "T2_to_the_reader": {"all": {"rank_p": 0.02, "n": 190}}}}
    txt = cli._full_claim_text(cfg, cli._primary_arms(cfg), [0.01, 0.02], pn)
    assert "derived arm" not in txt
    assert "the 6 orders of 6, 2, 4, counted in words, give T1 a higher best z" in txt
    assert "the 12 orders of 2, 9, 11, counted in metrical feet, give T2" in txt
    assert "that give a string of at least 4 words on T1" in txt and "ties count against 6-2-4" in txt
    assert "Only the narrow claim for T1 is supported" in txt
    assert "this test supports the full claim for T2" in txt


def test_key_orders_are_every_order_and_include_the_claimed_key():
    cfg = load_config()
    t1, t2 = cli._key_orders(cfg, "T1"), cli._key_orders(cfg, "T2")
    assert len(t1) == 6 and (6, 2, 4) in t1 and (4, 6, 2) in t1
    assert len(t2) == 12 and (11, 9) in t2 and (2, 9, 11) in t2 and all(len(k) in (2, 3) for k in t2)
    with pytest.raises(ValueError, match="claimed key"):
        cli._key_orders(dict(cfg, key_orders={"T1": {"numbers": [1, 2, 3], "lengths": [3]}}), "T1")


def test_full_claim_rule_reads_older_other_keys_files():
    cfg = load_config()
    pn = {"other_keys": {"T1_sonnets_dedication": {"all": {"n": 100, "keys_at_or_above_claimed": 0}}}}
    txt = cli._full_claim_text(cfg, {"H1": "fixed", "H2": "derived"}, [0.01, 1.0], pn)
    assert "0.0100" in txt and "this test supports the full claim" in txt


# --- point 6: decisions log in the freeze -------------------------------------------------

def test_freeze_pins_the_language_models_and_leaves_out_local_paths(tmp_path):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    lm = tmp_path / "runs" / "_lm"
    lm.mkdir(parents=True)
    (lm / "kn_5gram.npz").write_bytes(b"five")
    (lm / "holdout.jsonl").write_bytes(b"held out")
    cfg = dict(load_config(), _root=str(tmp_path))
    run = freeze_run(cfg, "t")
    text = (run / "bundle.json").read_text(encoding="utf-8")
    bundle = json.loads(text)
    assert bundle["file_sha256"]["runs/_lm/kn_5gram.npz"] == hashlib.sha256(b"five").hexdigest()
    assert bundle["file_sha256"]["runs/_lm/holdout.jsonl"] == hashlib.sha256(b"held out").hexdigest()
    plan = (run / "analysis_plan.md").read_text(encoding="utf-8")
    # a model that is not there is named, not skipped
    assert "runs/_lm/kn_3gram.npz" in bundle["files_missing"]
    assert "- `runs/_lm/kn_3gram.npz`: **not found when the plan was frozen**" in plan
    # no folder path of this computer in the files meant for publication
    assert not [k for k in bundle["config"] if k.startswith("_")]
    for local in (str(tmp_path), str(ROOT), json.dumps(str(tmp_path))[1:-1], json.dumps(str(ROOT))[1:-1]):
        assert local not in text and local not in plan
    # the hash can be recomputed from the published bundle.json
    digest = hashlib.sha256(json.dumps(bundle, sort_keys=True).encode("utf-8")).hexdigest()
    assert (run / "FROZEN").read_text(encoding="utf-8") == digest and digest in plan


def test_freeze_hashes_and_copies_the_decisions_log(tmp_path):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    cfg = dict(load_config(), _root=str(tmp_path))
    run = freeze_run(cfg, "t")
    bundle = json.loads((run / "bundle.json").read_text(encoding="utf-8"))
    assert "decisions_log.md" in bundle["file_sha256"]
    assert "Earlier looks at the targets" in bundle["decisions_log"]
    plan = (run / "analysis_plan.md").read_text(encoding="utf-8")
    assert "## Decisions made after seeing data, and earlier looks at the targets" in plan
    assert "20261018T140000Z" in plan
    assert "Full-claim rule" in plan and "Narrower than the claim" in plan
