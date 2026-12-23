"""The compact hashed-array LM must reproduce the dict model's modified Kneser–Ney exactly."""

import numpy as np
import pytest

from cipher_test.coherence.compact_kn import CompactKneserNeyLM, encode_stream
from cipher_test.coherence.kneser_ney import BOS, KneserNeyLM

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
    "the the the the the".split(),
    "cat".split(),
]
QUERIES = [
    "the cat sat on the log".split(),
    "glasses saw francisco near the mat".split(),
    "zebra the cat quux on".split(),
    "the".split(),
    "dark glasses are far".split(),
]


def pair(order, bos=True, eos=False):
    d = KneserNeyLM(order=order)
    d.fit(CORPUS, bos=bos, eos=eos)
    c = CompactKneserNeyLM(order=order)
    c.fit(CORPUS, bos=bos, eos=eos)
    return d, c


@pytest.mark.parametrize("order", [1, 2, 3, 5])
@pytest.mark.parametrize("bos", [True, False])
@pytest.mark.parametrize("eos", [False, True])
def test_sentence_scores_match_dict_model(order, bos, eos):
    d, c = pair(order, bos=bos, eos=eos)
    for q in QUERIES:
        assert c.mean_log10p(q, bos=bos, eos=eos) == pytest.approx(d.mean_log10p(q, bos=bos, eos=eos), abs=1e-6)


@pytest.mark.parametrize("order", [2, 3, 5])
def test_conditional_probabilities_match(order):
    d, c = pair(order)
    contexts = [[BOS] * (order - 1), ["sat", "on", "the"], ["zebra", "the"], ["the"], []]
    for ctx in contexts:
        for w in sorted(d.vocab) + ["never-seen"]:
            assert c.prob(w, ctx) == pytest.approx(d.prob(w, ctx), rel=1e-6, abs=1e-12)


def test_batch_equals_single():
    _, c = pair(5)
    batch = c.mean_log10p_batch(QUERIES + [[]])
    single = [c.mean_log10p(q) for q in QUERIES]
    assert np.allclose(batch[:-1], single)
    assert np.isnan(batch[-1])


def test_save_load_roundtrip(tmp_path):
    _, c = pair(5)
    path = c.save(tmp_path / "kn_5gram.npz")
    c2 = CompactKneserNeyLM.load(path)
    assert np.array_equal(c.mean_log10p_batch(QUERIES), c2.mean_log10p_batch(QUERIES))


def test_prefix_stream_model_equals_model_trained_on_prefix():
    # Nested training sets cut from one stream (learning curves) must equal separate training.
    vocab, ids, _ = encode_stream(CORPUS, pad=4, eos=False)
    cut = int(np.flatnonzero(ids == 0)[6])  # first 6 sentences
    from_prefix = CompactKneserNeyLM.from_stream(5, vocab, ids[:cut], eos=False)
    direct = CompactKneserNeyLM(order=5)
    direct.fit(CORPUS[:6])
    assert np.allclose(from_prefix.mean_log10p_batch(QUERIES), direct.mean_log10p_batch(QUERIES))


def test_one_stream_serves_lower_orders():
    vocab, ids, _ = encode_stream(CORPUS, pad=4, eos=False)
    tri = CompactKneserNeyLM.from_stream(3, vocab, ids, eos=False)
    d, _ = pair(3)
    for q in QUERIES:
        assert tri.mean_log10p(q) == pytest.approx(d.mean_log10p(q), abs=1e-6)


def test_load_rejects_other_files(tmp_path):
    p = tmp_path / "x.npz"
    np.savez(p, meta=np.frombuffer(b'{"format": "other"}', dtype=np.uint8))
    with pytest.raises(ValueError):
        CompactKneserNeyLM.load(p)
