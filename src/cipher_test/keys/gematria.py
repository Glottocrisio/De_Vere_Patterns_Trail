from __future__ import annotations

import re
import unicodedata

# 24-letter English alphabet: I=J, U=V. W is kept (W=21).
_ALPH24 = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
    "I": 9, "J": 9, "K": 10, "L": 11, "M": 12, "N": 13, "O": 14, "P": 15,
    "Q": 16, "R": 17, "S": 18, "T": 19, "U": 20, "V": 20, "W": 21, "X": 22,
    "Y": 23, "Z": 24,
}


_LIGATURES = {"Æ": "AE", "Œ": "OE", "ẞ": "SS"}


def _letters(text: str) -> str:
    """Latin letters A-Z only: accents dropped (É -> E), ligatures split, ſ -> S.

    Letters outside the Latin alphabet (a Greek Φ in a signature, say) have no value in
    either alphabet and are not counted.
    """
    upper = "".join(_LIGATURES.get(ch, ch) for ch in text.upper())
    folded = unicodedata.normalize("NFKD", upper)
    return "".join(ch for ch in folded if "A" <= ch <= "Z")


def letter_count(text: str) -> int:
    return len(_letters(text))


def gematria(text: str, alphabet: int = 24) -> int:
    letters = _letters(text)
    if alphabet == 26:
        return sum(ord(ch) - 64 for ch in letters)
    if alphabet != 24:
        raise ValueError(f"unsupported alphabet {alphabet}")
    return sum(_ALPH24[ch] for ch in letters)


def initials_from_signature(signature: str) -> list[str]:
    """Extract single initials from a printed signature such as 'B.I.' or 'T.T.'."""
    letters = re.findall(r"[A-Za-z]+", signature)
    out: list[str] = []
    for tok in letters:
        if tok.lower() in {"mr", "mrs", "ms", "dr", "st"}:
            continue
        if len(tok) == 1:
            out.append(tok.upper())
        elif tok.isupper() and 2 <= len(tok) <= 3:
            out.extend(list(tok))
    return out
