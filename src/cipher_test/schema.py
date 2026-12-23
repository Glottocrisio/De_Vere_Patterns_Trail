from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Genre = Literal[
    "dedication",
    "to_the_reader",
    "commendatory_verse",
    "prefatory_verse",
    "other",
]
GenreEvidence = Literal["tei_div_type", "title_regex", "manual"]
LayoutFidelity = Literal["typographic_lines", "verse_lines", "none"]

VALID_GENRES = {
    "dedication",
    "to_the_reader",
    "commendatory_verse",
    "prefatory_verse",
    "other",
}
VALID_LAYOUT = {"typographic_lines", "verse_lines", "none"}


@dataclass
class Line:
    n: int
    text: str
    syllables: int | None = None
    # typographic indentation as printed: 0 = flush, 1 = indented, None = not recorded
    indent: int | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"n": self.n, "text": self.text, "syllables": self.syllables}
        if self.indent is not None:
            d["indent"] = self.indent
        return d


@dataclass
class Group:
    group_id: int
    lines: list[Line] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "group_id": self.group_id,
            "lines": [ln.to_dict() for ln in self.lines],
        }


@dataclass
class TextRecord:
    id: str
    source: str
    date: int | None
    genre: str
    genre_evidence: str
    title_as_printed: str
    signature_as_printed: str
    author_attributed: str
    is_target: bool = False
    layout_fidelity: str = "none"
    groups: list[Group] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def body_text(self) -> str:
        parts: list[str] = []
        for g in self.groups:
            for ln in g.lines:
                parts.append(ln.text)
        return "\n".join(parts)

    def all_lines(self) -> list[Line]:
        out: list[Line] = []
        for g in self.groups:
            out.extend(g.lines)
        return out

    def indent_known(self) -> bool:
        """True when every line has its printed indentation recorded."""
        lines = self.all_lines()
        return bool(lines) and all(ln.indent is not None for ln in lines)

    def to_dict(self) -> dict[str, Any]:
        d = {
            "id": self.id,
            "source": self.source,
            "date": self.date,
            "genre": self.genre,
            "genre_evidence": self.genre_evidence,
            "title_as_printed": self.title_as_printed,
            "signature_as_printed": self.signature_as_printed,
            "author_attributed": self.author_attributed,
            "is_target": self.is_target,
            "layout_fidelity": self.layout_fidelity,
            "groups": [g.to_dict() for g in self.groups],
        }
        if self.extra:
            d["extra"] = self.extra
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> TextRecord:
        groups = []
        for g in d.get("groups") or []:
            lines = [
                Line(
                    n=int(ln["n"]),
                    text=str(ln.get("text", "")),
                    syllables=ln.get("syllables"),
                    indent=None if ln.get("indent") is None else int(ln["indent"]),
                )
                for ln in g.get("lines") or []
            ]
            groups.append(Group(group_id=int(g["group_id"]), lines=lines))
        extra = dict(d.get("extra") or {})
        return cls(
            id=str(d["id"]),
            source=str(d.get("source", "")),
            date=d.get("date"),
            genre=str(d.get("genre", "other")),
            genre_evidence=str(d.get("genre_evidence", "manual")),
            title_as_printed=str(d.get("title_as_printed", "") or ""),
            signature_as_printed=str(d.get("signature_as_printed", "") or ""),
            author_attributed=str(d.get("author_attributed", "") or ""),
            is_target=bool(d.get("is_target", False)),
            layout_fidelity=str(d.get("layout_fidelity", "none")),
            groups=groups,
            extra=extra,
        )


def validate_record(rec: TextRecord) -> list[str]:
    errors: list[str] = []
    if rec.genre not in VALID_GENRES:
        errors.append(f"{rec.id}: invalid genre {rec.genre!r}")
    if rec.layout_fidelity not in VALID_LAYOUT:
        errors.append(f"{rec.id}: invalid layout_fidelity {rec.layout_fidelity!r}")
    if rec.date is not None and not isinstance(rec.date, int):
        errors.append(f"{rec.id}: date must be int or null")
    return errors
