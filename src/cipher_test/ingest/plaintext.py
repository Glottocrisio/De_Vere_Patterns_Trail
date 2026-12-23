from __future__ import annotations

import csv
from pathlib import Path

from cipher_test.ingest.clean import INDENT_MARK
from cipher_test.schema import Group, Line, TextRecord


def parse_plaintext_body(text: str, indent_marked: bool = False) -> list[Group]:
    """Blank line = group break; newline = line break.

    With ``indent_marked`` the text was produced with ``strip_greg_markup(keep_indent=True)``:
    a line starting with ``INDENT_MARK`` gets ``indent=1``, every other line ``indent=0``.
    Otherwise indentation is left unrecorded (``None``) and the mark is removed if present.
    """
    paragraphs = text.replace("\r\n", "\n").replace("\r", "\n").split("\n\n")
    groups: list[Group] = []
    n = 0
    gid = 0
    for para in paragraphs:
        lines_raw = [ln for ln in para.split("\n")]
        # keep internally empty lines out of a group; they already split groups
        kept = [ln for ln in lines_raw if ln.strip() != "" or len(lines_raw) == 1]
        if not any(ln.strip() for ln in kept):
            continue
        gid += 1
        lines: list[Line] = []
        for ln in kept:
            if not ln.strip():
                continue
            n += 1
            t = ln.strip()
            marked = t.startswith(INDENT_MARK)
            t = t.replace(INDENT_MARK, "").strip()
            if not t:
                n -= 1
                continue
            indent = (1 if marked else 0) if indent_marked else None
            lines.append(Line(n=n, text=t, indent=indent))
        if lines:
            groups.append(Group(group_id=gid, lines=lines))
    return groups


def ingest_plaintext_dir(text_dir: Path, sidecar_csv: Path) -> list[TextRecord]:
    meta_by_id: dict[str, dict[str, str]] = {}
    if sidecar_csv.exists():
        with sidecar_csv.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                meta_by_id[row["id"]] = row
    recs: list[TextRecord] = []
    for path in sorted(text_dir.glob("*.txt")):
        rec_id = path.stem
        meta = meta_by_id.get(rec_id, {})
        body = path.read_text(encoding="utf-8")
        recs.append(
            TextRecord(
                id=rec_id,
                source=meta.get("source", str(path)),
                date=int(meta["date"]) if meta.get("date") else None,
                genre=meta.get("genre", "other"),
                genre_evidence=meta.get("genre_evidence", "manual"),
                title_as_printed=meta.get("title_as_printed", ""),
                signature_as_printed=meta.get("signature_as_printed", ""),
                author_attributed=meta.get("author_attributed", ""),
                is_target=meta.get("is_target", "").lower() in {"1", "true", "yes"},
                layout_fidelity=meta.get("layout_fidelity", "typographic_lines"),
                groups=parse_plaintext_body(body),
            )
        )
    return recs
