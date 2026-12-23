"""Extract paratexts from Greg's Bibliography PDFs (Datasets 8.1.1 and 8.2.1), PROTOCOL step 1b.

The PDFs are read column by column (``greg_layout``). A paratext starts at a heading that
``HEADING_RULES`` classify and runs over the following leaves while the text continues:

* the previous leaf ends with a catchword and the next leaf starts with that word, possibly after
  a running head ("The Epistle.") that is dropped; or
* without a catchword, the next leaf in signature order starts with plain text or with a repeat
  of the paratext's running head.

A paratext found only through a running head ("[c] The Epistle." on a2v) is joined to the leaf
before it when that leaf's catchword leads into it, so it starts at its real heading (a2).
A paratext ends at the next heading, at an end mark (FINIS, a prologue, a list of actors, ...),
at an omission "[ . . . ]", at a title page, head title or running title, or where the next leaf
does not continue it. Signature marks and catchwords at the foot of a leaf are removed.

Records carry ``extra["complete"]``: False when the transcription omits part of the paratext
(an omission inside it) or the paratext breaks off where its catchword leads to a leaf that is
not transcribed. Incomplete records and the First Folio (a target volume, like TCP A11954) are
kept for reference but are not controls (``extra["excluded"]``, ``select_candidates``).

The flat-text helpers at the top of this module (``extract_pdf_text`` and the regexes) are the
old line-based reader, kept for the side analyses that import them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from cipher_test.ingest.clean import INDENT_MARK, expand_macrons, fold_ligatures, nfc
from cipher_test.ingest.greg_layout import Entry, Layout, read_layout
from cipher_test.ingest.plaintext import parse_plaintext_body
from cipher_test.schema import TextRecord

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None

DOI_RE = re.compile(r"https://doi\.org/\S+")
PUBLISHED_RE = re.compile(r"Published online by Cambridge University Press")
GREG_ALONE_RE = re.compile(r"^Greg\s+[\d,&\s]+$")
YEAR_HEADER_RE = re.compile(r"^(1[5-6]\d{2})(?:\s*\([^)]+\))?(?:\s+and\s+\([^)]+\))?\]")
WORK_HEADER_RE = re.compile(
    r"^Greg\s+([\d,&\s]+),\s+(.+)$",
)
AUTHOR_HEADER_RE = re.compile(r"^[A-Z][A-Z\s,'\.\-\[\]]{3,}$")
LOCATION_RE = re.compile(
    r"^([A-Za-zπ¶\*0-9][A-Za-z0-9\*¶π\-]{0,8}\d*[rv]?)\s*\]\s*(.*)$"
)
YEAR_IN_TEXT_RE = re.compile(r"\b(15\d{2}|16[0-3]\d)\b")
STC_LINE_RE = re.compile(r"\bSTC\b", re.I)
IMPRINT_YEAR_RE = re.compile(r",\s*(15\d{2}|16[0-3]\d)\s*;")


def imprint_year(line: str) -> int | None:
    years = [int(y) for y in YEAR_IN_TEXT_RE.findall(line)]
    years = [y for y in years if 1470 <= y <= 1640]
    if not years:
        return None
    m = IMPRINT_YEAR_RE.search(line)
    if m:
        return int(m.group(1))
    if STC_LINE_RE.search(line):
        before = [int(y) for y in YEAR_IN_TEXT_RE.findall(line[: line.upper().find("STC") + 1 or len(line)])]
        before = [y for y in before if 1470 <= y <= 1640]
        if before:
            return before[-1]
        return years[0]
    return None

HEADING_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("to_the_reader", re.compile(r"to the readers?", re.I)),
    ("to_the_reader", re.compile(r"ad lectorem", re.I)),
    ("dedication", re.compile(r"the epistle", re.I)),
    ("dedication", re.compile(r"epistle dedicat", re.I)),
    ("dedication", re.compile(r"^to the (right|most|honou?rable|worshipf|noble|sacred|high)", re.I)),
    ("dedication", re.compile(r"dedicat", re.I)),
    ("commendatory_verse", re.compile(r"to the author", re.I)),
    ("commendatory_verse", re.compile(r"in (praise|commendation) of", re.I)),
    ("commendatory_verse", re.compile(r"^upon the", re.I)),
    ("commendatory_verse", re.compile(r"^to (my|his) (worthy|honou?red|loving|ingenious|learned)", re.I)),
    ("prefatory_verse", re.compile(r"the preface", re.I)),
    ("prefatory_verse", re.compile(r"^to the (worthy|ingenious|learned|cunning)", re.I)),
]


def extract_pdf_text(path: Path) -> str:
    """Flat text of a PDF, page by page (old reader; no column order)."""
    if fitz is None:
        raise RuntimeError("PyMuPDF is required to ingest Greg PDFs")
    doc = fitz.open(path)
    parts: list[str] = []
    for page in doc:
        parts.append(page.get_text() or "")
    return "\n".join(parts)


def _strip_page_furniture(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.splitlines():
        ln = nfc(raw).strip()
        if not ln:
            continue
        if DOI_RE.search(ln) or PUBLISHED_RE.search(ln):
            continue
        if ln.isdigit() and len(ln) <= 4:
            continue
        if GREG_ALONE_RE.match(ln):
            continue
        lines.append(ln)
    return lines


def _classify_heading(text: str) -> str | None:
    t = re.sub(r"\s+", " ", text).strip(" .:")
    for genre, pat in HEADING_RULES:
        if pat.search(t):
            return genre
    return None


def _parse_work_header(line: str) -> tuple[str, str] | None:
    m = WORK_HEADER_RE.match(line)
    if not m:
        return None
    rest = m.group(2).strip()
    # "Title, Author" — author is last comma segment if it looks like a name
    if "," in rest:
        title, author = rest.rsplit(",", 1)
        return title.strip(), author.strip()
    return rest, ""


def _year_lookups(lines: list[str]) -> tuple[list[int | None], list[int | None]]:
    n = len(lines)
    at: list[int | None] = [None] * n
    for i, ln in enumerate(lines):
        ym = YEAR_HEADER_RE.match(ln)
        if ym:
            at[i] = int(ym.group(1))
            continue
        if STC_LINE_RE.search(ln):
            iy = imprint_year(ln)
            if iy is not None:
                at[i] = iy
    nxt: list[int | None] = [None] * n
    cur = None
    for i in range(n - 1, -1, -1):
        if at[i] is not None:
            cur = at[i]
        nxt[i] = cur
    prv: list[int | None] = [None] * n
    cur = None
    for i in range(n):
        if at[i] is not None:
            cur = at[i]
        prv[i] = cur
    return nxt, prv


# ---------------------------------------------------------------------------------------------
# Markup of the transcriptions
# ---------------------------------------------------------------------------------------------

# Span tags: "[c ... c]" centred, "[ct ... ct]" centred title, "[s ... s]" stanza, "[p ... p]"
# paragraph, "[i ... i]", "[fr ... fr]" flush right, "[td ... td]" / "[tu ... tu]" turned-down
# and turned-up line ends. "[mn ... mn]" marginal notes are dropped with their text.
_SPAN_TAGS = "ct|c|s|p|i|fr|td|tu"
_OPEN_RE = re.compile(rf"\[(?:{_SPAN_TAGS})(?=\s)")
_CLOSE_RE = re.compile(rf"(?<![^\s|])(?:{_SPAN_TAGS}|mn)\]")
_MARGINAL_RE = re.compile(r"\[mn\s.*?\smn\]|\[mn\]", re.S)
_CATCHWORD_RE = re.compile(r"\[cw\][^|]*")
OMISSION_ANY_RE = re.compile(r"\[\s*\.\s*\.\s*\.\s*\]")
_BARE_INDENT_RE = re.compile(r"(^|\|)\s*\[i\](?=\s|\||$)")
_GLUED_RE = re.compile(r"(?<=[A-Za-zſ])\[([A-Za-zſ]{1,4})\]|\[([A-Za-zſ]{1,4})\](?=[A-Za-zſ])")
_BARE_TAG_RE = re.compile(r"\[(?:ct|c|s|p|i|fr|td|tu|e)\]")
_DESCRIPTION_RE = re.compile(r"\[[^\[\]]*\]")
_GROUP_BREAK = "\ue001"
# A paragraph mark: "¶", or a black-letter "C" standing alone at the start of a line.
_PARA_MARK_RE = re.compile(r"^(?:¶|C(?=\s|$))\s*")


def clean_greg_text(text: str) -> str:
    """Plain text of a transcription: lines separated by newlines, a blank line between groups.

    An indented line (bare "[i]" at its start) begins with ``INDENT_MARK``; a stanza or paragraph
    tag ("[s]", "[s ...", "[p ...") starts a new group. Editorial descriptions in brackets
    ("[ornament]", "[device 19]"), marginal notes, catchwords and omission marks are removed;
    letters supplied in brackets inside a word ("knele[th]") are kept.
    """
    t = fold_ligatures(nfc(text))
    t = _MARGINAL_RE.sub(" ", t)
    t = _CATCHWORD_RE.sub(" ", t)
    t = OMISSION_ANY_RE.sub(" ", t)
    t = _BARE_INDENT_RE.sub(lambda m: m.group(1) + " " + INDENT_MARK, t)
    t = re.sub(r"\[s\]|\[(?:s|p)(?=\s)", f" | {_GROUP_BREAK} | ", t)
    t = _OPEN_RE.sub(" ", t)
    t = _CLOSE_RE.sub(" ", t)
    t = _GLUED_RE.sub(lambda m: m.group(1) or m.group(2), t)
    t = _BARE_TAG_RE.sub(" ", t)
    prev = None
    while prev != t:
        prev = t
        t = _DESCRIPTION_RE.sub(" ", t)
    t = t.replace("[", " ").replace("]", " ")
    t = re.sub(r"\bCk\b", " ", t)
    t = t.replace("^", "")
    t = expand_macrons(t)
    t = re.sub(r"(?<=[a-zſ])\d{1,2}\b", "", t)  # a footnote digit glued to a word ("true5")
    out: list[str] = []
    for piece in t.split("|"):
        ln = re.sub(r"[ \t]+", " ", piece).strip()
        if ln == _GROUP_BREAK:
            if out and out[-1] != "":
                out.append("")
            continue
        ln = ln.replace(_GROUP_BREAK, " ").strip()
        if not ln or ln.replace(INDENT_MARK, "").strip() in ("", "C", "¶"):
            continue  # empty, or a paragraph mark alone
        # a word hyphenated at the end of an original line ("No= | ble") is joined
        if out and out[-1] and re.search(r"[A-Za-zſ][=\-]$", out[-1]) and re.match(r"[A-Za-zſ]", ln):
            out[-1] = out[-1][:-1] + ln
            continue
        out.append(ln)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)


def _plain(raw_lines: list[str]) -> str:
    """One-line plain text of a few raw lines (for headings and comparisons)."""
    return " ".join(clean_greg_text(" | ".join(raw_lines)).replace(INDENT_MARK, " ").split())


# Signature marks printed at the foot of a leaf: "A2", "a.ij.", "Aiii.", "B. iii", "¶2", "*ij".
_SIGMARK_RE = re.compile(r"^(?:\[i\]\s*)?(?:\d?[A-Za-z]{1,2}|[*¶π]{1,4})\.?\s?(?:\d{1,2}[rv]?|[ivxj]{1,5})\.?$")
_SIGMARK_BARE_RE = re.compile(r"^(?:\[i\]\s*)?(?:\d?[A-Z][a-z]?|[a-z]|[*¶π]{1,4})\.?$")
_SIGMARK_TAIL_RE = re.compile(r"\s+(?:\d?[A-Za-z]{1,2}|[*¶π]{1,4})\.?\s?(?:\d{1,2}|[ivxj]{1,5})\.?$")


def _leaf_lines(text: str) -> tuple[list[str], str]:
    """Raw lines of a leaf without the signature mark and catchword at its foot; the catchword."""
    lines = [ln.strip() for ln in text.split("|")]
    lines = [ln for ln in lines if ln]
    cw = ""
    if not lines:
        return lines, cw
    last = lines[-1]
    m = re.search(r"\[cw\]\s*(.*)$", last)
    if m:
        cw = m.group(1).strip()
        before = last[: m.start()].strip()
        if _SIGMARK_RE.match(before) or _SIGMARK_BARE_RE.match(before):
            before = ""
        else:
            before = _SIGMARK_TAIL_RE.sub("", before).strip()
        if before:
            lines[-1] = before
        else:
            lines.pop()
    elif _SIGMARK_RE.match(last):
        lines.pop()
    return lines, cw


def _norm_word(word: str) -> str:
    w = fold_ligatures(word).lower().replace("ſ", "s").replace("v", "u").replace("j", "i")
    return re.sub(r"[^a-z]", "", w)


def _first_word(text: str) -> str:
    for tok in text.split():
        w = _norm_word(tok)
        if w:
            return w
    return ""


def _catchword_matches(cw: str, text: str) -> bool:
    """True when a catchword is the first word of ``text``, allowing for variant spelling
    between catchword and text ("swete" / "sweete", "First" / "Fyrst")."""
    a, b = _first_word(cw), _first_word(text)
    if not a or not b:
        return False
    if cw.rstrip().endswith(("-", "=")) and re.match(r"[a-zſ]", text.lstrip()) and not text.lstrip().startswith(a[:3]):
        return True  # a word split across the page: "na-" as catchword, "ture" on the next page
    n = min(len(a), len(b), 5)
    if a[:n] == b[:n]:
        return True
    return a[0] == b[0] and min(len(a), len(b)) >= 4 and SequenceMatcher(None, a, b).ratio() >= 0.75


@dataclass
class _Unit:
    centred: bool
    start: int  # first raw line
    end: int  # one past the last raw line
    text: str  # plain text
    ornament: bool  # preceded on its line by a description such as "[ornament]"
    omission: bool = False


def _strip_tags(text: str) -> str:
    return re.sub(rf"\[(?:{_SPAN_TAGS})\]|\[(?:{_SPAN_TAGS})(?=\s)|(?<![^\s|])(?:{_SPAN_TAGS})\]", " ", text).strip()


_LEAD_DESC_RE = re.compile(r"^(?:\[(?!(?:c|ct|s|p|i|fr|td|tu|mn|cw)[\s\]])[^\[\]]*\]\s*)+")
_LEAD_OPEN_RE = re.compile(r"^(?:\[(?:s|p|i|fr)(?=\s)\s*)+")
_CENTRED_CLOSE_RE = re.compile(r"(?<![^\s|])(?:c|ct)\]")


def _units(lines: list[str]) -> list[_Unit]:
    """Centred units ("[c] ...", "[c ... c]") and other lines; units with no text are dropped."""
    units: list[_Unit] = []
    i = 0
    while i < len(lines):
        raw = lines[i].strip()
        if OMISSION_ANY_RE.fullmatch(raw.strip(" |")) or OMISSION_ANY_RE.search(raw):
            units.append(_Unit(False, i, i + 1, "", False, omission=True))
            i += 1
            continue
        lead = _LEAD_DESC_RE.sub("", raw)
        ornament = lead != raw
        lead = _LEAD_OPEN_RE.sub("", lead.strip())
        if re.match(r"\[(?:c|ct)\]", lead):
            end = i + 1
            centred = True
        elif re.match(r"\[(?:c|ct)\s", lead):
            # the span runs to its closing tag; without one within 10 lines, one line only
            end = i + 1
            for j in range(i, min(len(lines), i + 10)):
                seg = lead[3:] if j == i else lines[j]
                if _CENTRED_CLOSE_RE.search(seg):
                    end = j + 1
                    break
            centred = True
        else:
            end = i + 1
            centred = False
        text = _plain(lines[i:end])
        if text:
            units.append(_Unit(centred, i, end, text, ornament))
        elif (ornament or _PARA_MARK_RE.fullmatch(_strip_tags(lead))) and i + 1 < len(lines):
            # a description or paragraph mark alone on its line: the next unit opens a section
            lines[i + 1] = "[ornament] " + lines[i + 1]
        i = end
    return units


END_RE = re.compile(
    r"^(?:finis\b|the end\b|explicit\b|(?:the\s+)?(?:prologue|prologve|prologus|epilogue|epilogve|"
    r"epilogus|induction|argument|argvment|actors|actours|persons|speakers|interlocutors?|"
    r"interlocutores|names of|scene|scæne|scæna)\b|dramatis|drammatis|errata|faults escaped|"
    r"enter\b|actus\b|act\s+[1-5ivx]|scena\b|chorus\b|a catalogue|the catalogue)",
    re.I,
)


# Period spellings of the words HEADING_RULES look for ("In prayse of", "To the Reder").
_HEADING_SPELLINGS = [
    (re.compile(r"\bpray[sſ]e", re.I), "praise"),
    (re.compile(r"\bcommendac[iy]on", re.I), "commendation"),
    (re.compile(r"\bread?[ea]rs?\b|\breder", re.I), "reader"),
    (re.compile(r"\bep[iy][sſ]t[eo]ll?e?\b", re.I), "epistle"),
    (re.compile(r"\bded[iy]cat", re.I), "dedicat"),
    (re.compile(r"\bpref[ao][cs]e\b", re.I), "preface"),
]


def _heading_genre(text: str) -> str | None:
    if len(text.split()) > 40:
        return None
    t = _PARA_MARK_RE.sub("", text)[:200].replace("VV", "W").replace("vv", "w").replace("ſ", "s")
    genre = _classify_heading(t)
    if genre is None:
        for pat, repl in _HEADING_SPELLINGS:
            t = pat.sub(repl, t)
        genre = _classify_heading(t)
    return genre


def _is_next_leaf(a: str, b: str) -> bool:
    """True when leaf b follows leaf a in signature order (a2 -> a2v -> a3; a4v -> b1)."""
    ma = re.match(r"^(.*?)(\d{1,2})(v?)$", a)
    mb = re.match(r"^(.*?)(\d{1,2})(v?)$", b)
    if not ma or not mb:
        return False
    pa, na, va = ma.group(1), int(ma.group(2)), ma.group(3)
    pb, nb, vb = mb.group(1), int(mb.group(2)), mb.group(3)
    if not va:
        return pa == pb and na == nb and vb == "v"
    if vb:
        return False
    return (pa == pb and nb == na + 1) or (nb == 1 and pb in _next_gatherings(pa))


def _next_gatherings(prefix: str) -> set[str]:
    """Signatures of the gathering after ``prefix`` ("A" -> "B", "I" -> "K" or "J", "Aa" -> "Bb")."""
    if not prefix or not prefix[-1].isalpha():
        return set()
    last = prefix[-1]
    out: set[str] = set()
    for alphabet in ("ABCDEFGHIKLMNOPQRSTVXYZ", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        a = alphabet if last.isupper() else alphabet.lower()
        i = a.find(last)
        if 0 <= i < len(a) - 1:
            nxt = a[i + 1]
            out.add(prefix[:-1] + nxt)
            if len(prefix) >= 2 and prefix[-2].lower() == last.lower():
                first = nxt.upper() if prefix[-2].isupper() else nxt.lower()
                out.add(prefix[:-2] + first + nxt)
    return out


# The First Folio is a target volume (T2); its paratexts are kept for the transcription check
# but never used as controls, like TCP A11954.
TARGET_EDITIONS = {("SHAKESPEARE", 1623)}


@dataclass
class _Edition:
    key: str  # id stem, e.g. "116AI" or "shakespeare_1623"
    work_title: str
    author: str
    year: int | None
    greg: str  # Greg number(s) of the work or the author banner
    excluded: str = ""


@dataclass
class _Para:
    genre: str
    heading: str
    edition: _Edition
    play: str
    evidence: str = "title_regex"
    leaves: list[Entry] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)  # raw lines of the body
    last_cw: str = ""
    running_head: str = ""
    abridged: bool = False
    ended_by: str = ""
    cw_left: str = ""


def _parse_greg_header(text: str) -> tuple[str, str, str]:
    """(Greg numbers, title, author) of a header such as "Greg 116, Cornelia [...], Thomas Kyd"."""
    m = re.match(r"^Greg\s+([\dIVXLC][\dIVXLC\s,&.]*?)(?:,\s*|\s+(?=[A-Z\[]))(.+)$", text)
    if not m:
        return "", text, ""
    nums, rest = m.group(1).strip(" ,"), m.group(2).strip()
    if "," in rest:
        title, author = rest.rsplit(",", 1)
        return nums, title.strip(), author.strip(" []")
    return nums, rest, ""


def _slug(text: str, n: int = 30) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower())[:n].strip("_")


_LOC_SLUG = {"π": "pi", "¶": "para", "*": "star", "†": "dag", "χ": "chi"}


def _loc_slug(loc: str) -> str:
    return "".join(_LOC_SLUG.get(ch, ch) for ch in loc)


def _years_in(text: str) -> list[int]:
    return [y for y in map(int, YEAR_IN_TEXT_RE.findall(text)) if 1470 <= y <= 1640]


def _edition_years(layout: Layout, collected: bool) -> dict[int, int | None]:
    """Imprint year of each edition entry (by index): footnote, marker year, else title page."""
    E = layout.entries
    years: dict[int, int | None] = {}
    cur: int | None = None
    work: Entry | None = None
    first_leaf = False
    for i, e in enumerate(E):
        if e.kind == "work":
            cur = None
            work = e
        elif e.kind == "edition":
            cur = i
            first_leaf = True
            y = None
            notes = layout.note_texts(e)
            if not notes and work is not None:
                notes = layout.note_texts(work)  # the imprint note sits on the work header
            for note in notes:
                y = imprint_year(note)
                if y is not None:
                    break
            if y is None and collected:
                ys = _years_in(e.loc)
                y = ys[0] if ys else None
            years[i] = y
        elif e.kind == "leaf" and cur is not None:
            if years.get(cur) is None and (e.part == "TP" or first_leaf):
                # imprint date on the title page (the first leaf after the marker, if untagged)
                text = e.text if e.part == "TP" else e.text.split("|")[-1]
                ys = _years_in(text)
                years[cur] = ys[-1] if ys else None
            first_leaf = False
    return years


def parse_greg_layout(layout: Layout, source_name: str, first_page: int = 1) -> list[TextRecord]:
    """Paratext records from the entries of one Greg PDF."""
    E = layout.entries
    collected = any(e.kind == "work" and not e.text.startswith("Greg") for e in E)
    ed_years = _edition_years(layout, collected)
    recs: list[TextRecord] = []
    used_ids: set[str] = set()
    ed_keys: dict[str, int] = {}

    work_title = work_author = greg = ""
    edition: _Edition | None = None
    play = ""
    cur: _Para | None = None
    recent: list[tuple[Entry, list[str], str, list[_Unit]]] = []  # leaves since the last break

    def close(para: _Para | None, ended_by: str) -> None:
        if para is None:
            return
        recent.clear()  # leaves of a closed paratext are never joined to a later one
        para.ended_by = para.ended_by or ended_by
        rec = _record(para, source_name, first_page, used_ids)
        if rec is not None:
            recs.append(rec)

    for idx, e in enumerate(E):
        structural = e.kind != "leaf" or e.part in ("TP", "HT", "RT")
        if structural:
            if cur is not None and cur.last_cw and e.kind == "omission":
                cur.cw_left = cur.last_cw  # its catchword leads into a leaf that is not transcribed
            close(cur, e.kind if e.kind != "leaf" else e.part)
            cur = None
            recent = []
            if e.kind == "work":
                if e.text.startswith("Greg"):
                    greg, work_title, work_author = _parse_greg_header(e.text)
                else:
                    greg = e.text.split(",")[0].strip()
                    work_title = e.text.strip(" .")
                    work_author = e.text.strip(" .").title() if e.text.isupper() else e.text.strip(" .")
                edition = None
                play = ""
            elif e.kind == "edition":
                year = ed_years.get(idx)
                if collected:
                    base = f"{_slug(greg, 20)}_{year or _slug(e.loc)}"
                else:
                    base = re.sub(r"[^A-Za-z0-9]+", "-", e.loc).strip("-") or "ed"
                n = ed_keys.get(base, 0) + 1
                ed_keys[base] = n
                key = base if n == 1 else f"{base}{chr(ord('a') + n - 1)}"
                excluded = "target_volume" if (greg.upper(), year) in TARGET_EDITIONS else ""
                edition = _Edition(key, work_title, work_author, year, greg, excluded)
                play = ""
            elif e.kind == "play":
                play = e.text
            continue
        if edition is None:
            edition = _Edition(_slug(work_title, 20) or "greg", work_title, work_author, None, greg)

        lines, cw = _leaf_lines(e.text)
        units = _units(lines)
        k = 0  # first raw line not yet assigned
        fresh = True  # no paratext carried into this leaf

        if cur is not None:
            skip = _continuation(cur, e, units)
            if skip is None:
                content = [u for u in units if not u.omission][:2]
                if cur.last_cw and not any(_catchword_matches(cur.last_cw, u.text) for u in content):
                    cur.cw_left = cur.last_cw  # the next leaf does not start with the catchword
                close(cur, "leaf_break")
                cur = None
            else:
                fresh = False
                k = skip
                cur.leaves.append(e)

        for ui, u in enumerate(units):
            if u.end <= k:
                continue
            if u.omission:
                if cur is not None:
                    cur.lines.extend(lines[k : u.start])
                    cur.abridged = cur.abridged or _text_follows(units, ui)
                    close(cur, "omission")
                    cur = None
                k = u.end
                continue
            first_unit = ui == 0 or all(x.end <= k for x in units[:ui])
            if not fresh and first_unit and u.centred and cur is not None and _same_head(cur, u.text):
                k = u.end  # the paratext's own running head at the top of a continuing leaf
                continue
            genre = None
            short = len(u.text.split()) <= 12
            if u.centred or (u.ornament and short) or (fresh and first_unit and cur is None and short):
                genre = _heading_genre(u.text)
            if cur is not None and u.centred and genre is None and END_RE.match(u.text):
                cur.lines.extend(lines[k : u.start])
                close(cur, "end_mark")
                cur = None
                k = u.end
                continue
            if genre is None:
                continue
            if cur is not None:
                cur.lines.extend(lines[k : u.start])
                close(cur, "heading")
                cur = None
            cur = _Para(genre, u.text, edition, play, leaves=[e])
            k = u.end
            if fresh and first_unit and ui + 1 < len(units):
                # a running head on a leaf that continues the leaf before: start there instead
                back = _pull_back(recent, units[ui + 1].text)
                if back:
                    heading, leaves, back_lines = back
                    cur.heading = heading or u.text
                    cur.evidence = "running_head"  # the printed running head names the genre
                    cur.running_head = u.text
                    cur.leaves = leaves + [e]
                    cur.lines = back_lines
        if cur is not None:
            cur.lines.extend(lines[k:])
            cur.last_cw = cw
        recent.append((e, lines, cw, units))
    close(cur, "end_of_file")
    return recs


def _text_follows(units: list[_Unit], ui: int) -> bool:
    """True when plain text (not a heading or end mark) follows an omission inside a paratext."""
    for u in units[ui + 1 :]:
        if u.omission:
            continue
        if u.centred and (END_RE.match(u.text) or _heading_genre(u.text)):
            return False
        return True
    return False


def _continuation(cur: _Para, e: Entry, units: list[_Unit]) -> int | None:
    """Index of the first raw line of leaf ``e`` that continues ``cur``, or None."""
    content = [u for u in units if not u.omission]
    if not content:
        return None
    first = content[0]
    second = content[1] if len(content) > 1 else None
    rh = first.centred and len(first.text.split()) <= 8
    if cur.last_cw:
        if rh and second is not None and _catchword_matches(cur.last_cw, second.text):
            cur.running_head = cur.running_head or first.text
            return second.start  # a running head, then the text the catchword leads into
        if _catchword_matches(cur.last_cw, first.text):
            if first.centred and END_RE.match(first.text):
                return None  # the catchword leads into a prologue, a list of actors, ...
            if first.centred and _heading_genre(first.text) and not _same_head(cur, first.text):
                return None  # the catchword leads into the next paratext's heading
            return first.start
        return None
    prev_loc = cur.leaves[-1].loc if cur.leaves else ""
    if not _is_next_leaf(prev_loc, e.loc) or first.ornament:
        return None
    if not first.centred:
        return first.start
    if rh and second is not None and not second.centred and _same_head(cur, first.text):
        cur.running_head = cur.running_head or first.text
        return second.start
    return None


def _same_head(cur: _Para, text: str) -> bool:
    t = _norm_word(text)
    if cur.running_head and t == _norm_word(cur.running_head):
        return True
    if t == _norm_word(cur.heading):
        return True
    return _heading_genre(text) == cur.genre and len(text.split()) <= 4


def _pull_back(
    recent: list[tuple[Entry, list[str], str, list[_Unit]]], text_after_head: str
) -> tuple[str, list[Entry], list[str]] | None:
    """Leaves before a running head whose catchwords lead into it: (heading, leaves, raw lines).

    Walking back from the last leaf, a leaf belongs to the paratext when its catchword matches
    the text that follows it. A leaf that itself continues the leaf before (its text, after an
    optional running head, starts with that leaf's catchword) is taken whole and the walk goes
    on. Otherwise the paratext starts on that leaf, at its last centred unit that opens the leaf
    (after any omission or end mark) or follows an ornament: that unit is the heading. At most
    four leaves are joined.
    """
    leaves: list[Entry] = []
    blocks: list[list[str]] = []
    nxt = text_after_head
    for idx in range(len(recent) - 1, -1, -1):
        e, lines, cw, units = recent[idx]
        if len(leaves) >= 4 or not cw or not _catchword_matches(cw, nxt):
            break
        start_ui = 0
        for j, u in enumerate(units):
            if u.omission or (u.centred and END_RE.match(u.text)):
                start_ui = j + 1
        tail = [u for u in units[start_ui:] if not u.omission]
        if not tail:
            break
        leaves.insert(0, e)
        prev_cw = recent[idx - 1][2] if idx > 0 else ""
        first = tail[0]
        if start_ui == 0 and prev_cw:
            if not first.centred and not first.ornament and _catchword_matches(prev_cw, first.text):
                blocks.insert(0, lines[first.start :])
                nxt = first.text
                continue
            if (
                first.centred
                and len(first.text.split()) <= 8
                and len(tail) > 1
                and _catchword_matches(prev_cw, tail[1].text)
            ):
                blocks.insert(0, lines[tail[1].start :])  # drop this leaf's running head
                nxt = tail[1].text
                continue
        heads = [u for u in tail if u.centred and (u is first or u.ornament)]
        if heads:
            blocks.insert(0, lines[heads[-1].end :])
            return heads[-1].text, leaves, [ln for b in blocks for ln in b]
        blocks.insert(0, lines[first.start :])
        return "", leaves, [ln for b in blocks for ln in b]
    if not leaves:
        return None
    return "", leaves, [ln for b in blocks for ln in b]


_SIGNATURE_MAX_LETTERS = 24


def _record(para: _Para, source_name: str, first_page: int, used_ids: set[str]) -> TextRecord | None:
    raw = " | ".join(para.lines)
    abridged = para.abridged or bool(OMISSION_ANY_RE.search(raw))
    body = clean_greg_text(raw)
    signature = ""
    bl = body.split("\n")
    while bl and not bl[-1].strip():
        bl.pop()
    if bl:
        last = bl[-1].replace(INDENT_MARK, "").strip()
        letters = re.sub(r"[^A-Za-z]", "", last)
        valediction = re.match(r"(?i)(fare\s?well|vale|adieu|finis|yours|thine)\b", last)
        if 1 <= len(letters) <= _SIGNATURE_MAX_LETTERS and len(last.split()) <= 4 and letters[0].isupper() and not valediction:
            if re.search(r"[A-Z]\.", last) or len(letters) <= 12:
                signature = last
                body = "\n".join(bl[:-1]).strip() or body
    if len(body.replace(INDENT_MARK, " ").split()) < 8:
        return None
    groups = parse_plaintext_body(body, indent_marked=True)
    if not groups:
        return None
    ed = para.edition
    loc = para.leaves[0].loc if para.leaves else ""
    rec_id = f"{source_name}_{ed.key}_{_loc_slug(loc)}"
    base, n = rec_id, 1
    while rec_id in used_ids:
        n += 1
        rec_id = f"{base}_{n}"
    used_ids.add(rec_id)
    pages = sorted({p for leaf in para.leaves for p in leaf.pages})
    # A catchword that leads nowhere means missing text only when the text is unfinished: the
    # catchword continues a word or sentence (lower case), or the text stops without a full
    # stop and without a signature. Otherwise it leads into the next section ("The Argument").
    last_line = re.sub(r"[)\]’'”\s]+$", "", bl[-1]) if bl else ""
    unfinished = bool(para.cw_left) and (
        para.cw_left[:1].islower() or (not signature and not re.search(r"[.!?:]$", last_line))
    )
    complete = not abridged and not unfinished
    extra = {
        "work_title": para.play or ed.work_title,
        "greg": ed.greg,
        "edition": ed.key,
        "loc": loc,
        "leaves": [leaf.loc for leaf in para.leaves],
        "pdf_pages": [p + 1 for p in pages],
        "printed_pages": [p + first_page for p in pages],
        "complete": complete,
        "ended_by": para.ended_by,
    }
    if abridged:
        extra["abridged"] = True
    if para.cw_left:
        extra["catchword_not_continued"] = para.cw_left
    if para.running_head:
        extra["running_head"] = para.running_head
    if ed.excluded:
        extra["excluded"] = ed.excluded
    rec = TextRecord(
        id=rec_id,
        source=f"Greg:{source_name}:{para.play or ed.work_title}",
        date=ed.year,
        genre=para.genre,
        genre_evidence=para.evidence,
        title_as_printed=para.heading,
        signature_as_printed=signature,
        author_attributed=ed.author.strip(" []"),
        is_target=False,
        layout_fidelity="typographic_lines",
        extra=extra,
    )
    rec.groups = groups
    return rec


def _first_printed_page(path: Path) -> int:
    m = re.search(r"_pp_(\d+)_", path.name)
    return int(m.group(1)) if m else 1


def ingest_greg_pdf(path: Path) -> list[TextRecord]:
    layout = read_layout(path)
    return parse_greg_layout(
        layout, source_name=path.stem.split("_")[0].replace(" ", "_"), first_page=_first_printed_page(path)
    )


def ingest_greg_dir(directory: Path) -> list[TextRecord]:
    recs: list[TextRecord] = []
    for path in sorted(directory.glob("*.pdf")):
        recs.extend(ingest_greg_pdf(path))
    return recs
