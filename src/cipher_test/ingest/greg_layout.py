"""Column-aware reading of the Berger & Massai (Greg) paratext PDFs (PROTOCOL step 1b).

The PDFs are set in two columns. Each column holds a sequence of *entries*: a work header
("Greg 116, Cornelia ..., Thomas Kyd"; in the collected editions an author banner), an edition
marker ("116AI]", "1604]"), a play marker in the collected editions ("[Croesus]"), or the
transcription of one leaf ("a2] ...", "A1 HT] ...", "RT] ..."). An entry that runs past the foot
of a column continues at the head of the next column or page without a new location. Footnotes
(8 pt and smaller) sit at the foot of each column; their reference digits are superscript spans
inside the body text.

This module turns a PDF into an ordered list of ``Entry`` objects:

* lines are read by position: left column top to bottom, then right column;
* running heads, page numbers and the DOI line are dropped;
* footnote reference digits (superscript spans) are dropped from the text and kept per entry;
* footnotes are kept per page, by number, so an edition's imprint year can be read from them;
* the rule glyph of the transcriptions (a "k" in a symbol font) becomes a line break ``|``;
  after a "C" the same glyph completes a paragraph mark and becomes "¶";
* a location that follows an original line break inside a PDF line ("B. I. | πA1+1] ...")
  starts a new entry;
* layout line breaks inside an entry become spaces; ``|`` (an original line break) is kept.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None

NOTE_MAX_SIZE = 8.5  # footnotes are 8 pt (some 6 pt); body text is 11 pt, headers 12 pt
HEADER_MIN_SIZE = 11.5
TOP_FURNITURE = 0.065  # running head band, as a fraction of page height
FOOT_FURNITURE = 0.915  # page number and DOI band
RULE_FONT_PREFIX = "AdvP4C4E74"  # symbol font whose "k" draws a printed rule

# Entry starts. A leaf location is a signature with a leaf number ("a2", "A3v", "2A1", "22A3v",
# "πA1v", "¶2", "*3"), optionally followed by a part code: TP title page, HT head title, RT
# running title, and others. "RT]" also stands alone. Closing tags such as "p]" or "c]" are not
# locations: a location always has a leaf number.
LOC_RE = re.compile(
    r"^(?P<loc>(?:\d{0,2}[A-Za-z]{1,3}|\d?[π¶χ*†]{1,2}[A-Za-z]?)\d{1,2}(?:\+\d)?[rv]?)"
    r"(?:\s+(?P<part>(?:PART\s+\d\s+)?[A-Z]{2,3}))?\s?\]\s*(?P<rest>.*)$",
    re.S,
)
# A location right after an original line break inside a PDF line.
_INLINE_LOC_RE = re.compile(
    r"(?<=\s)\|\s*(?=(?:\d{0,2}[A-Za-z]{1,3}|\d?[π¶χ*†]{1,2}[A-Za-z]?)\d{1,2}(?:\+\d)?[rv]?"
    r"(?:\s+(?:PART\s+\d\s+)?[A-Z]{2,3})?\s?\]\s)"
)
RT_RE = re.compile(r"^(?P<part>RT|HT)\]\s*(?P<rest>.*)$", re.S)
# Edition markers: "116AI]", "117a]", "1, 2A]", "14.5A]", "101a–102a]", "200 & 201a]",
# "Greg 207a]", "not in Greg]"
# (single-text editions); "1604]", "1616*]",
# "1629*†]", "c. 1570]", "1607 (a)]" (collected editions).
EDITION_RE = re.compile(
    r"^(?P<ed>(?:c\.\s*)?1[5-6]\d\d[*†]*(?:\s*\([^)]{1,12}\))?(?:\s+and\s+\([^)]{1,12}\))?"
    r"|(?:Greg\s+)?\d{1,3}(?:\.\d)?\s?[A-Za-z]{0,4}(?:\s*[,&–-]\s*\d{1,3}(?:\.\d)?[A-Za-z]{0,4})*[*†]*"
    r"|not in Greg)\d?\]\s*(?P<rest>.*)$",
    re.S,
)
OMISSION_RE = re.compile(r"^\[\s*\.\s*\.\s*\.\s*\]\s*$")
PLAY_RE = re.compile(r"^\[(?P<play>[A-Z][^\[\]|]{1,80})\]\s*$")
GREG_HEADER_RE = re.compile(r"^Greg\s+[\dIVXLC]")
AUTHOR_BANNER_RE = re.compile(r"^[A-Z][A-Z'\-]{2,}(?:\s+[A-Z][A-Z'\-]+)*,\s")


@dataclass
class Entry:
    kind: str  # "work", "edition", "play", "leaf", "rt", "omission", "other"
    text: str  # entry text after the location prefix, layout breaks as spaces
    page: int  # 0-based page index where the entry starts
    col: int  # 0 left, 1 right
    loc: str = ""  # leaf location ("a2v") or edition id ("116AI")
    part: str = ""  # TP, HT, RT, ...
    notes: list[tuple[int, int]] = field(default_factory=list)  # (page, footnote number) referenced
    pages: list[int] = field(default_factory=list)  # every page the entry runs over


@dataclass
class Layout:
    entries: list[Entry]
    footnotes: dict[int, dict[int, str]]  # page -> number -> text

    def note_texts(self, entry: Entry) -> list[str]:
        return [self.footnotes.get(p, {}).get(n, "") for p, n in entry.notes]


def _line_text(line: dict) -> tuple[str, list[int], float]:
    """Text of a PDF line without superscript footnote digits; the digits; its main font size.

    The main size is the size that covers most non-space characters of the line.
    """
    parts: list[str] = []
    refs: list[int] = []
    weight: dict[float, int] = {}
    for s in line["spans"]:
        t = s["text"]
        if not t:
            continue
        if s["size"] <= NOTE_MAX_SIZE and t.strip().isdigit() and s.get("flags", 0) & 1:
            refs.append(int(t.strip()))  # superscript reference
            continue
        if s.get("font", "").startswith(RULE_FONT_PREFIX):
            if t.strip() == "k" and parts and parts[-1].endswith("C"):
                # "C" followed by this glyph draws a paragraph mark (¶), not a rule
                parts[-1] = parts[-1][:-1]
                t = "¶ "
            else:
                t = t.replace("k", " | ")
        parts.append(t)
        n = len(t.strip())
        if n:
            sz = round(s["size"], 1)
            weight[sz] = weight.get(sz, 0) + n
    size = max(weight, key=lambda k: weight[k]) if weight else 0.0
    return "".join(parts), refs, size


def _join_layout_lines(lines: list[str]) -> str:
    """Join typeset lines: a space between them, none after a line-final hyphen.

    A line-final hyphen is kept: in these transcriptions it is printed text (as in
    "Base-almayne" or "one-with-another"), not a hyphen added by the typesetter.
    """
    out = ""
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if not out:
            out = ln
        elif out.endswith("-"):
            out += ln
        else:
            out += " " + ln
    return out


def _page_footnotes(note_lines: list[tuple[int, float, str]]) -> dict[int, str]:
    notes: dict[int, str] = {}
    cur: int | None = None
    for _, _, text in sorted(note_lines):
        for piece in text.split("\n"):
            m = re.match(r"^\s*(\d{1,3})\s+(.*)$", piece)
            if m:
                cur = int(m.group(1))
                notes[cur] = m.group(2).strip()
            elif cur is not None:
                notes[cur] = (notes[cur] + " " + piece.strip()).strip()
    return notes


def read_blocks(path: Path) -> tuple[list[dict], dict[int, dict[int, str]]]:
    """Text groups in reading order and footnotes by page.

    A group is a run of lines from one PyMuPDF block, in one column and one size class
    ("head" for 12 pt headers, "body"); each has page, col, y, cls, lines and refs.
    """
    if fitz is None:
        raise RuntimeError("PyMuPDF is required to ingest Greg PDFs")
    doc = fitz.open(str(path))
    groups_all: list[dict] = []
    footnotes: dict[int, dict[int, str]] = {}
    for pno, page in enumerate(doc):
        H = page.rect.height
        mid = page.rect.width / 2
        groups: list[dict] = []
        note_lines: list[tuple[int, float, str]] = []
        for b in page.get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                x0, y0, x1, y1 = line["bbox"]
                text, refs, size = _line_text(line)
                if not text.strip() and not refs:
                    continue
                if y1 < TOP_FURNITURE * H or y0 > FOOT_FURNITURE * H:
                    continue  # running head, page number, DOI line
                col = 0 if x0 < mid else 1
                if size and size <= NOTE_MAX_SIZE:
                    note_lines.append((col, y0, text))
                    continue
                cls = "head" if size >= HEADER_MIN_SIZE else "body"
                key = (b["number"], col, cls)
                if groups and groups[-1]["key"] == key:
                    g = groups[-1]
                else:
                    g = {"key": key, "page": pno, "col": col, "y": y0, "cls": cls, "lines": [], "refs": []}
                    groups.append(g)
                g["y"] = min(g["y"], y0)
                g["lines"].append(text)
                g["refs"].extend((pno, r) for r in refs)
        footnotes[pno] = _page_footnotes(note_lines)
        groups_all.extend(sorted(groups, key=lambda g: (g["col"], g["y"])))
    return groups_all, footnotes


def _split_entry_starts(lines: list[str], play_markers: bool) -> list[list[str]]:
    """Split a group's lines where a new entry starts mid-group (PyMuPDF may merge entries)."""
    split: list[str] = []
    for ln in lines:
        split.extend(_INLINE_LOC_RE.split(ln))
    lines = split
    out: list[list[str]] = [[]]
    for i, ln in enumerate(lines):
        s = ln.strip()
        starts = i > 0 and (
            LOC_RE.match(s)
            or RT_RE.match(s)
            or OMISSION_RE.match(s)
            or (play_markers and PLAY_RE.match(s))
            or EDITION_RE.match(s)
        )
        if starts and out[-1]:
            out.append([])
        out[-1].append(ln)
    return [x for x in out if x]


def _is_header(text: str, collected: bool) -> bool:
    return bool(GREG_HEADER_RE.match(text) or (collected and AUTHOR_BANNER_RE.match(text)))


def read_layout(path: Path) -> Layout:
    """Entries of a Greg PDF in reading order.

    Play markers ("[Croesus]") are read only in the collected editions, which have author
    banners instead of "Greg N," headers; elsewhere a bracketed line is a description.
    """
    groups, footnotes = read_blocks(path)
    heads = [_join_layout_lines(g["lines"]) for g in groups if g["cls"] == "head"]
    play_markers = any(AUTHOR_BANNER_RE.match(h) for h in heads) and not any(GREG_HEADER_RE.match(h) for h in heads)
    entries: list[Entry] = []

    def add(kind: str, text: str, g: dict, refs: list, loc: str = "", part: str = "") -> None:
        entries.append(Entry(kind, text, g["page"], g["col"], loc=loc, part=part, notes=list(refs), pages=[g["page"]]))

    for g in groups:
        chunks = [g["lines"]] if g["cls"] == "head" else _split_entry_starts(g["lines"], play_markers)
        for chunk in chunks:
            text = _join_layout_lines(chunk)
            if not text.strip(" |"):
                continue
            refs = g["refs"]
            g = dict(g, refs=[])  # references go to the first entry of the group
            if g["cls"] == "head" and _is_header(text, play_markers):
                if entries and entries[-1].kind == "work" and entries[-1].page == g["page"] and not entries[-1].text.endswith("."):
                    entries[-1].text = _join_layout_lines([entries[-1].text, text])  # wrapped header
                    entries[-1].notes.extend(refs)
                else:
                    add("work", text, g, refs)
                continue
            m = LOC_RE.match(text)
            if m:
                part = (m.group("part") or "").split()[-1:] and (m.group("part") or "").split()[-1]
                add("rt" if part == "RT" else "leaf", m.group("rest"), g, refs, loc=m.group("loc"), part=part)
                continue
            m = RT_RE.match(text)
            if m:
                add("rt", m.group("rest"), g, refs, part=m.group("part"))
                continue
            if OMISSION_RE.match(text):
                add("omission", "", g, refs)
                continue
            m = PLAY_RE.match(text) if play_markers else None
            if m:
                add("play", m.group("play").strip(), g, refs)
                continue
            m = EDITION_RE.match(text)
            if m:
                ed = re.sub(r"^Greg\s+|\s+", "", m.group("ed"))
                add("edition", m.group("rest"), g, refs, loc=ed)
                continue
            if entries and entries[-1].kind in ("leaf", "rt", "edition", "other"):
                # Continuation of the previous entry at the head of a new column or page.
                prev = entries[-1]
                prev.text = _join_layout_lines([prev.text, text])
                prev.notes.extend(refs)
                if g["page"] not in prev.pages:
                    prev.pages.append(g["page"])
                continue
            add("other", text, g, refs)
    return Layout(entries, footnotes)
