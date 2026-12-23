from __future__ import annotations

import re
from pathlib import Path

from cipher_test.coherence.kneser_ney import KneserNeyLM
from cipher_test.coherence.normalize import normalize_tokens
from cipher_test.schema import Group, Line, TextRecord
from cipher_test.tokenize import C_A, tokenize_record, tokenize_text


def documents_to_sentences(recs: list[TextRecord]) -> list[list[str]]:
    sents: list[list[str]] = []
    for rec in recs:
        toks = normalize_tokens(tokenize_record(rec, C_A))
        if toks:
            sents.append(toks)
    return sents


def excluded_ids(targets: list[TextRecord], controls: list[TextRecord]) -> set[str]:
    return {r.id for r in targets} | {r.id for r in controls}


def train_split(
    recs: list[TextRecord],
    holdout_frac: float,
    rng,
) -> tuple[list[TextRecord], list[TextRecord]]:
    idx = list(range(len(recs)))
    rng.shuffle(idx)
    n_hold = max(1, int(round(len(recs) * holdout_frac))) if recs else 0
    hold_idx = set(idx[:n_hold])
    hold = [recs[i] for i in range(len(recs)) if i in hold_idx]
    train = [recs[i] for i in range(len(recs)) if i not in hold_idx]
    return train, hold


def train_models(
    train_docs: list[TextRecord],
    orders: list[int],
    bos: bool,
    eos: bool,
    out_dir: Path,
) -> dict[int, Path]:
    sents = documents_to_sentences(train_docs)
    paths: dict[int, Path] = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for order in orders:
        lm = KneserNeyLM(order=order)
        lm.fit(sents, bos=bos, eos=eos)
        path = out_dir / f"kn_{order}gram.json"
        lm.save(path)
        paths[order] = path
    return paths


# --- EEBO-TCP full-text training corpus (PROTOCOL D1) ---------------------------------

_SENT_SPLIT = re.compile(r"[.;:?!]+")


def tcp_volume_text(path: Path) -> str:
    """Running text of one TCP volume (<text> element), without notes and page furniture."""
    from lxml import etree

    from cipher_test.ingest.tei import _flatten, _local

    root = etree.parse(str(path), etree.XMLParser(recover=True, huge_tree=True, no_network=True)).getroot()
    text_el = next((el for el in root.iter() if _local(el.tag) == "text"), root)
    return _flatten(text_el, skip=frozenset({"note", "fw", "figure"}))


def text_to_sentences(text: str) -> list[list[str]]:
    """Split on sentence punctuation and normalize each piece (same normalization as scoring)."""
    out: list[list[str]] = []
    for piece in _SENT_SPLIT.split(text):
        toks = normalize_tokens(tokenize_text(piece, C_A))
        if toks:
            out.append(toks)
    return out


def tcp_lm_plan(
    tcp_dir: Path,
    meta_csv: Path | None,
    year_range: tuple[int, int],
    exclude_volumes: set[str],
    holdout_frac: float,
    rng,
    holdout_tokens_per_volume: int = 3000,
) -> tuple[list[Path], list[TextRecord], list[str]]:
    """Seeded split of the TCP volumes for LM training.

    Volumes in ``exclude_volumes`` (the target volumes and every volume that supplies a
    control paratext) are never used. Hold-out volumes are chosen first, at random (seeded).
    Returns the training volumes in their (seeded) reading order, the held-out documents
    (first ``holdout_tokens_per_volume`` tokens of each) and the held-out volume ids.
    """
    from cipher_test.ingest.tei import load_tcp_metadata

    meta = load_tcp_metadata(meta_csv) if meta_csv and meta_csv.exists() else {}
    lo, hi = year_range
    vols: list[Path] = []
    for p in sorted(Path(tcp_dir).glob("*.xml")):
        if p.stem in exclude_volumes:
            continue
        m = re.search(r"(1[4-7]\d\d)", meta.get(p.stem, {}).get("Date", ""))
        if m and lo <= int(m.group(1)) <= hi:
            vols.append(p)
    order = list(range(len(vols)))
    rng.shuffle(order)
    n_hold = max(1, int(round(len(vols) * holdout_frac))) if vols else 0
    hold_paths = [vols[i] for i in order[:n_hold]]
    train_paths = [vols[i] for i in order[n_hold:]]

    hold_recs: list[TextRecord] = []
    for p in hold_paths:
        toks = tokenize_text(tcp_volume_text(p), C_A)[:holdout_tokens_per_volume]
        hold_recs.append(
            TextRecord(
                id=f"{p.stem}_holdout", source=f"EEBO-TCP:{p.name}", date=None, genre="other",
                genre_evidence="manual", title_as_printed="", signature_as_printed="",
                author_attributed="", groups=[Group(group_id=1, lines=[Line(n=1, text=" ".join(toks))])],
            )
        )
    return train_paths, hold_recs, [p.stem for p in hold_paths]


def iter_tcp_sentences(train_paths: list[Path], max_tokens: int, used: list[str]):
    """Yield training sentences volume by volume until ``max_tokens`` tokens have been read.

    The sentence that crosses the budget is still yielded. Each volume read (even in part) is
    appended to ``used``. Streaming keeps the corpus out of memory as Python lists.
    """
    total = 0
    for p in train_paths:
        if total >= max_tokens:
            return
        used.append(p.stem)
        for s in text_to_sentences(tcp_volume_text(p)):
            yield s
            total += len(s)
            if total >= max_tokens:
                return


def tcp_lm_corpus(
    tcp_dir: Path,
    meta_csv: Path | None,
    year_range: tuple[int, int],
    exclude_volumes: set[str],
    holdout_frac: float,
    max_tokens: int,
    rng,
    holdout_tokens_per_volume: int = 3000,
) -> tuple[list[list[str]], list[str], list[TextRecord], list[str]]:
    """Training sentences (as a list) and held-out documents drawn from whole TCP volumes.

    Same split as tcp_lm_plan; training volumes are read in order until ``max_tokens``.
    The dict-based LM keeps every n-gram in memory, so the budget bounds RAM. The compact LM
    streams instead (tcp_lm_plan + iter_tcp_sentences).
    """
    train_paths, hold_recs, hold_vols = tcp_lm_plan(
        tcp_dir, meta_csv, year_range, exclude_volumes, holdout_frac, rng, holdout_tokens_per_volume
    )
    used: list[str] = []
    sents = list(iter_tcp_sentences(train_paths, max_tokens, used))
    return sents, used, hold_recs, hold_vols


def train_models_from_sentences(
    sents: list[list[str]], orders: list[int], bos: bool, eos: bool, out_dir: Path
) -> dict[int, Path]:
    paths: dict[int, Path] = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for order in orders:
        lm = KneserNeyLM(order=order)
        lm.fit(sents, bos=bos, eos=eos)
        path = out_dir / f"kn_{order}gram.json"
        lm.save(path)
        paths[order] = path
    return paths


def train_compact_models(
    sentences, orders: list[int], bos: bool, eos: bool, out_dir: Path
) -> tuple[dict[int, Path], int, dict[int, dict[int, int]]]:
    """Train compact modified-KN models of each order from one streamed pass over the corpus.

    The stream is padded for the highest order; lower orders reuse it unchanged. Returns the
    model paths, the number of training tokens and the n-gram type counts per model.
    """
    from cipher_test.coherence.compact_kn import CompactKneserNeyLM, encode_stream

    vocab, ids, n_tokens = encode_stream(sentences, max(orders) - 1 if bos else 0, eos)
    paths: dict[int, Path] = {}
    types: dict[int, dict[int, int]] = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for order in sorted(orders, reverse=True):
        lm = CompactKneserNeyLM.from_stream(order, vocab, ids, eos=eos)
        paths[order] = lm.save(out_dir / f"kn_{order}gram.npz")
        types[order] = lm.n_types()
        del lm
    return paths, n_tokens, types
