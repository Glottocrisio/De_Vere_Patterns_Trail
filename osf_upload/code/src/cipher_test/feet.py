"""O1 variant: count metrical feet (pairs of syllables) instead of words.

Syllables come from a rule-based syllabifier for Early Modern English spelling.
``syllabify`` splits a word into syllable chunks, and ``count_syllables`` is the
number of chunks, so counting and foot-building always agree.

The rules are general and apply to every text, target or control alike (PROTOCOL O6):

1. Hyphens and apostrophes split a word into parts, counted separately
   (``ore-snow'd`` -> ore + snow + d). A part with no vowel adds no syllable, and
   neither does consonants + ``e`` after an apostrophe (``confin'de``).
2. Letter values. A word-initial ``v`` before a consonant is the vowel u
   (``vnder``, ``vp``). A ``u`` before a vowel is the consonant v when a vowel precedes
   it (``euer``, ``Grauer``, ``hauing``) or when vowel + l/r precedes it (``selues``,
   ``carue``, ``seruing``; known casualty: ``value``). An initial ``vv`` is w. A
   word-initial ``y`` before a vowel is a consonant (``yet``, ``you``).
3. Silent final ``e``: the last group is a lone ``e`` closing the word, and the word
   has another vowel group. Exceptions: ``-ee``, ``-ie``, ``-ye``, and a ``-le``
   after a consonant (``gentle``, ``table``; but ``pale`` and ``waile`` lose the e).
4. Silent ``e`` in a final ``-es`` unless a sibilant precedes it
   (``streames`` 1, ``roses`` 2, ``places`` 2).
5. Suffix boundary: a stem ending in consonant + ``e`` followed by a suffix in
   ``SUFFIXES`` is counted as stem + suffix (``make|lesse``, ``darke|ly``).
6. Compound boundary: a word that splits into two lexicon words, the first ending in
   consonant + ``e`` (at least 3 letters) and the second of at least 4 letters, is
   counted as two words
   (``shake|speare``, ``some|thing``, ``there|fore``). The lexicon is frozen in
   ``config/emode_lexicon.txt`` (``cipher_test.lexicon``).

Chunk boundaries fall before a single consonant between nuclei (V|CV) and after the
first consonant of a cluster (VC|CV). Digraphs (th, ch, sh, ph, wh, gh, ck) count as
one consonant. Validation on verse of known meter (iambic pentameter) is in
``tests/test_feet.py`` and reported in PROTOCOL.md (O6).
"""

from __future__ import annotations

import re
from functools import lru_cache

from cipher_test.config import ROOT
from cipher_test.lexicon import load_lexicon
from cipher_test.schema import TextRecord

VOWEL_LETTERS = set("aeiouyæœáàâäéèêëíìîïóòôöúùûü")
SIBILANT_BEFORE_ES = ("s", "z", "x", "c", "g", "ch", "sh")
DIGRAPHS = ("th", "ch", "sh", "ph", "wh", "gh", "ck")
SUFFIXES = (
    "lesse", "less", "les", "nesse", "ness", "nes", "ly", "lie", "ment", "full", "ful",
    "some", "wise", "wards", "ward", "like", "hood", "ship", "fore",
)
LEXICON_PATH = ROOT / "config" / "emode_lexicon.txt"

_WORD_RE = re.compile(r"[A-Za-zſ]+(?:['’-][A-Za-zſ]+)*")


@lru_cache(maxsize=1)
def _lexicon() -> frozenset[str]:
    return load_lexicon(LEXICON_PATH)


def _vowel_mask(w: str) -> list[bool]:
    """Vowel/consonant value of each letter of a lower-case part (rule 2)."""
    n = len(w)
    mask = [ch in VOWEL_LETTERS for ch in w]
    for i, ch in enumerate(w):
        if ch == "v" and i == 0 and n > 1 and w[1] not in VOWEL_LETTERS and w[1] != "v":
            mask[i] = True  # vnder, vp, vs
        elif ch == "u" and 0 < i < n - 1 and w[i + 1] in VOWEL_LETTERS and (
            (mask[i - 1] and w[i - 1] in "aeio")  # euer, Grauer, hauing
            or (i >= 2 and w[i - 1] in "lr" and mask[i - 2])  # selues, carue, seruing
        ):
            mask[i] = False
        elif ch == "y" and i == 0 and n > 1 and w[1] in VOWEL_LETTERS:
            mask[i] = False  # yet, you
    return mask


def _groups(mask: list[bool]) -> list[tuple[int, int]]:
    """Maximal vowel runs as (start, end) index pairs, end exclusive."""
    out: list[tuple[int, int]] = []
    i = 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j < len(mask) and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def _silent_final(w: str, groups: list[tuple[int, int]]) -> bool:
    """True if the last vowel group is a silent e (rules 3 and 4)."""
    if len(groups) < 2:
        return False
    s, e = groups[-1]
    if w[s:e] != "e":
        return False
    if e == len(w):  # word ends in a lone e
        before = w[:s]
        if before.endswith(("e", "i", "y")):
            return False
        if before.endswith("l") and len(before) >= 2 and before[-2] not in VOWEL_LETTERS:
            return False  # gentle, table
        return True
    if w[e:] == "s":  # -es
        return not w[:s].endswith(SIBILANT_BEFORE_ES)
    return False


def _consonant_units(w: str, a: int, b: int) -> list[tuple[int, int]]:
    """Split w[a:b] into consonant units, keeping digraphs together."""
    units: list[tuple[int, int]] = []
    i = a
    while i < b:
        if i + 1 < b and w[i : i + 2] in DIGRAPHS:
            units.append((i, i + 2))
            i += 2
        else:
            units.append((i, i + 1))
            i += 1
    return units


def _chunk_simple(w: str) -> list[str]:
    """Syllabify a part with no suffix or compound boundary."""
    if not w:
        return []
    low = w.lower()
    mask = _vowel_mask(low)
    groups = _groups(mask)
    nuclei = groups[:-1] if _silent_final(low, groups) else groups
    if len(nuclei) <= 1:
        return [w]
    cuts: list[int] = []
    for (_, e1), (s2, _) in zip(nuclei, nuclei[1:]):
        units = _consonant_units(low, e1, s2)
        if not units:
            cuts.append(s2)
        elif len(units) == 1:
            cuts.append(units[0][0])
        else:
            cuts.append(units[1][0])
    chunks: list[str] = []
    prev = 0
    for c in cuts:
        chunks.append(w[prev:c])
        prev = c
    chunks.append(w[prev:])
    return [c for c in chunks if c]


def _stem_ends_magic_e(stem: str) -> bool:
    low = stem.lower()
    if len(low) < 3 or not low.endswith("e"):
        return False
    mask = _vowel_mask(low)
    return not mask[-2] and any(mask[:-1])  # louely: the u before the e is a v


def _syllabify_part(part: str) -> list[str]:
    low = part.lower().replace("ſ", "s")
    if not any(ch in VOWEL_LETTERS for ch in low):
        return []
    if low.startswith("vv"):
        return _syllabify_part("w" + part[2:]) if len(part) > 2 else [part]
    # rule 5: stem + suffix
    for suf in SUFFIXES:
        if low.endswith(suf) and len(low) > len(suf):
            stem = part[: -len(suf)]
            if _stem_ends_magic_e(stem):
                return _chunk_simple(stem) + _chunk_simple(part[-len(suf) :])
    # rule 6: compound of two lexicon words, first ending in consonant + e
    lex = _lexicon()
    if lex and len(low) >= 7:
        for i in range(3, len(low) - 3):  # right element >= 4 letters (avoids fragments like "nly")
            left, right = low[:i], low[i:]
            if _stem_ends_magic_e(left) and left in lex and right in lex:
                return _chunk_simple(part[:i]) + _chunk_simple(part[i:])
    return _chunk_simple(part)


def _part_chunks(word: str) -> list[list[str]]:
    """Syllable chunks of each hyphen/apostrophe part of a word (rule 1), parts with no syllable left out."""
    parts: list[list[str]] = []
    pieces = re.split(r"(['’-])", word)
    for k in range(0, len(pieces), 2):
        part = pieces[k]
        after_apostrophe = k > 0 and pieces[k - 1] in "'’"
        if after_apostrophe and re.fullmatch(r"[^aeiouyAEIOUY]+[eE]", part):
            continue  # confin'de, vow'de: the written e is silent
        chunks = _syllabify_part(part)
        if chunks:
            parts.append(chunks)
    return parts


def syllabify(word: str) -> list[str]:
    """Split a word into syllable chunks (rules 1-6). Always returns >= 1 chunk."""
    chunks = [c for part in _part_chunks(word) for c in part]
    return chunks or [word]


def count_syllables(word: str) -> int:
    w = re.sub(r"[^A-Za-zſ'’-]", "", word)
    if not re.search(r"[A-Za-zſ]", w):
        return 0
    return len(syllabify(w))


def line_syllables(line: str) -> list[str]:
    out: list[str] = []
    for w in _WORD_RE.findall(line):
        out.extend(syllabify(w))
    return out


# A foot is written as its syllable chunks. A chunk that is a piece of a longer word carries
# SYL_JOIN on the side where the word goes on, and two pieces of one word inside a foot are
# joined by it: "Wherein the Grauer had" -> "Whe·rein", "the Gra·", "·uer had". The LM sees
# the chunks without the mark (foot_chunks), so scores do not depend on it; the mark only
# says which chunks are whole words (foot_pieces), which the matched null draws use.
SYL_JOIN = "·"


def _marked_syllables(line: str) -> list[str]:
    out: list[str] = []
    for w in _WORD_RE.findall(line):
        for part in _part_chunks(w) or [[w]]:
            last = len(part) - 1
            for i, c in enumerate(part):
                out.append((SYL_JOIN if i > 0 else "") + c + (SYL_JOIN if i < last else ""))
    return out


def line_feet(line: str) -> list[str]:
    """Pair consecutive syllables of a line into feet (a trailing odd syllable stands alone)."""
    syl = _marked_syllables(line)
    feet: list[str] = []
    for i in range(0, len(syl), 2):
        pair = syl[i : i + 2]
        if len(pair) == 2 and pair[0].endswith(SYL_JOIN) and pair[1].startswith(SYL_JOIN):
            feet.append(pair[0] + pair[1][1:])  # "lo·" + "·uing" -> "lo·uing"
        else:
            feet.append(" ".join(pair))
    return feet


def foot_chunks(foot: str) -> list[str]:
    """The syllable chunks of a foot as the LM scores them: "lo·uing" -> ["lo", "uing"]."""
    return foot.replace(SYL_JOIN, " ").split()


def foot_pieces(foot: str) -> int:
    """How many chunks of a foot are pieces of a longer word: 0 ("his wit"), 1 ("·uer had") or 2."""
    return sum(len(foot_chunks(el)) for el in foot.split() if SYL_JOIN in el)


def record_feet(rec: TextRecord) -> list[str]:
    feet: list[str] = []
    for ln in rec.all_lines():
        feet.extend(line_feet(ln.text))
    return feet
