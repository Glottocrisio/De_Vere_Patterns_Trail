"""TEI XML ingest (EEBO-TCP P5 style).

Each ``<div>`` becomes one record. Its genre comes from ``config/genre_map.yaml``
(``tei_div_type``), or "other". The body excludes headings, signatures, notes, page
furniture and figures. Those are kept apart as title and signature, or dropped.

A div that holds verse keeps one line per ``<l>``, wherever the ``<l>`` sits (in ``<lg>``,
directly in the div, or nested in ``<q>`` and the like), and keeps any prose between verse
lines as well (``_verse_groups``). Before 2026-12-18 only ``<l>`` inside a top-level ``<lg>``
or ``<sp>`` was read: verse with bare ``<l>`` lost its line breaks, and prose beside an
``<lg>`` was dropped. A div with no verse is read as before: one line per ``<lb/>`` if it has
any, else one line.

``ingest_tcp_dir`` wraps this for EEBO-TCP. It adds the year and author from the TCP
metadata CSV, keeps only mapped paratext genres, and skips files that contain a target.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from lxml import etree

from cipher_test.schema import Group, Line, TextRecord

TEI_NS = {"tei": "http://www.tei-c.org/ns/1.0"}

# Whole TCP volumes excluded from controls and LM training: they contain a target.
# First Folio 1623 (T2); Sonnets 1609 (T1) in two TCP transcriptions of different copies.
TARGET_TCP_IDS = frozenset({"A11954", "A12043", "A12044"})

# Subtrees never counted as body text.
SKIP_TAGS = frozenset({"note", "fw", "figure", "head", "signed", "byline", "trailer", "argument"})
PARATEXT_GENRES = frozenset({"dedication", "to_the_reader", "commendatory_verse", "prefatory_verse"})
# Div types that are paratexts only when printed in the front matter. TCP also uses them for
# poems and prefaces in the body of a book.
FRONT_ONLY_DIV_TYPES = frozenset({"verse", "verses", "poem", "poems", "preface"})
# TCP placeholders for omitted or illegible text: never tokens.
_TCP_GAP_RE = re.compile(r"〈[^〉]*〉|[•◊▪]+")


def _local(tag: object) -> str:
    """Local tag name; '' for comments and processing instructions (callable tags)."""
    if not isinstance(tag, str):
        return ""
    return tag.split("}", 1)[1] if "}" in tag else tag


def _flatten(el, skip: frozenset[str] = SKIP_TAGS, lb_newline: bool = False) -> str:
    """Text of ``el`` without skipped subtrees. ``<lb/>`` -> newline when ``lb_newline``."""
    parts: list[str] = [el.text or ""]
    for child in el:
        name = _local(child.tag)
        if name == "lb" and lb_newline:
            parts.append("\n")
        elif name and name not in skip:
            parts.append(_flatten(child, skip, lb_newline))
        parts.append(child.tail or "")
    return "".join(parts)


def _clean(text: str) -> str:
    return " ".join(_TCP_GAP_RE.sub(" ", text).split())


# Speaker labels inside <sp> are not body text (they were never read as verse lines).
_VERSE_WALK_SKIP = SKIP_TAGS | {"speaker"}


def _has_verse(el, skip: frozenset[str] = _VERSE_WALK_SKIP) -> bool:
    """True if ``el`` holds an ``<l>`` outside skipped subtrees."""
    for child in el:
        name = _local(child.tag)
        if not name or name in skip:
            continue
        if name == "l" or _has_verse(child, skip):
            return True
    return False


def _verse_blocks(div) -> list[tuple[str, object, list[str], bool]]:
    """The body of a div that holds verse, in reading order.

    Returns blocks ``(kind, group_key, lines, indented)``: kind "verse" for one ``<l>``, kind
    "prose" for the text between verse lines (split at ``<lb/>``, else one line). Verse lines
    are read wherever they sit: in ``<lg>`` or ``<sp>``, directly in the div (how EEBO-TCP
    often encodes short poems), or nested in ``<q>`` and the like. ``group_key`` is the
    outermost ``<lg>``/``<sp>`` holding the line, or None for a line outside any.
    """
    blocks: list[tuple[str, object, list[str], bool]] = []
    buf: list[str] = []

    def flush() -> None:
        lines = [t for t in (_clean(c) for c in "".join(buf).split("\n")) if t]
        if lines:
            blocks.append(("prose", None, lines, False))
        buf.clear()

    def walk(el, group) -> None:
        for child in el:
            name = _local(child.tag)
            if name == "l":
                flush()
                t = _clean(_flatten(child))
                if t:
                    blocks.append(("verse", group, [t], "indent" in (child.get("rend") or "").lower()))
            elif not name or name in _VERSE_WALK_SKIP:
                pass
            elif name == "lb":
                buf.append("\n")
            elif _has_verse(child):
                buf.append(child.text or "")
                inner = group if group is not None or name not in {"lg", "sp"} else child
                walk(child, inner)
            else:
                buf.append(_flatten(child, lb_newline=True))
            buf.append(child.tail or "")

    buf.append(div.text or "")
    walk(div, None)
    flush()
    return blocks


def _verse_groups(div) -> tuple[list[Group], str]:
    """Groups and layout of a div that holds verse.

    Verse lines are grouped by their outermost ``<lg>``/``<sp>``; consecutive lines outside
    any form one group. A prose passage is its own group and also ends a verse group. Layout is
    "verse_lines" when the whole body is verse. When the body also has prose, every word is kept
    and verse lines keep their breaks (feet restart at each one), but the layout is "none": the
    line features (group sizes, first letters, indentation) are not offered, since the prose
    part has no verse lines.
    """
    blocks = _verse_blocks(div)
    has_prose = any(kind == "prose" for kind, _, _, _ in blocks)
    groups: list[Group] = []
    indented: dict[int, bool] = {}
    n = 0
    prev_kind, prev_key = "", None
    for kind, key, texts, ind in blocks:
        if kind == "prose" or prev_kind != "verse" or key is not prev_key:
            groups.append(Group(group_id=len(groups) + 1))
        for t in texts:
            n += 1
            indented[n] = ind
            groups[-1].lines.append(Line(n=n, text=t))
        prev_kind, prev_key = kind, key
    if has_prose:
        return groups, "none"
    # Indentation counts as recorded only if the encoder marked it somewhere in this
    # paratext; otherwise it stays None (unknown) and F7 is unavailable.
    if any(indented.values()):
        for g in groups:
            for ln in g.lines:
                ln.indent = 1 if indented.get(ln.n) else 0
    return groups, "verse_lines"


def _text_of(el) -> str:
    """All text of an element (used for headings and signatures themselves)."""
    return _clean(_flatten(el, skip=frozenset({"note", "fw", "figure"})))


def _in_front(el) -> bool:
    return any(_local(a.tag) == "front" for a in el.iterancestors())


def _div_type_to_genre(div_type: str, mapping: dict[str, str]) -> str | None:
    if not div_type:
        return None
    return mapping.get(div_type) or mapping.get(div_type.lower())


def _year_from_header(root) -> int | None:
    for d in root.iter():
        if _local(d.tag) in {"date", "docDate"}:
            m = re.search(r"\b(1[4-7]\d\d)\b", (d.get("when") or "") + " " + "".join(d.itertext()))
            if m:
                return int(m.group(1))
    return None


def ingest_tei_file(
    path: Path,
    genre_map: dict,
    *,
    year: int | None = None,
    author: str = "",
    genres: frozenset[str] | None = None,
) -> list[TextRecord]:
    mapping = genre_map.get("tei_div_type") or {}
    tree = etree.parse(str(path), etree.XMLParser(recover=True, huge_tree=True))
    root = tree.getroot()
    if year is None:
        year = _year_from_header(root)
    recs: list[TextRecord] = []
    divs = [el for el in root.iter() if _local(el.tag) == "div"] or [root]
    for i, div in enumerate(divs):
        div_type = div.get("type") or div.get("subtype") or ""
        genre = _div_type_to_genre(div_type, mapping) or "other"
        if genres is not None and genre not in genres:
            continue
        if div_type.lower() in FRONT_ONLY_DIV_TYPES and not _in_front(div):
            continue
        evidence = "tei_div_type" if div_type else "manual"
        head_el = next((el for el in div if _local(el.tag) == "head"), None)
        signed_el = next((el for el in div.iter() if _local(el.tag) in {"signed", "byline"}), None)
        title = _text_of(head_el) if head_el is not None else ""
        signature = _text_of(signed_el) if signed_el is not None else ""
        groups: list[Group] = []
        layout = "none"
        n = 0
        if _has_verse(div):
            groups, layout = _verse_groups(div)
        elif any(_local(el.tag) == "lb" for el in div.iter()):
            layout = "typographic_lines"
            gi_lines: list[Line] = []
            for chunk in _flatten(div, lb_newline=True).split("\n"):
                t = _clean(chunk)
                if t:
                    n += 1
                    gi_lines.append(Line(n=n, text=t))
            if gi_lines:
                groups.append(Group(group_id=1, lines=gi_lines))
        else:
            body = _clean(_flatten(div))
            if body:
                groups.append(Group(group_id=1, lines=[Line(n=1, text=body)]))
        if not groups:
            continue
        recs.append(
            TextRecord(
                id=f"{path.stem}_div{i}",
                source=f"TEI:{path.name}",
                date=year,
                genre=genre,
                genre_evidence=evidence,
                title_as_printed=title,
                signature_as_printed=signature,
                author_attributed=_attributed_author(signature, author, genre, div_type),
                is_target=False,
                layout_fidelity=layout,
                groups=groups,
                extra={"tcp_div_type": div_type} if div_type else {},
            )
        )
    return recs


def _name_from_metadata(author: str) -> str:
    """'Daniel, Samuel, 1562-1619.' -> 'Samuel Daniel' (first listed author only)."""
    first = author.split(";")[0]
    parts = [p.strip() for p in first.split(",")]
    if len(parts) >= 2 and parts[0] and parts[1] and not re.search(r"\d", parts[1]):
        return f"{parts[1]} {parts[0]}"
    return re.sub(r"[\d?.-]+$", "", parts[0]).strip()


def _attributed_author(signature: str, meta_author: str, genre: str, div_type: str = "") -> str:
    """Who signed the paratext, as available to F3 (signer's name letter count).

    A signature that spells a full name wins. Otherwise a dedication or address to the
    reader is attributed to the book's author (TCP metadata), unless the div says it is the
    printer's or publisher's. Commendatory and prefatory verse is usually by someone else,
    so it gets no attribution without a full-name signature.
    """
    words = [w for w in re.findall(r"[A-Za-z]{2,}", signature)]
    if len(words) >= 2:
        return " ".join(words)
    if re.search(r"printer|publisher|stationer|bookseller", div_type, re.I):
        return ""
    if genre in {"dedication", "to_the_reader"} and meta_author:
        return _name_from_metadata(meta_author)
    return ""


def ingest_tei_dir(directory: Path, genre_map: dict) -> list[TextRecord]:
    recs: list[TextRecord] = []
    for path in sorted(directory.rglob("*.xml")):
        recs.extend(ingest_tei_file(path, genre_map))
    return recs


def load_tcp_metadata(csv_path: Path) -> dict[str, dict[str, str]]:
    with csv_path.open(encoding="utf-8") as f:
        return {row["TCP"]: row for row in csv.DictReader(f)}


def ingest_tcp_dir(
    tcp_dir: Path,
    genre_map: dict,
    meta_csv: Path | None = None,
    exclude: frozenset[str] = TARGET_TCP_IDS,
) -> list[TextRecord]:
    """EEBO-TCP paratexts (mapped genres only), dated and attributed from TCP metadata."""
    meta = load_tcp_metadata(meta_csv) if meta_csv and meta_csv.exists() else {}
    recs: list[TextRecord] = []
    for path in sorted(Path(tcp_dir).glob("*.xml")):
        if path.stem in exclude:
            continue
        row = meta.get(path.stem, {})
        m = re.search(r"(1[4-7]\d\d)", row.get("Date", ""))
        recs.extend(
            ingest_tei_file(
                path,
                genre_map,
                year=int(m.group(1)) if m else None,
                author=row.get("Author", ""),
                genres=PARATEXT_GENRES,
            )
        )
    for r in recs:
        r.source = r.source.replace("TEI:", "EEBO-TCP:", 1)
    return recs
