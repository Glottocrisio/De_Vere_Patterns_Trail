"""In-repo interpolated modified Kneser–Ney n-gram LM (KenLM fallback).

Scoring follows Chen and Goodman (1998). The highest order uses raw counts.
Every lower order uses continuation counts: how many distinct words precede the
n-gram. N-grams that begin with <s> keep their raw counts, as in KenLM, because
<s> has no left context (otherwise every sentence-initial word would get the
same continuation count of 1). The backoff weight of a context is

    (D1 * N1 + D2 * N2 + D3+ * N3+) / count(context)

with D1, D2, D3+ estimated per order from the counts that order uses. Order 1
interpolates with a uniform distribution over the vocabulary plus <unk>, so each
conditional distribution sums to one over vocab ∪ {<unk>}.

The earlier approximation (raw counts at every order, backoff weight = unique
followers × mean discount) is kept as ``kind="approx"`` so the same trained model
can be scored both ways.

Memory. ``fit`` collects raw n-gram counts only, and only raw counts are written
to disk. A scorer derives its tables on first use: ``prepare_approx`` adds the
approximate tables, ``prepare_modified`` converts the counts in place. After
``prepare_modified`` the raw counts are gone, so the approximate scorer and
``save`` are no longer available: load the file again for those.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

BOS = "<s>"
EOS = "</s>"
UNK = "<unk>"
FORMAT = "raw-counts-2"

_RAW, _APPROX, _MODIFIED = "raw", "approx", "modified"


class KneserNeyLM:
    def __init__(self, order: int = 5) -> None:
        if order < 1:
            raise ValueError("order must be >= 1")
        self.order = order
        # Raw counts per order until prepare_modified, which replaces orders < N with
        # continuation counts.
        self.ngrams: list[Counter] = [Counter() for _ in range(order + 1)]
        self.vocab: set[str] = set()
        # Count of each context. Approximate scorer: sum of raw counts. Modified scorer:
        # sum of the counts that order uses.
        self.context_totals: list[Counter] = [Counter() for _ in range(order + 1)]
        # Modified scorer only.
        self.discounts: list[tuple[float, float, float]] = [(0.0, 0.0, 0.0) for _ in range(order + 1)]
        self._kn_mass: list[Counter] = [Counter() for _ in range(order + 1)]  # D1*N1 + D2*N2 + D3*N3+
        self._uniform: float = 1.0
        # Approximate scorer only.
        self.continuation: Counter = Counter()  # unique left contexts for unigrams
        self.unique_followers: list[dict] = [{} for _ in range(order + 1)]
        self._approx_discounts: list[tuple[float, float, float]] = []
        self._cont_total: int = 1
        self.log10_unk: float = -5.0
        self._state: str = _RAW

    # --- training -------------------------------------------------------------------

    def _ngrams_of(self, sentence: list[str], n: int, bos: bool, eos: bool):
        toks = ([BOS] * (n - 1) if bos and n > 1 else ([BOS] if bos else [])) + sentence
        if eos:
            toks = toks + [EOS]
        for i in range(len(toks) - n + 1):
            yield tuple(toks[i : i + n])

    def fit(self, sentences: list[list[str]], bos: bool = True, eos: bool = False) -> None:
        """Collect raw counts. Scoring tables are derived on first use."""
        if self._state != _RAW:
            raise RuntimeError("fit() needs a fresh model")
        for sent in sentences:
            self.vocab.update(sent)
            for n in range(1, self.order + 1):
                for ng in self._ngrams_of(sent, n, bos=bos, eos=eos):
                    self.ngrams[n][ng] += 1
        if eos:
            self.vocab.add(EOS)

    # --- discounts ------------------------------------------------------------------

    @staticmethod
    def _clamp_discounts(d1: float, d2: float, d3: float) -> tuple[float, float, float]:
        """Keep D(c) < c so a seen n-gram keeps some probability and backoff stays below 1."""
        return (
            min(max(0.0, d1), 0.999),
            min(max(0.0, d2), 1.999),
            min(max(0.0, d3), 2.999),
        )

    @staticmethod
    def _discounts_from(counts: Counter) -> tuple[float, float, float]:
        n1 = n2 = n3 = n4 = 0
        for c in counts.values():
            if c == 1:
                n1 += 1
            elif c == 2:
                n2 += 1
            elif c == 3:
                n3 += 1
            elif c >= 4:
                n4 += 1
        if n1 == 0 or n1 + 2 * n2 == 0:
            return (0.5, 1.0, 1.5)
        y = n1 / (n1 + 2 * n2)
        d1 = 1 - 2 * y * (n2 / n1) if n1 else 0.5
        d2 = 2 - 3 * y * (n3 / n2) if n2 else 1.0
        d3 = 3 - 4 * y * (n4 / n3) if n3 else 1.5
        return KneserNeyLM._clamp_discounts(d1, d2, d3)

    def _D(self, n: int, count: int) -> float:
        d1, d2, d3 = self.discounts[n]
        if count <= 0:
            return 0.0
        if count == 1:
            return d1
        if count == 2:
            return d2
        return d3

    # --- modified Kneser–Ney ------------------------------------------------------------

    def prepare_modified(self) -> None:
        """Convert raw counts in place into the tables modified Kneser–Ney scores with.

        Order N keeps raw counts. Order n < N gets continuation counts: the number of
        distinct n+1-grams it is the suffix of (n-gram keys are distinct, so no sets are
        needed). An n-gram that starts with <s>, or has no left context at all, keeps its
        raw count. <s> itself is never predicted, so it is dropped from order 1.
        """
        if self._state == _MODIFIED:
            return
        # Free the approximate tables, if any. The raw counts are still intact.
        self.continuation = Counter()
        self.unique_followers = [{} for _ in range(self.order + 1)]
        self._approx_discounts = []
        N = self.order
        self.ngrams[1].pop((BOS,), None)
        for n in range(N, 1, -1):
            # The keys of self.ngrams[n] are unchanged by its own conversion, so this
            # works whether order n has been converted already or not.
            kn: Counter = Counter()
            for ng in self.ngrams[n]:
                kn[ng[1:]] += 1
            for ng, c in self.ngrams[n - 1].items():
                if ng[0] == BOS or ng not in kn:
                    kn[ng] = c
            self.ngrams[n - 1] = kn
        for n in range(1, N + 1):
            counts = self.ngrams[n]
            d1, d2, d3 = self.discounts[n] = self._discounts_from(counts)
            tot: Counter = Counter()
            mass: Counter = Counter()
            for ng, c in counts.items():
                ctx = ng[:-1]
                tot[ctx] += c
                mass[ctx] += d1 if c == 1 else (d2 if c == 2 else d3)
            self.context_totals[n] = tot
            self._kn_mass[n] = mass
        self._uniform = 1.0 / (len(self.vocab) + 1)
        self._state = _MODIFIED

    def prob(self, word: str, context: list[str]) -> float:
        self.prepare_modified()
        w = word if word in self.vocab else UNK
        ctx = tuple(context[-(self.order - 1) :]) if self.order > 1 else tuple()
        # With fewer context words than order - 1 (no <s> padding), start lower.
        n = min(self.order, len(ctx) + 1)
        return self._p_kn(w, ctx[len(ctx) - (n - 1) :], n)

    def _p_kn(self, word: str, context: tuple[str, ...], n: int) -> float:
        if n == 1:
            total = self.context_totals[1].get(tuple(), 0)
            if total <= 0:
                return self._uniform
            c = 0 if word == UNK else self.ngrams[1].get((word,), 0)
            d = self._D(1, c) if c else 0.0
            return (c - d) / total + self._kn_mass[1].get(tuple(), 0.0) / total * self._uniform
        ctx = context[-(n - 1) :]
        lower = self._p_kn(word, ctx[1:], n - 1)
        total = self.context_totals[n].get(ctx, 0)
        if total <= 0:
            return lower
        c = 0 if word == UNK else self.ngrams[n].get(ctx + (word,), 0)
        d = self._D(n, c) if c else 0.0
        return (c - d) / total + self._kn_mass[n].get(ctx, 0.0) / total * lower

    # --- earlier approximation (kept for comparison) ------------------------------------

    def prepare_approx(self) -> None:
        """Derive the approximate scorer's tables from the raw counts.

        These are exactly what earlier versions computed in fit() and stored on disk:
        raw context totals, unique followers per context, unigram continuation counts,
        discounts from raw counts and a fixed unknown-word penalty.
        """
        if self._state == _APPROX:
            return
        if self._state == _MODIFIED:
            raise RuntimeError(
                "The raw counts were converted by prepare_modified(); load the model again "
                "to score with the approximate scorer."
            )
        N = self.order
        for n in range(1, N + 1):
            tot: Counter = Counter()
            foll: Counter = Counter()
            for ng, c in self.ngrams[n].items():
                tot[ng[:-1]] += c
                foll[ng[:-1]] += 1
            self.context_totals[n] = tot
            if n >= 2:
                self.unique_followers[n] = dict(foll)
        if N == 1:
            self.continuation = Counter({ng[0]: c for ng, c in self.ngrams[1].items()})
        else:
            cont: Counter = Counter()
            for ng in self.ngrams[2]:
                cont[ng[1]] += 1
            self.continuation = cont
        self._cont_total = sum(self.continuation.values()) or 1
        self._approx_discounts = [(0.0, 0.0, 0.0)] + [
            self._discounts_from(self.ngrams[n]) for n in range(1, N + 1)
        ]
        self.log10_unk = math.log10(1.0 / (len(self.vocab) + 1) * 1e-3)
        self._state = _APPROX

    def prob_approx(self, word: str, context: list[str]) -> float:
        """Previous scorer: raw counts at every order and a mean-discount backoff weight."""
        self.prepare_approx()
        w = word if word in self.vocab else UNK
        ctx = tuple(context[-(self.order - 1) :]) if self.order > 1 else tuple()
        return self._p_approx(w, ctx, self.order)

    def _D_approx(self, n: int, count: int) -> float:
        d1, d2, d3 = self._approx_discounts[n]
        if count <= 0:
            return 0.0
        if count == 1:
            return d1
        if count == 2:
            return d2
        return d3

    def _p_approx(self, word: str, context: tuple[str, ...], n: int) -> float:
        if n == 1:
            cont = self.continuation.get(word, 0)
            if word == UNK or cont == 0:
                return 10 ** self.log10_unk
            return cont / self._cont_total
        ctx = context[-(n - 1) :] if n > 1 else tuple()
        total = self.context_totals[n].get(ctx, 0)
        c = self.ngrams[n].get(ctx + (word,), 0)
        if total > 0:
            d = self._D_approx(n, c) if c else 0.0
            disc = max(c - d, 0.0) / total
            uniq = self.unique_followers[n].get(ctx, 0)
            d1, d2, d3 = self._approx_discounts[n]
            gamma = (uniq * ((d1 + d2 + d3) / 3.0)) / total if uniq else 0.0
            gamma = min(1.0, max(0.0, gamma))
            lower = self._p_approx(word, ctx[1:] if len(ctx) > 1 else tuple(), n - 1)
            p = disc + gamma * lower
            return p if p > 0 else lower
        return self._p_approx(word, ctx[1:] if len(ctx) > 1 else tuple(), n - 1)

    # --- sentence scores ------------------------------------------------------------------

    def log10_sentence(
        self, tokens: list[str], bos: bool = True, eos: bool = False, *, kind: str = "modified"
    ) -> float:
        if kind not in ("modified", "approx"):
            raise ValueError(f"unknown scorer kind: {kind!r}")
        if not tokens:
            return 0.0
        prob = self.prob if kind == "modified" else self.prob_approx
        ctx: list[str] = [BOS] * (self.order - 1) if bos and self.order > 1 else ([BOS] if bos else [])
        total = 0.0
        for w in tokens:
            p = max(prob(w, ctx), 1e-15)
            total += math.log10(p)
            ctx = (ctx + [w if w in self.vocab else UNK])[-(self.order - 1) :] if self.order > 1 else []
        if eos:
            total += math.log10(max(prob(EOS, ctx), 1e-15))
        return total

    def mean_log10p(
        self, tokens: list[str], bos: bool = True, eos: bool = False, *, kind: str = "modified"
    ) -> float:
        if not tokens:
            return float("nan")
        return self.log10_sentence(tokens, bos=bos, eos=eos, kind=kind) / len(tokens)

    # --- storage ---------------------------------------------------------------------------

    def save(self, path: Path) -> None:
        """Write the raw counts, one order at a time to keep peak memory low."""
        if self._state == _MODIFIED:
            raise RuntimeError("save() needs raw counts: save before scoring with the modified scorer.")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            f.write(
                '{"format": %s, "order": %d, "vocab": %s, "ngrams": ['
                % (json.dumps(FORMAT), self.order, json.dumps(sorted(self.vocab)))
            )
            for n in range(self.order + 1):
                if n:
                    f.write(", ")
                f.write(json.dumps({" ".join(k): v for k, v in self.ngrams[n].items()}))
            f.write("]}")

    @classmethod
    def load(cls, path: Path) -> "KneserNeyLM":
        """Read the raw counts. Files written by earlier versions also hold derived tables
        (context totals, unique followers, continuation, discounts); those are ignored and
        recomputed, identically, by prepare_approx()."""
        text = Path(path).read_text(encoding="utf-8")
        payload = json.loads(text)
        del text
        lm = cls(order=int(payload["order"]))
        lm.vocab = set(payload.pop("vocab"))
        tables = payload.pop("ngrams")
        payload.clear()
        for n in range(len(tables)):
            d, tables[n] = tables[n], None
            lm.ngrams[n] = Counter({tuple(k.split()) if k else tuple(): v for k, v in d.items()})
            del d
        return lm


def try_kenlm(order: int):
    try:
        import kenlm  # type: ignore
    except Exception:
        return None
    return kenlm
