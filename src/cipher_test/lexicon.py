"""Frozen Early Modern English word list used by the syllabifier (``feet.py``).

The syllabifier uses the list only to spot compounds whose first element ends in a
silent ``e`` (``shake|speare``, ``some|thing``, ``there|fore``). It is built once from
EEBO-TCP XML and written to ``config/emode_lexicon.txt``, which is frozen with the
analysis plan. It never draws on files that contain a target text or the syllable
validation sets (see ``EXCLUDE``).
"""

from __future__ import annotations

import collections
import hashlib
import re
from pathlib import Path

# TCP ids that must never feed the lexicon:
#   A11954 First Folio 1623 (contains target T2)
#   A12043 Sonnets 1609 (contains target T1; syllable validation set 1)
#   A12044 Sonnets 1609, a second TCP transcription (same text)
#   A19816 Daniel, Delia (syllable validation set 2)
#   A20824 Drayton, Ideas Mirrour (syllable validation set 2)
EXCLUDE = frozenset({"A11954", "A12043", "A12044", "A19816", "A20824"})

MIN_COUNT = 3
MIN_LEN = 3


def _normalize(word: str) -> str:
    return word.lower().replace("ſ", "s")


def build_lexicon(
    tcp_dir: Path,
    dest: Path,
    min_count: int = MIN_COUNT,
    min_len: int = MIN_LEN,
    exclude: frozenset[str] = EXCLUDE,
) -> tuple[Path, int]:
    """Write every word type with count >= min_count and length >= min_len."""
    from lxml import etree

    counts: collections.Counter[str] = collections.Counter()
    used: list[str] = []
    for f in sorted(Path(tcp_dir).glob("*.xml")):
        if f.stem in exclude:
            continue
        used.append(f.stem)
        text = " ".join(etree.parse(str(f)).getroot().itertext())
        counts.update(_normalize(w) for w in re.findall(r"[A-Za-zſ]+", text))
    words = sorted(w for w, c in counts.items() if c >= min_count and len(w) >= min_len)
    body = "\n".join(words) + "\n"
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    header = (
        "# Early Modern English word list for compound detection in feet.py.\n"
        f"# Built by cipher_test.lexicon.build_lexicon from {len(used)} EEBO-TCP files: {' '.join(used)}\n"
        f"# Excluded (targets / validation): {' '.join(sorted(exclude))}\n"
        f"# min_count={min_count} min_len={min_len} types={len(words)} sha256(body)={digest}\n"
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(header + body, encoding="utf-8")
    return dest, len(words)


def load_lexicon(path: Path) -> frozenset[str]:
    if not path.exists():
        return frozenset()
    return frozenset(
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    )
