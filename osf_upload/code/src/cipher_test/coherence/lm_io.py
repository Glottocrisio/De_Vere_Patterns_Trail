"""Which LM file the pipeline uses, by backend (config ``lm_backend``).

* ``compact`` (default): compact modified Kneser–Ney, ``runs/_lm/kn_<order>gram.npz``.
* ``dict``: the dict-based model, ``runs/_lm/kn_<order>gram.json`` (2M-token cap in practice).

Both score with interpolated modified Kneser–Ney and give the same probabilities
(tests/test_compact_kn.py).
"""

from __future__ import annotations

from pathlib import Path

BACKENDS = ("compact", "dict")


def backend_of(cfg: dict) -> str:
    backend = str(cfg.get("lm_backend", "compact"))
    if backend not in BACKENDS:
        raise ValueError(f"lm_backend must be one of {BACKENDS}, not {backend!r}")
    return backend


def lm_path(lm_dir: Path, order: int, backend: str) -> Path:
    return Path(lm_dir) / f"kn_{int(order)}gram.{'npz' if backend == 'compact' else 'json'}"


def load_lm(lm_dir: Path, order: int, backend: str):
    path = lm_path(lm_dir, order, backend)
    if not path.exists():
        raise SystemExit(f"No {backend} LM at {path}. Run `cipher-test train-lm` with lm_backend: {backend}.")
    if backend == "compact":
        from cipher_test.coherence.compact_kn import CompactKneserNeyLM

        return CompactKneserNeyLM.load(path)
    from cipher_test.coherence.kneser_ney import KneserNeyLM

    return KneserNeyLM.load(path)
