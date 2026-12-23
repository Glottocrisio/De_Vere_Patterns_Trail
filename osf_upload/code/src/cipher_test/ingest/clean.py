from __future__ import annotations

import re
import unicodedata

LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬀ": "ff",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
}


def fold_ligatures(text: str) -> str:
    for a, b in LIGATURES.items():
        text = text.replace(a, b)
    return text


def expand_macrons(text: str) -> str:
    # nasal bar commonly stands for n/m; keep as n (period convention)
    return (
        text.replace("¯", "n")
        .replace("˜", "n")
        .replace("\u0304", "n")
        .replace("\u0303", "n")
    )


EDITORIAL_TAG_RE = re.compile(
    r"\[(?:ct|c|s|i|p|fr|mn|cw|ornament|device[^\]]*|woodcut[^\]]*|"
    r"rows of ornaments|row of ornaments|two columns[^\]]*|"
    r"within[^\]]*)\]",
    re.IGNORECASE,
)
BRACKET_TAIL_RE = re.compile(r"\[[^\]]*\]")
CATCHWORD_RE = re.compile(r"\[cw\]\s*\S+", re.IGNORECASE)
SIG_MARK_RE = re.compile(r"\b[A-Z][a-z]{0,3}\.?[ivx]+\.?\b")
FOOTNOTE_NUM_RE = re.compile(r"(?<=[A-Za-z.,;:])\d{1,2}\b")


def join_endline_hyphens(text: str) -> str:
    # Greg uses '-' or '=' at line-end for continuation
    text = re.sub(r"([A-Za-z])[=\-]\s*\n\s*([A-Za-z])", r"\1\2", text)
    text = re.sub(r"([A-Za-z])[=\-]\s+([a-z])", r"\1\2", text)
    return text


# Private-use character marking an indented line. Berger & Massai mark an indented line with a
# bare "[i]" at its start (e.g. lines 2, 4, 6, 8, 10 of "To the Reader"); "[i ... i]" spans are
# a different mark and are not treated as indentation.
INDENT_MARK = "\ue000"  # private-use character
_BARE_INDENT_RE = re.compile(r"(^|\|)\s*\[i\](?=\s)")


def strip_greg_markup(text: str, keep_indent: bool = False) -> str:
    """Strip Greg/Berger-Massai editorial markup. Lines become newline-separated.

    With ``keep_indent`` an indented line (bare ``[i]`` at its start) begins with
    ``INDENT_MARK``. Callers that keep it must remove it (``parse_plaintext_body`` does).
    """
    text = fold_ligatures(text)
    if keep_indent:
        text = _BARE_INDENT_RE.sub(lambda m: m.group(1) + " " + INDENT_MARK, text)
    text = text.replace("Ck", " ")
    text = CATCHWORD_RE.sub(" ", text)
    text = EDITORIAL_TAG_RE.sub(" ", text)
    # leftover editorial notes in brackets (not original punctuation)
    text = BRACKET_TAIL_RE.sub(" ", text)
    # stanza / verse-group markers become blank lines (group breaks)
    text = re.sub(r"\[s\]", "\n\n", text, flags=re.I)
    text = text.replace("|", "\n")
    text = expand_macrons(text)
    text = text.replace("^", "")
    # drop isolated k used as Greg delimiter in some transcriptions
    text = re.sub(r"\s+k\s+", " ", text)
    text = join_endline_hyphens(text)
    lines = []
    blank = False
    for ln in text.split("\n"):
        ln = FOOTNOTE_NUM_RE.sub("", ln)
        ln = re.sub(r"[ \t]+", " ", ln).strip(" []")
        if not ln:
            if lines and not blank:
                lines.append("")
                blank = True
            continue
        blank = False
        lines.append(ln)
    return "\n".join(lines).strip()


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)
