from __future__ import annotations

import re

PUNCT_RE = re.compile(r"[^\w]+", re.UNICODE)


def normalize_token(tok: str) -> str:
    t = tok.lower()
    t = t.replace("ſ", "s").replace("vv", "w")
    t = t.replace("v", "u").replace("j", "i")
    if t == "&":
        t = "and"
    t = t.replace("&", "and")
    t = PUNCT_RE.sub("", t)
    return t


def normalize_tokens(tokens: list[str]) -> list[str]:
    out = [normalize_token(t) for t in tokens]
    return [t for t in out if t]
