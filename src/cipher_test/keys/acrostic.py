from __future__ import annotations

from cipher_test.schema import TextRecord


def _first_letter(line: str) -> str | None:
    for ch in line:
        if ch.isalpha():
            return ch.lower()
    return None


def line_initial_acrostic(rec: TextRecord, j: int) -> str:
    letters: list[str] = []
    for ln in rec.all_lines()[:j]:
        ch = _first_letter(ln.text)
        if ch:
            letters.append(ch)
    return "".join(letters)


def match_number_word(acrostic: str, lexicon: dict[int, list[str]]) -> list[int]:
    """Forward-only match of an acrostic against the frozen number lexicon."""
    a = acrostic.lower()
    if len(a) < 2:
        return []
    hits: list[int] = []
    for value, forms in lexicon.items():
        for form in forms:
            if a == form or form.startswith(a) or a.startswith(form):
                if value not in hits:
                    hits.append(value)
                break
    return hits


def indent_subset_acrostic(rec: TextRecord, j: int, indented: bool) -> str:
    """Acrostic of the first ``j`` lines at one indentation level (F7).

    ``indented=False`` reads only flush (outdented) lines, ``True`` only indented ones.
    Requires recorded indentation (``rec.indent_known()``).
    """
    letters: list[str] = []
    for ln in rec.all_lines():
        if ln.indent is None or (ln.indent > 0) != indented:
            continue
        ch = _first_letter(ln.text)
        if ch:
            letters.append(ch)
        if len(letters) == j:
            break
    return "".join(letters)
