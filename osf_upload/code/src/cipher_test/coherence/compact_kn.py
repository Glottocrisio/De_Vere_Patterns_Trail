"""Compact interpolated modified Kneser–Ney n-gram LM on hashed NumPy arrays.

The model is the same as the modified scorer of ``KneserNeyLM`` (coherence/kneser_ney.py):

* highest order: raw counts; lower orders: continuation counts (distinct words seen before the
  n-gram); n-grams that start with <s>, or have no left context at all, keep raw counts;
* discounts D1, D2, D3+ per order from the count-of-counts of the counts that order uses;
* backoff weight of a context (D1·N1 + D2·N2 + D3+·N3+) / count(context);
* order 1 interpolated with a uniform distribution over the vocabulary plus <unk>.

tests/test_compact_kn.py checks that both implementations give the same probabilities.

Why a second implementation. The dict model holds every n-gram as a Python tuple key, a few
hundred bytes per n-gram (1.7 GB to train a 5-gram on 2M tokens). Here each n-gram is a 64-bit
hash of its word ids (a splitmix64 chain) in a sorted uint64 array, with a uint32 count:
12 bytes per n-gram, plus 16 bytes per context (hash, total, backoff mass). Counting runs per
order with ``np.unique`` over all occurrences, from the highest order down, so only one order's
working arrays exist at a time. Word ids are 32-bit and window hashes are mixed in place.
Measured on the 500 TCP pilot volumes (22.6M tokens): the order-5 fit peaks at 2.45 GB, about
110 bytes per training token (3.41 GB before the per-order rewrite, with identical tables).

Hash collisions. Two different n-grams sharing a hash would be merged. With 10^8 keys in 2^64
the chance of even one collision is about 3·10^-4, and a single merged pair has no measurable
effect on any score.

Scoring is vectorised: ``mean_log10p_batch`` scores many sequences in one pass. ``mean_log10p``
(one sequence) has the same signature as the dict model's, so callers need not care which
backend they hold.
"""

from __future__ import annotations

import json
from array import array
from collections.abc import Iterable
from pathlib import Path

import numpy as np

BOS = "<s>"
EOS = "</s>"
UNK = "<unk>"
SEP_ID, BOS_ID, EOS_ID, UNK_ID = 0, 1, 2, 3
FIRST_WORD_ID = 4
FORMAT = "compact-mkn-1"

_U = np.uint64
_SEED = _U(0x243F6A8885A308D3)
_K = _U(0x9E3779B97F4A7C15)
_C1 = _U(0xBF58476D1CE4E5B9)
_C2 = _U(0x94D049BB133111EB)
_S27, _S30, _S31 = _U(27), _U(30), _U(31)


def _extend(prev: np.ndarray, ids: np.ndarray) -> np.ndarray:
    """Hash of window [s, s+n) from the hash of [s, s+n-1) and the id at s+n-1 (splitmix64)."""
    z = prev * _K
    z += ids
    z += _U(1)
    z ^= z >> _S30
    z *= _C1
    z ^= z >> _S27
    z *= _C2
    z ^= z >> _S31
    return z


_CHUNK = 1 << 20
_SEED_K1 = _U((0x243F6A8885A308D3 * 0x9E3779B97F4A7C15 + 1) % (1 << 64))


def _mix(z: np.ndarray, ids: np.ndarray) -> None:
    """In place, z <- _extend(z, ids), in chunks so the temporaries stay small."""
    for a in range(0, len(z), _CHUNK):
        zc = z[a : a + _CHUNK]
        zc *= _K
        zc += ids[a : a + _CHUNK]
        zc += _U(1)
        zc ^= zc >> _S30
        zc *= _C1
        zc ^= zc >> _S27
        zc *= _C2
        zc ^= zc >> _S31


def _window_hashes(ids: np.ndarray, k: int) -> np.ndarray:
    """Hashes of every window of length k >= 1: array of length len(ids) - k + 1."""
    L = len(ids)
    z = np.full(L, _SEED, dtype=np.uint64)
    for j in range(1, k + 1):
        z = z[: L - j + 1]
        _mix(z, ids[j - 1 :])
    return z


def _sep_prefix(ids: np.ndarray) -> np.ndarray:
    """P[k] = number of sentence separators in ids[:k]; window [a, b) is SEP-free iff P[b] == P[a]."""
    dt = np.int32 if len(ids) < (1 << 31) - 1 else np.int64
    p = np.zeros(len(ids) + 1, dtype=dt)
    np.cumsum(ids == SEP_ID, dtype=dt, out=p[1:])
    return p


def _lookup(keys: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if len(keys) == 0:
        return np.zeros(len(q), dtype=bool), np.zeros(len(q), dtype=np.int64)
    idx = np.searchsorted(keys, q)
    idx[idx == len(keys)] = 0
    return keys[idx] == q, idx


def _discounts(counts: np.ndarray) -> tuple[float, float, float]:
    """Chen–Goodman estimates, clamped as in KneserNeyLM._discounts_from."""
    n1 = int(np.count_nonzero(counts == 1))
    n2 = int(np.count_nonzero(counts == 2))
    n3 = int(np.count_nonzero(counts == 3))
    n4 = int(np.count_nonzero(counts >= 4))
    if n1 == 0 or n1 + 2 * n2 == 0:
        return (0.5, 1.0, 1.5)
    y = n1 / (n1 + 2 * n2)
    d1 = 1 - 2 * y * (n2 / n1) if n1 else 0.5
    d2 = 2 - 3 * y * (n3 / n2) if n2 else 1.0
    d3 = 3 - 4 * y * (n4 / n3) if n3 else 1.5
    return (min(max(0.0, d1), 0.999), min(max(0.0, d2), 1.999), min(max(0.0, d3), 2.999))


def _discount_of(c: np.ndarray, d: tuple[float, float, float]) -> np.ndarray:
    return np.where(c == 1, d[0], np.where(c == 2, d[1], np.where(c >= 3, d[2], 0.0)))


class Vocabulary:
    """Word <-> id map shared by models trained on the same stream."""

    def __init__(self, words: list[str] | None = None) -> None:
        self.words: list[str] = list(words or [])
        self.index: dict[str, int] = {w: i + FIRST_WORD_ID for i, w in enumerate(self.words)}

    def add(self, w: str) -> int:
        i = self.index.get(w)
        if i is None:
            i = len(self.words) + FIRST_WORD_ID
            self.index[w] = i
            self.words.append(w)
        return i

    def get(self, w: str) -> int:
        return self.index.get(w, UNK_ID)


def encode_stream(
    sentences: Iterable[list[str]], pad: int, eos: bool, vocab: Vocabulary | None = None
) -> tuple[Vocabulary, np.ndarray, int]:
    """Training stream: per sentence SEP, ``pad`` × <s>, word ids, optional </s>.

    One stream padded for the highest order serves every lower order too: windows that lie
    wholly in the padding are all <s> and are never counted. Returns the vocabulary, the stream
    and the number of word tokens.
    """
    vocab = vocab or Vocabulary()
    buf = array("I")  # 32-bit word ids
    assert buf.itemsize == 4
    head = [SEP_ID] + [BOS_ID] * pad
    n_tokens = 0
    add = vocab.add
    for sent in sentences:
        if not sent:
            continue
        buf.extend(head)
        buf.extend(add(w) for w in sent)
        n_tokens += len(sent)
        if eos:
            buf.append(EOS_ID)
    ids = np.frombuffer(buf, dtype=np.uint32) if len(buf) else np.zeros(0, dtype=np.uint32)
    return vocab, ids, n_tokens


class CompactKneserNeyLM:
    def __init__(self, order: int = 5) -> None:
        if order < 1:
            raise ValueError("order must be >= 1")
        self.order = order
        self.vocab = Vocabulary()
        self.n_vocab = 0  # distinct words seen in training (+ </s> when trained with eos)
        self.eos_in_vocab = False
        empty_u = np.zeros(0, dtype=np.uint64)
        self.keys = [empty_u] * (order + 1)  # sorted n-gram hashes per order
        self.counts = [np.zeros(0, dtype=np.uint32)] * (order + 1)  # counts this order uses
        self.ctx_keys = [empty_u] * (order + 1)  # sorted context hashes per order
        self.ctx_tot = [np.zeros(0, dtype=np.uint32)] * (order + 1)  # count(context)
        self.ctx_mass = [np.zeros(0, dtype=np.float32)] * (order + 1)  # D1 N1 + D2 N2 + D3 N3+
        self.discounts: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0)] * (order + 1)

    # --- training -----------------------------------------------------------------------

    def fit(self, sentences: Iterable[list[str]], bos: bool = True, eos: bool = False) -> None:
        vocab, ids, _ = encode_stream(sentences, self.order - 1 if bos else 0, eos)
        self.fit_stream(vocab, ids, eos=eos)

    @classmethod
    def from_stream(cls, order: int, vocab: Vocabulary, ids: np.ndarray, eos: bool) -> "CompactKneserNeyLM":
        lm = cls(order=order)
        lm.fit_stream(vocab, ids, eos=eos)
        return lm

    def fit_stream(self, vocab: Vocabulary, ids: np.ndarray, eos: bool) -> None:
        """Build the tables from an encoded stream (see encode_stream).

        Orders are processed from the highest down. Order n needs, from order n+1, only the
        number of distinct left neighbours of each n-gram (its continuation count), so each
        order's working arrays are freed before the next order starts.
        """
        N = self.order
        self.vocab = vocab
        self.eos_in_vocab = bool(eos)
        ids = np.ascontiguousarray(ids)
        if ids.dtype != np.uint32:
            ids = ids.astype(np.uint32)
        L = len(ids)
        present = int(np.count_nonzero(np.bincount(ids, minlength=FIRST_WORD_ID)[FIRST_WORD_ID:])) if L else 0
        self.n_vocab = present + (1 if eos else 0)
        P = _sep_prefix(ids)
        suf_tab: tuple[np.ndarray, np.ndarray] | None = None
        for n in range(min(N, L), 0, -1):
            m = L - n + 1
            # Hashes of the n-gram windows starting at s in [0, m).
            if n > 1:
                h = _window_hashes(ids, n - 1)[:m]  # a view; mixed in place into n-gram hashes
                _mix(h, ids[n - 1 :])
            else:
                h = np.full(L, _SEED, dtype=np.uint64)
                _mix(h, ids)
            # A window counts if it holds no sentence separator and does not end in <s>.
            # That leaves exactly the windows of a sentence padded with n-1 <s>.
            valid = (P[n : n + m] - P[:m]) == 0
            valid &= ids[n - 1 :] != BOS_ID
            pos = np.flatnonzero(valid)
            del valid
            hp = h[pos]
            del h
            keys, first, raw = np.unique(hp, return_index=True, return_counts=True)
            del hp
            rep = pos[first]
            del pos, first
            bos_first = ids[rep] == BOS_ID
            if n > 1:
                hc = _window_hashes(ids, n - 1)  # windows of length n-1; length m + 1
                ctx = hc[rep]  # hash of [s, s+n-1)
                suf = hc[rep + 1]  # hash of [s+1, s+n)
                del hc
            else:
                ctx = np.full(len(keys), _SEED, dtype=np.uint64)  # the empty context
                suf = None
            del rep
            adj = raw.astype(np.uint32)
            del raw
            if suf_tab is not None:
                # Lower order: continuation counts, except n-grams starting with <s>.
                hit, idx = _lookup(suf_tab[0], keys)
                use = hit & ~bos_first
                adj[use] = suf_tab[1][idx[use]]
                del hit, idx, use
            del bos_first
            if suf is not None:
                sk, n_left = np.unique(suf, return_counts=True)
                suf_tab = (sk, n_left.astype(np.uint32))
                del suf, sk, n_left
            else:
                suf_tab = None
            disc = _discounts(adj)
            ctx_keys, inv = np.unique(ctx, return_inverse=True)
            del ctx
            self.keys[n] = keys
            self.counts[n] = adj
            self.ctx_keys[n] = ctx_keys
            self.ctx_tot[n] = np.bincount(inv, weights=adj, minlength=len(ctx_keys)).astype(np.uint32)
            self.ctx_mass[n] = np.bincount(
                inv, weights=_discount_of(adj, disc), minlength=len(ctx_keys)
            ).astype(np.float32)
            self.discounts[n] = disc
            del inv

    # --- scoring ------------------------------------------------------------------------

    def _encode(self, tokens: list[str]) -> list[int]:
        get = self.vocab.get
        special = {BOS: BOS_ID, EOS: EOS_ID if self.eos_in_vocab else UNK_ID}
        return [special.get(w) or get(w) for w in tokens]

    def log10_probs_batch(
        self, seqs: list[list[str]], bos: bool = True, eos: bool = False
    ) -> list[np.ndarray]:
        """log10 P(token | history) for every token of every sequence (and </s> if eos)."""
        N = self.order
        head = [SEP_ID] + ([BOS_ID] * (N - 1) if bos else [])
        buf: list[int] = []
        targets: list[int] = []
        lengths: list[int] = []
        eos_id = EOS_ID if self.eos_in_vocab else UNK_ID
        for toks in seqs:
            buf.extend(head)
            ids = self._encode(toks)
            if eos and toks:
                ids.append(eos_id)
            start = len(buf)
            buf.extend(ids)
            targets.extend(range(start, start + len(ids)))
            lengths.append(len(ids))
        if not targets:
            return [np.zeros(0) for _ in seqs]
        ids = np.asarray(buf, dtype=np.uint64)
        t = np.asarray(targets, dtype=np.int64)
        L = len(ids)
        P = _sep_prefix(ids)
        uniform = 1.0 / (self.n_vocab + 1)
        h_prev = np.full(L, _SEED, dtype=np.uint64)
        h = _extend(h_prev, ids)  # order 1 windows
        # Order 1.
        p = np.full(len(t), uniform)
        if len(self.ctx_tot[1]):
            total = float(self.ctx_tot[1][0])
            mass = float(self.ctx_mass[1][0])
            hit, idx = _lookup(self.keys[1], h[t])
            c = np.where(hit, self.counts[1][idx], 0).astype(np.float64)
            p = (c - _discount_of(c, self.discounts[1])) / total + mass / total * uniform
        for n in range(2, N + 1):
            if L - n + 1 <= 0:
                break  # no window of length n at all: every history is shorter, keep p
            h_prev, h = h, _extend(h[: L - n + 1], ids[n - 1 :])
            s = t - n + 1
            ok = s >= 0
            s0 = np.where(ok, s, 0)
            ok &= (P[t + 1] - P[s0]) == 0  # history and token in one sentence
            hit_c, ic = _lookup(self.ctx_keys[n], h_prev[s0])
            hit_c &= ok
            total = np.where(hit_c, self.ctx_tot[n][ic], 0).astype(np.float64)
            mass = np.where(hit_c, self.ctx_mass[n][ic], 0.0).astype(np.float64)
            hit_n, inn = _lookup(self.keys[n], h[s0])
            hit_n &= hit_c
            c = np.where(hit_n, self.counts[n][inn], 0).astype(np.float64)
            safe = np.where(total > 0, total, 1.0)
            p_n = (c - _discount_of(c, self.discounts[n])) / safe + mass / safe * p
            p = np.where(total > 0, p_n, p)
        logp = np.log10(np.maximum(p, 1e-15))
        out, k = [], 0
        for n_ids in lengths:
            out.append(logp[k : k + n_ids])
            k += n_ids
        return out

    def mean_log10p_batch(self, seqs: list[list[str]], bos: bool = True, eos: bool = False) -> np.ndarray:
        """Mean log10 probability per token (the </s> term, if any, divided by len(tokens))."""
        res = np.full(len(seqs), np.nan)
        for i, (toks, lp) in enumerate(zip(seqs, self.log10_probs_batch(seqs, bos=bos, eos=eos))):
            if toks:
                res[i] = float(lp.sum()) / len(toks)
        return res

    def mean_log10p(self, tokens: list[str], bos: bool = True, eos: bool = False, *, kind: str = "modified") -> float:
        if kind != "modified":
            raise ValueError("the compact model implements the modified Kneser–Ney scorer only")
        if not tokens:
            return float("nan")
        return float(self.mean_log10p_batch([tokens], bos=bos, eos=eos)[0])

    def log10_sentence(self, tokens: list[str], bos: bool = True, eos: bool = False) -> float:
        if not tokens:
            return 0.0
        return float(self.log10_probs_batch([tokens], bos=bos, eos=eos)[0].sum())

    def prob(self, word: str, context: list[str]) -> float:
        """P(word | context) with the context as given (no <s> padding added)."""
        N = self.order
        ctx = list(context[-(N - 1) :]) if N > 1 else []
        lp = self.log10_probs_batch([ctx + [word]], bos=False)[0][-1]
        # log10_probs_batch clips at 1e-15; undo the log for callers wanting a probability.
        return float(10.0 ** lp)

    # --- storage ------------------------------------------------------------------------

    def save(self, path: Path) -> Path:
        """Write one uncompressed .npz (no pickled objects). Returns the path written."""
        path = Path(path)
        if path.suffix != ".npz":
            path = path.with_suffix(".npz")
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {
            "format": FORMAT,
            "order": self.order,
            "n_vocab": self.n_vocab,
            "eos_in_vocab": self.eos_in_vocab,
            "discounts": [list(d) for d in self.discounts],
        }
        arrays = {
            "meta": np.frombuffer(json.dumps(meta).encode("utf-8"), dtype=np.uint8),
            "words": np.frombuffer("\n".join(self.vocab.words).encode("utf-8"), dtype=np.uint8),
        }
        for n in range(1, self.order + 1):
            arrays[f"keys{n}"] = self.keys[n]
            arrays[f"counts{n}"] = self.counts[n]
            arrays[f"ctx_keys{n}"] = self.ctx_keys[n]
            arrays[f"ctx_tot{n}"] = self.ctx_tot[n]
            arrays[f"ctx_mass{n}"] = self.ctx_mass[n]
        with path.open("wb") as f:
            np.savez(f, **arrays)
        return path

    @classmethod
    def load(cls, path: Path) -> "CompactKneserNeyLM":
        with np.load(Path(path), allow_pickle=False) as z:
            meta = json.loads(z["meta"].tobytes().decode("utf-8"))
            if meta.get("format") != FORMAT:
                raise ValueError(f"{path}: not a {FORMAT} model")
            lm = cls(order=int(meta["order"]))
            words = z["words"].tobytes().decode("utf-8")
            lm.vocab = Vocabulary(words.split("\n") if words else [])
            lm.n_vocab = int(meta["n_vocab"])
            lm.eos_in_vocab = bool(meta["eos_in_vocab"])
            lm.discounts = [tuple(d) for d in meta["discounts"]]
            for n in range(1, lm.order + 1):
                lm.keys[n] = z[f"keys{n}"]
                lm.counts[n] = z[f"counts{n}"]
                lm.ctx_keys[n] = z[f"ctx_keys{n}"]
                lm.ctx_tot[n] = z[f"ctx_tot{n}"]
                lm.ctx_mass[n] = z[f"ctx_mass{n}"]
        return lm

    def n_types(self) -> dict[int, int]:
        return {n: int(len(self.keys[n])) for n in range(1, self.order + 1)}
