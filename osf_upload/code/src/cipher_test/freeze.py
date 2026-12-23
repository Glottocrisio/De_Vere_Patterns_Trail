from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from cipher_test.coherence.lm_io import backend_of, lm_path
from cipher_test.config import ROOT, load_config, load_genre_map, load_lexicon, load_menu, load_yaml


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:  # in chunks: the 5-gram model is 2.6 GB
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def freeze_run(cfg: dict[str, Any], run_id: str | None = None) -> Path:
    run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path(cfg.get("_root", ROOT)) / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    config_dir = Path(cfg.get("_root", ROOT)) / "config"
    files = {
        "default.yaml": config_dir / "default.yaml",
        "genre_map.yaml": config_dir / "genre_map.yaml",
        "number_lexicon.yaml": config_dir / "number_lexicon.yaml",
        "menus/mirror.yaml": config_dir / "menus" / "mirror.yaml",
        "menus/broad.yaml": config_dir / "menus" / "broad.yaml",
        # syllabifier inputs (PROTOCOL O6): the word list and the rules themselves
        "emode_lexicon.txt": config_dir / "emode_lexicon.txt",
        "src/cipher_test/feet.py": Path(__file__).resolve().parent / "feet.py",
        # decisions taken after seeing data, and earlier looks at the targets (review point 6)
        "decisions_log.md": config_dir / "decisions_log.md",
    }
    # the control list and the texts it points to are locked with the plan
    root = Path(cfg.get("_root", ROOT))
    for key in ("controls_manifest", "texts_jsonl"):
        rel = (cfg.get("paths") or {}).get(key)
        if rel:
            files[Path(rel).name] = root / rel
    # the language models that give every score (5-gram; 3-gram for sensitivity) and the held-out
    # texts the planted phrases come from
    lm_dir = root / (cfg.get("paths") or {}).get("runs", "runs") / "_lm"
    for order in sorted({int(cfg.get("lm_order", 5)), int(cfg.get("lm_order_sensitivity", 3))}, reverse=True):
        p = lm_path(lm_dir, order, backend_of(cfg))
        files[f"runs/_lm/{p.name}"] = p
    files["runs/_lm/holdout.jsonl"] = lm_dir / "holdout.jsonl"
    hashes = {k: sha256_file(p) for k, p in files.items() if p.exists()}
    missing = [k for k, p in files.items() if not p.exists()]
    log_path = files["decisions_log.md"]
    decisions_log = log_path.read_text(encoding="utf-8").strip() if log_path.exists() else ""
    bundle = {
        "run_id": run_id,
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        # keys starting with "_" hold this computer's folder paths: not part of the plan
        "config": {k: v for k, v in cfg.items() if not str(k).startswith("_")},
        "genre_map": load_genre_map(cfg),
        "number_lexicon": load_lexicon(cfg),
        "menu_mirror": load_menu("mirror", cfg),
        "menu_broad": load_menu("broad", cfg),
        "file_sha256": hashes,
        "files_missing": missing,
        "decisions_log": decisions_log,
    }
    # as it reads back from bundle.json, so anyone can recompute the hash from the published file:
    # sha256(json.dumps(json.load(bundle.json), sort_keys=True))
    bundle = json.loads(json.dumps(bundle, default=str))
    blob = json.dumps(bundle, sort_keys=True).encode("utf-8")
    bundle_hash = sha256_bytes(blob)
    plan = run_dir / "analysis_plan.md"
    lines = [
        f"# Analysis plan `{run_id}`",
        "",
        f"Frozen at {bundle['frozen_at']}",
        f"Bundle SHA-256: `{bundle_hash}`",
        "",
        "## File hashes",
        "",
    ]
    for k, h in hashes.items():
        lines.append(f"- `{k}`: `{h}`")
    lines += [f"- `{k}`: **not found when the plan was frozen**" for k in missing]
    arms = {"H1": "derived", "H2": "derived", **(cfg.get("primary_arm") or {})}
    question = {
        "orders": "do all orders of the target's published key numbers (config `key_orders`: T1, the 6 "
                    "orders of 6, 2, 4; T2, the 12 orders of two or three of 2, 9, 11), counted in the stratum's "
                    "units (UNITS) under the splittings of the published reading(s), give the target a higher best z than "
                    "they give the controls? Every control gets the same keys, units and splittings. No systematic "
                    "search for the keys is reported, so each target is charged for every order of its numbers. (z: the "
                    "extracted string's LM fit score against random picks from its own text; raw scores are not "
                    "compared.) Narrower than the claim: the freedom to read a key off the page is not tested",
        "fixed": "does the claimed key, read under the splittings of the published reading(s) "
                 "(config `claimed.<T>.conventions`), give the target a higher z than it gives the controls? "
                 "(z: the extracted string's LM fit score against random picks from its own text; the "
                 "statistic is the best z over those splittings; raw scores are not compared.) "
                 "Narrower than the claim: the freedom to read a key off the page is not tested",
        "derived": "does the whole derived procedure, including reading keys off the page, give the target a "
                   "higher Zmax than it gives the controls that yield a key?",
    }
    per = cfg.get("counting_units") or {}
    in_units = "; ".join(f"{st}: {' and '.join(str(u).replace('_', ' ') for u in per.get(st, ['words']))}" for st in ("S1", "S2"))
    question = {k: v.replace("(UNITS)", f"({in_units})") for k, v in question.items()}
    k_alpha = (cfg.get("full_claim") or {}).get("other_keys_alpha", 0.05)
    rule_hs = [h for h in ("H1", "H2") if arms[h] in ("orders", "fixed")]
    lines += [
        "",
        "## Primary tests",
        "",
        f"- H1 (T1 against S1), {arms['H1']} arm: {question[arms['H1']]}",
        f"- H2 (T2 against S2), {arms['H2']} arm: {question[arms['H2']]}",
        "- p is the target's rank among the controls of its stratum, a description of this set of controls.",
        "- Holm correction across H1 and H2: it limits the chance of any false positive; it does not make them "
        "one question. No combined p. The other arms of each hypothesis are supporting.",
        "- Full-claim rule (each hypothesis tested in the key-orders or fixed arm"
        + (f": {', '.join(rule_hs)}" if rule_hs else ": none")
        + f"): the full claim counts as supported only if the hypothesis is significant after Holm and the "
        f"claimed key has an other-keys rank p <= {k_alpha} among the keys of its form on its target that give "
        f"a string of at least min_len units (ties count against the claimed key). A hypothesis in the derived "
        "arm needs no extra rule.",
        "- Power: a non-significant result is called inconclusive when fewer than 80% of plants at the target's "
        "length are detected at the Holm level (p <= alpha / 2).",
        f"- Feet null: `{cfg.get('feet_null', 'matched')}` (matched = the same mix of whole-word and part-word "
        "feet as the string scored).",
        "- Clustered controls: one control per volume and per author, as a sensitivity; structural intervals "
        "resample volumes.",
        "",
        "## Config",
        "",
        "```yaml",
        yaml.safe_dump({k: v for k, v in cfg.items() if not str(k).startswith("_")}, sort_keys=False),
        "```",
        "",
        "## Number lexicon",
        "",
        "```yaml",
        yaml.safe_dump({"entries": bundle["number_lexicon"]}, sort_keys=False),
        "```",
        "",
        "## Genre map",
        "",
        "```yaml",
        yaml.safe_dump(bundle["genre_map"], sort_keys=False),
        "```",
        "",
        "## Decisions made after seeing data, and earlier looks at the targets",
        "",
        decisions_log or "(config/decisions_log.md missing)",
        "",
        "## Guardrail",
        "",
        "No coherence score may be computed on T1 or T2 until this freeze file exists.",
        "Scoring targets is the `unblind` step.",
        "",
    ]
    plan.write_text("\n".join(lines), encoding="utf-8")
    (run_dir / "bundle.json").write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    (run_dir / "FROZEN").write_text(bundle_hash, encoding="utf-8")
    (run_dir / "UNBLINDED").unlink(missing_ok=True)
    return run_dir


def is_frozen(run_dir: Path) -> bool:
    return (run_dir / "FROZEN").exists()


def mark_unblinded(run_dir: Path) -> None:
    (run_dir / "UNBLINDED").write_text("unblinded\n", encoding="utf-8")
