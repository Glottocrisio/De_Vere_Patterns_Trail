from __future__ import annotations

import json
from pathlib import Path

from cipher_test.schema import TextRecord, validate_record


def load_jsonl(path: Path) -> list[TextRecord]:
    recs: list[TextRecord] = []
    if not path.exists():
        return recs
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            rec = TextRecord.from_dict(json.loads(line))
            errs = validate_record(rec)
            if errs:
                raise ValueError(f"{path}:{line_no}: " + "; ".join(errs))
            recs.append(rec)
    return recs


def write_jsonl(path: Path, recs: list[TextRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for rec in recs:
            f.write(json.dumps(rec.to_dict(), ensure_ascii=False) + "\n")
