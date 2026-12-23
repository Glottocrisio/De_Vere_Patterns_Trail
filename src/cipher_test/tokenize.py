from __future__ import annotations

import re
from dataclasses import dataclass

from cipher_test.schema import TextRecord

TITLE_ABBREV = {"mr", "mrs", "ms", "dr", "st", "messrs", "messieurs"}
INITIALS_JOIN_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|St|Messrs)\.?(?:[A-Za-z]\.)+[A-Za-z]?\.?"
    r"|\b[A-Za-z](?:\.[A-Za-z])+\.?",
    re.IGNORECASE,
)
PUNCT_RE = re.compile(r"[^\w\-\&]+", re.UNICODE)
HYPHEN_SPLIT_RE = re.compile(r"[\-–—]+")


@dataclass(frozen=True)
class Convention:
    hyphen: str = "split"
    initials: str = "split"
    title: str = "exclude"
    signature: str = "exclude"
    ampersand: str = "token"

    @property
    def name(self) -> str:
        amp = f"_amp-{self.ampersand}" if self.ampersand != "token" else ""
        return (
            f"hy-{self.hyphen}_in-{self.initials}_"
            f"ti-{self.title}_si-{self.signature}{amp}"
        )

    def to_dict(self) -> dict[str, str]:
        return {
            "hyphen": self.hyphen,
            "initials": self.initials,
            "title": self.title,
            "signature": self.signature,
            "ampersand": self.ampersand,
        }


C_A = Convention(hyphen="split", initials="split", title="exclude", signature="exclude")


def mirror_conventions(include_ampersand: bool = False) -> list[Convention]:
    amps = ["token", "drop"] if include_ampersand else ["token"]
    out: list[Convention] = []
    for hy in ("split", "join"):
        for ini in ("split", "join"):
            for ti in ("include", "exclude"):
                for si in ("include", "exclude"):
                    for amp in amps:
                        out.append(
                            Convention(
                                hyphen=hy,
                                initials=ini,
                                title=ti,
                                signature=si,
                                ampersand=amp,
                            )
                        )
    return out


def _is_initial_token(tok: str) -> bool:
    t = tok.lower().rstrip(".")
    if t in TITLE_ABBREV:
        return True
    return len(t) == 1 and t.isalpha()


def _protect_initials(text: str) -> tuple[str, list[str]]:
    held: list[str] = []

    def repl(m: re.Match[str]) -> str:
        held.append(m.group(0))
        return f" §INIT{len(held) - 1}§ "

    return INITIALS_JOIN_RE.sub(repl, text), held


def _split_raw(text: str, conv: Convention) -> list[str]:
    work = text
    held: list[str] = []
    if conv.initials == "join":
        work, held = _protect_initials(work)
    if conv.hyphen == "split":
        work = HYPHEN_SPLIT_RE.sub(" ", work)
    parts = PUNCT_RE.split(work)
    tokens: list[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        m = re.fullmatch(r"§INIT(\d+)§", p)
        if m:
            raw = held[int(m.group(1))]
            inner = [x for x in re.split(r"\.+", raw) if x]
            tokens.append(".".join(inner) if inner else raw)
            continue
        if conv.hyphen == "join":
            tokens.append(p)
        else:
            tokens.extend(x for x in HYPHEN_SPLIT_RE.split(p) if x)
    if conv.initials == "split":
        expanded: list[str] = []
        for t in tokens:
            if "." in t and all(_is_initial_token(x) for x in t.split(".") if x):
                expanded.extend(x for x in t.split(".") if x)
            else:
                expanded.append(t)
        tokens = expanded
    else:
        merged: list[str] = []
        buf: list[str] = []
        for t in tokens:
            if _is_initial_token(t):
                buf.append(t)
            else:
                if buf:
                    merged.append(".".join(buf))
                    buf = []
                merged.append(t)
        if buf:
            merged.append(".".join(buf))
        tokens = merged
    out: list[str] = []
    for t in tokens:
        if t in {"&", "and"} and conv.ampersand == "drop" and t == "&":
            continue
        if conv.ampersand == "token" and t == "&":
            out.append("&")
            continue
        if t:
            out.append(t)
    return out


def tokenize_text(text: str, conv: Convention) -> list[str]:
    return _split_raw(text, conv)


def tokenize_record(rec: TextRecord, conv: Convention) -> list[str]:
    chunks: list[str] = []
    if conv.title == "include" and rec.title_as_printed.strip():
        chunks.append(rec.title_as_printed)
    chunks.append(rec.body_text())
    if conv.signature == "include" and rec.signature_as_printed.strip():
        chunks.append(rec.signature_as_printed)
    joined = "\n".join(chunks)
    return _split_raw(joined, conv)


def convention_has_effect(rec: TextRecord, conv: Convention, baseline: Convention | None = None) -> bool:
    """True if this convention yields a token sequence distinct from baseline."""
    base = baseline or C_A
    return tokenize_record(rec, conv) != tokenize_record(rec, base)


def unique_conventions_for(rec: TextRecord, conventions: list[Convention]) -> list[Convention]:
    seen: dict[tuple[str, ...], Convention] = {}
    ordered: list[Convention] = []
    for conv in conventions:
        key = tuple(tokenize_record(rec, conv))
        if key not in seen:
            seen[key] = conv
            ordered.append(conv)
    return ordered
