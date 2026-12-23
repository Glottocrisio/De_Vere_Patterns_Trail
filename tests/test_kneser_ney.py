"""Tests for the in-repo interpolated modified Kneser–Ney LM (coherence/kneser_ney.py)."""

import json

import pytest

from cipher_test.coherence.kneser_ney import BOS, UNK, KneserNeyLM

CORPUS = [
    "the cat sat on the mat".split(),
    "the dog sat on the log".split(),
    "a cat saw the dog".split(),
    "the dog saw a cat on the mat".split(),
    "san francisco is far".split(),
    "san francisco is near".split(),
    "i saw san francisco".split(),
    "my glasses are here".split(),
    "her glasses are there".split(),
    "dark glasses".split(),
]


def fitted(order: int) -> KneserNeyLM:
    lm = KneserNeyLM(order=order)
    lm.fit(CORPUS, bos=True, eos=False)
    return lm


@pytest.mark.parametrize("order", [1, 2, 3, 5])
@pytest.mark.parametrize(
    "context",
    [
        [BOS, BOS, BOS, BOS],  # sentence start
        ["sat", "on", "the"],  # seen context
        ["on", "the"],
        ["zebra", "the"],  # partly unseen
        ["zebra", "quux"],  # unseen
        [UNK, "the"],  # unknown word in the context
        [],  # no context
    ],
)
def test_modified_distribution_sums_to_one(order, context):
    lm = fitted(order)
    total = sum(lm.prob(w, context) for w in lm.vocab) + lm.prob("never-seen-word", context)
    assert total == pytest.approx(1.0, abs=1e-9)


def test_continuation_counts_lower_unigram_of_fixed_phrases():
    # "francisco" occurs 3 times, always after "san"; "glasses" 3 times after 3 different
    # words. Order 1 counts distinct left contexts, so "glasses" gets 3 and "francisco" 1.
    # (The probabilities are not compared: this toy corpus has no count >= 4, which makes
    # the Chen–Goodman D3+ estimate degenerate.)
    lm = fitted(2)
    assert lm.ngrams[1][("francisco",)] == lm.ngrams[1][("glasses",)] == 3
    lm.prepare_modified()
    assert lm.ngrams[1][("francisco",)] == 1
    assert lm.ngrams[1][("glasses",)] == 3


def test_sentence_initial_ngrams_keep_raw_counts():
    lm = fitted(3)
    raw_the_start = lm.ngrams[2][(BOS, "the")]  # raw count of "<s> the"
    assert raw_the_start == 3
    lm.prepare_modified()
    # Continuation count would be 1 (only "<s> <s> the" precedes it); KenLM keeps the raw count.
    assert lm.ngrams[2][(BOS, "the")] == raw_the_start
    # A non-initial bigram gets its continuation count: "on the" follows "sat" (twice) and "cat".
    assert lm.ngrams[2][("on", "the")] == 2
    assert (BOS,) not in lm.ngrams[1]


def test_fluent_text_scores_higher_than_scrambled():
    lm = fitted(3)
    fluent = "the dog sat on the mat".split()
    assert lm.mean_log10p(fluent) > lm.mean_log10p(list(reversed(fluent)))


def test_save_load_roundtrip_both_scorers(tmp_path):
    path = tmp_path / "kn.json"
    lm = fitted(3)
    lm.save(path)
    seqs = ["the cat sat on the log".split(), "glasses saw francisco".split(), "zebra the".split()]
    for kind in ("approx", "modified"):
        a, b = fitted(3), KneserNeyLM.load(path)
        for s in seqs:
            assert a.mean_log10p(s, kind=kind) == pytest.approx(b.mean_log10p(s, kind=kind), abs=1e-12)


def test_load_accepts_files_from_earlier_versions(tmp_path):
    # Earlier versions also stored derived tables. They are ignored and recomputed.
    path = tmp_path / "new.json"
    fitted(3).save(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload.pop("format")
    payload.update({"context_totals": [{}], "continuation": {}, "unique_followers": [{}],
                    "discounts": [[0, 0, 0]], "log10_unk": -9.0, "_cont_total": 1})
    old = tmp_path / "old.json"
    old.write_text(json.dumps(payload), encoding="utf-8")
    s = "the dog saw a cat".split()
    for kind in ("approx", "modified"):
        assert KneserNeyLM.load(old).mean_log10p(s, kind=kind) == pytest.approx(
            fitted(3).mean_log10p(s, kind=kind), abs=1e-12
        )


def test_modified_differs_from_approx():
    lm_a, lm_m = fitted(3), fitted(3)
    s = "the cat sat on the log".split()
    assert lm_a.mean_log10p(s, kind="approx") != pytest.approx(lm_m.mean_log10p(s), abs=1e-6)


def test_guards_after_in_place_conversion(tmp_path):
    lm = fitted(3)
    lm.mean_log10p("the cat".split(), kind="approx")  # approx first, then modified: allowed
    lm.mean_log10p("the cat".split())
    with pytest.raises(RuntimeError):
        lm.mean_log10p("the cat".split(), kind="approx")
    with pytest.raises(RuntimeError):
        lm.save(tmp_path / "x.json")
    with pytest.raises(ValueError):
        fitted(2).mean_log10p("the cat".split(), kind="other")
