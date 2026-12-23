"""Fetch EEBO-TCP Phase 1 (public domain) XML files for controls and LM training (PROTOCOL D1).

Two steps, so the selection is fixed before any text is seen:

1. ``select_tcp`` picks TCP ids from the metadata CSV (Status = Free, year range, minus the
   target volumes), optionally a seeded random sample, and writes
   ``data/raw/tcp_manifest.csv``.
2. ``fetch_tcp`` downloads each id in the manifest from the TCP GitHub repositories into
   ``data/raw/tcp/``. It skips files already present, checks that each file parses as XML,
   and records the outcome in the manifest.

Files are treated as data only. They are parsed with lxml (``recover=True``, no network or
entity resolution) and never executed.
"""

from __future__ import annotations

import csv
import random
import re
import time
import urllib.request
from pathlib import Path

from lxml import etree

from cipher_test.ingest.tei import TARGET_TCP_IDS

TCP_URL = "https://raw.githubusercontent.com/textcreationpartnership/{tcp}/master/{tcp}.xml"
USER_AGENT = "cipher-test-corpus-fetch/0.1 (research; contact via project maintainer)"
MANIFEST_FIELDS = ["tcp", "year", "author", "title", "status", "bytes"]


def _year(date: str) -> int | None:
    m = re.search(r"(1[4-7]\d\d)", date or "")
    return int(m.group(1)) if m else None


def select_tcp(
    meta_csv: Path,
    dest: Path,
    year_min: int,
    year_max: int,
    sample: int | None = None,
    seed: int = 20261018,
    exclude: frozenset[str] = TARGET_TCP_IDS,
) -> list[str]:
    """Write the manifest of TCP ids to fetch and return them (sorted)."""
    with meta_csv.open(encoding="utf-8") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r.get("Status") == "Free"
            and r["TCP"] not in exclude
            and (y := _year(r.get("Date", ""))) is not None
            and year_min <= y <= year_max
        ]
    rows.sort(key=lambda r: r["TCP"])
    if sample is not None and sample < len(rows):
        rows = sorted(random.Random(seed).sample(rows, sample), key=lambda r: r["TCP"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(
                {
                    "tcp": r["TCP"],
                    "year": _year(r["Date"]),
                    "author": r.get("Author", ""),
                    "title": (r.get("Title", "") or "")[:200],
                    "status": "selected",
                    "bytes": "",
                }
            )
    return [r["TCP"] for r in rows]


def _valid_xml(path: Path) -> bool:
    try:
        parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True, huge_tree=True)
        root = etree.parse(str(path), parser).getroot()
        return root is not None and len(root) > 0
    except (etree.XMLSyntaxError, OSError):
        return False


def fetch_tcp(manifest: Path, out_dir: Path, delay: float = 0.2, retries: int = 3) -> dict[str, int]:
    """Download every id in the manifest that is not already present. Returns status counts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with manifest.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    counts: dict[str, int] = {}
    for i, row in enumerate(rows, 1):
        tcp = row["tcp"]
        dest = out_dir / f"{tcp}.xml"
        if dest.exists() and _valid_xml(dest):
            row["status"], row["bytes"] = "present", str(dest.stat().st_size)
        else:
            row["status"] = "failed"
            for attempt in range(retries):
                try:
                    req = urllib.request.Request(TCP_URL.format(tcp=tcp), headers={"User-Agent": USER_AGENT})
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        data = resp.read()
                    tmp = dest.with_suffix(".part")
                    tmp.write_bytes(data)
                    if _valid_xml(tmp):
                        tmp.replace(dest)
                        row["status"], row["bytes"] = "fetched", str(len(data))
                    else:
                        tmp.unlink(missing_ok=True)
                        row["status"] = "invalid_xml"
                    break
                except Exception as e:  # network errors: retry, then record
                    row["status"] = f"failed: {type(e).__name__}"
                    time.sleep(2 * (attempt + 1))
            time.sleep(delay)
        counts[row["status"].split(":")[0]] = counts.get(row["status"].split(":")[0], 0) + 1
        if i % 100 == 0:
            print(f"  {i}/{len(rows)} {counts}", flush=True)
    with manifest.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(rows)
    return counts
