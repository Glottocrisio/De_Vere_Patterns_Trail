from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from cipher_test.cipher import extract
from cipher_test.config import ROOT, load_config, load_genre_map, load_lexicon, load_menu, resolve_path
from cipher_test.corpus.dedup import drop_duplicates
from cipher_test.corpus.select import select_candidates
from cipher_test.corpus.strata import build_strata, target_lengths, word_count_ca
from cipher_test.engine import best_row, score_search_space, zmax_of
from cipher_test.freeze import freeze_run, is_frozen, mark_unblinded
from cipher_test.ingest.greg_pdf import ingest_greg_dir
from cipher_test.ingest.jsonl import load_jsonl, write_jsonl
from cipher_test.ingest.plaintext import ingest_plaintext_dir
from cipher_test.ingest.targets import t1_record, t2_record, target_records
from cipher_test.ingest.tei import ingest_tei_dir
from cipher_test.keys.gematria import gematria, letter_count
from cipher_test.keys.menus import key_search_space
from cipher_test.report.build import render_report
from cipher_test.seed import seed_everything
from cipher_test.stats.primary import holm, one_per_cluster_p, one_sided_rank_p
from cipher_test.stats.structural import analytic_rates, rate_with_cluster_ci
from cipher_test.tokenize import C_A, Convention, tokenize_record


def _cfg(args) -> dict[str, Any]:
    return load_config(getattr(args, "config", None))


def cmd_ingest(args) -> int:
    cfg = _cfg(args)
    raw = resolve_path(cfg, "raw")
    processed = resolve_path(cfg, "processed")
    reports = resolve_path(cfg, "reports")
    reports.mkdir(parents=True, exist_ok=True)
    recs: list = []
    recs.extend(target_records())
    pdf_dir = raw / "pdfs"
    if pdf_dir.exists():
        recs.extend(ingest_greg_dir(pdf_dir))
    tei_dir = raw / "tei"
    if tei_dir.exists():
        recs.extend(ingest_tei_dir(tei_dir, load_genre_map(cfg)))
    tcp_dir = raw / "tcp"
    if tcp_dir.exists():
        from cipher_test.ingest.tei import ingest_tcp_dir

        tcp_recs = ingest_tcp_dir(tcp_dir, load_genre_map(cfg), resolve_path(cfg, "interim") / "TCP.csv")
        print(f"EEBO-TCP paratexts: {len(tcp_recs)} from {len(list(tcp_dir.glob('*.xml')))} files")
        recs.extend(tcp_recs)
    jsonl_path = raw / "texts.jsonl"
    if jsonl_path.exists():
        recs.extend(load_jsonl(jsonl_path))
    pt_dir = raw / "plaintext"
    sidecar = raw / "plaintext_meta.csv"
    if pt_dir.exists():
        recs.extend(ingest_plaintext_dir(pt_dir, sidecar))

    # de-dup ids
    seen = set()
    uniq = []
    for r in recs:
        if r.id in seen:
            r.id = r.id + "_dup"
        seen.add(r.id)
        uniq.append(r)
    recs = uniq
    out = resolve_path(cfg, "texts_jsonl")
    write_jsonl(out, recs)

    # fixture checks (tokens/positions only — no coherence)
    t1 = t1_record()
    toks = tokenize_record(t1, C_A)
    ext = extract(toks, (6, 2, 4), start=0)
    t1_ok = (
        len(toks) == 30
        and ext.positions == [6, 8, 12, 18, 20, 24, 30]
        and [t.upper() for t in ext.message] == ["THESE", "SONNETS", "ALL", "BY", "EVER", "THE", "FORTH"]
        and ext.key_sum == 12
        and ext.exhaustion is True
        and ext.closure is False
    )
    t2 = t2_record()
    title_ok = letter_count("To the Reader.") == 11
    name_ok = letter_count("Ben Jonson") == 9
    g24 = (
        gematria("B", 24) == 2
        and gematria("I", 24) == 9
        and gematria("BI", 24) == 11
    )
    g26 = (
        gematria("B", 26) == 2
        and gematria("I", 26) == 9
        and gematria("BI", 26) == 11
    )
    fixture = {
        "T1": {
            "ok": t1_ok,
            "N": len(toks),
            "positions": ext.positions,
            "message": ext.message_str,
            "key_sum": ext.key_sum,
            "exhaustion": ext.exhaustion,
            "closure": ext.closure,
        },
        "T2": {
            "title_letter_count": letter_count(t2.title_as_printed),
            "ben_jonson_letters": letter_count(t2.author_attributed),
            "gematria_24_ok": g24,
            "gematria_26_ok": g26,
            "ok": title_ok and name_ok and g24 and g26,
        },
    }
    (processed / "fixture_check.json").write_text(json.dumps(fixture, indent=2), encoding="utf-8")

    # transcription diffs for T2 against any Greg extraction that looks like the poem
    diffs = ["# Transcription diffs", ""]
    diffs.append("T1 uses the spec reference transcription (not present in Greg drama bibliography).")
    diffs.append("")
    t2_body = " ".join(t2.body_text().split())
    found = None
    for r in recs:
        if r.is_target:
            continue
        blob = " ".join(r.body_text().split())
        if "This Figure" in blob and "gentle Shakespeare" in blob:
            found = r
            break
    if found is None:
        diffs.append("No Greg copy of T2 located for diffing. Reference transcription used as-is.")
    else:
        diffs.append(f"Greg record `{found.id}` compared to reference T2.")
        diffs.append("")
        diffs.append("Reference:")
        diffs.append(t2_body)
        diffs.append("")
        diffs.append("Dataset:")
        diffs.append(" ".join(found.body_text().split()))
        diffs.append("")
        if t2_body.lower() == " ".join(found.body_text().split()).lower():
            diffs.append("No material differences after whitespace normalisation.")
        else:
            diffs.append("Differences remain (Greg markup/lineation). Targets use the spec reference.")
    (reports / "transcription_diffs.md").write_text("\n".join(diffs) + "\n", encoding="utf-8")
    print(f"Wrote {len(recs)} records to {out}")
    print("T1 fixture", "PASS" if t1_ok else "FAIL", fixture["T1"])
    print("T2 fixture", "PASS" if fixture["T2"]["ok"] else "FAIL", fixture["T2"])
    return 0 if t1_ok and fixture["T2"]["ok"] else 1


def cmd_select_tcp(args) -> int:
    from cipher_test.corpus.tcp_fetch import select_tcp

    cfg = _cfg(args)
    ids = select_tcp(
        resolve_path(cfg, "interim") / "TCP.csv",
        resolve_path(cfg, "raw") / "tcp_manifest.csv",
        args.year_min,
        args.year_max,
        sample=args.sample,
        seed=int(cfg["seed"]),
    )
    print(f"Selected {len(ids)} TCP ids -> {resolve_path(cfg, 'raw') / 'tcp_manifest.csv'}")
    return 0


def cmd_fetch_tcp(args) -> int:
    from cipher_test.corpus.tcp_fetch import fetch_tcp

    cfg = _cfg(args)
    counts = fetch_tcp(resolve_path(cfg, "raw") / "tcp_manifest.csv", resolve_path(cfg, "raw") / "tcp")
    print(f"TCP fetch: {counts}")
    return 0


def cmd_controls(args) -> int:
    cfg = _cfg(args)
    recs = load_jsonl(resolve_path(cfg, "texts_jsonl"))
    targets = [r for r in recs if r.is_target]
    others = [r for r in recs if not r.is_target]
    genre_map = load_genre_map(cfg)
    lo, hi = cfg["date_range"]
    cands = select_candidates(others, genre_map, lo, hi, float(cfg.get("min_english_ratio", 0.10)))
    kept, dropped = drop_duplicates(cands, targets, threshold=float(cfg["dedup_jaccard"]))
    tmap = {t.id: t for t in targets}
    window = tuple(cfg["length_window"])
    strata = build_strata(kept, tmap, genre_map, window)
    lengths = target_lengths(tmap)
    reports = resolve_path(cfg, "reports")
    reports.mkdir(parents=True, exist_ok=True)
    processed = resolve_path(cfg, "processed")
    processed.mkdir(parents=True, exist_ok=True)

    rows = []
    for stratum, items in strata.items():
        for rec in items:
            n = word_count_ca(rec)
            rows.append(
                {
                    "id": rec.id,
                    "stratum": stratum,
                    "date": rec.date,
                    "genre": rec.genre,
                    "genre_evidence": rec.genre_evidence,
                    "layout_fidelity": rec.layout_fidelity,
                    "n_ca": n,
                    "source": rec.source,
                    "author_attributed": rec.author_attributed,
                    "title_as_printed": rec.title_as_printed,
                }
            )
    man_path = resolve_path(cfg, "controls_manifest")
    pd.DataFrame(rows).to_csv(man_path, index=False)
    # Near-duplicates dropped above. train-lm also excludes the TCP volumes of those that
    # duplicate a control, so a control's text never reaches the LM through a reprint.
    pd.DataFrame(dropped, columns=["id", "duplicate_of", "jaccard"]).to_csv(
        _duplicates_path(man_path), index=False
    )

    # sample 50 for review
    rng = np.random.default_rng(int(cfg["seed"]))
    sample = rows[:]
    rng.shuffle(sample)
    sample = sample[:50]
    lines = ["# Control sample for review (n=50)", "", "| id | stratum | date | genre | n | title |", "|---|---|---|---|---|---|"]
    for r in sample:
        title = (r["title_as_printed"] or "")[:60].replace("|", "/")
        lines.append(
            f"| {r['id']} | {r['stratum']} | {r['date']} | {r['genre']} | {r['n_ca']} | {title} |"
        )
    (reports / "control_sample_for_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    n1, n2 = len(strata["S1"]), len(strata["S2"])
    warn = []
    for name, n in [("S1", n1), ("S2", n2)]:
        if n < int(cfg["min_stratum_for_significance"]):
            warn.append(
                f"WARNING: {name} has only {n} texts (< {cfg['min_stratum_for_significance']}); "
                "cannot reach significance after Holm correction."
            )
    for w in warn:
        print(w)
    print(f"S1 n={n1}  S2 n={n2}  dropped_dups={len(dropped)}  N_T1={lengths.get('T1_sonnets_dedication')} N_T2={lengths.get('T2_to_the_reader')}")
    print(f"Wrote {man_path}")

    review_flag = reports / "control_review_flag.txt"
    interactive = bool(cfg.get("interactive_pause", True)) and sys.stdin.isatty() and not getattr(args, "yes", False)
    if interactive:
        print("Pause for human review of reports/control_sample_for_review.md")
        input("Press Enter to continue, or Ctrl+C to abort... ")
        review_flag.write_text("reviewed interactively\n", encoding="utf-8")
    else:
        review_flag.write_text("unattended: sample was not reviewed\n", encoding="utf-8")
        print("Unattended run: control sample was not reviewed.")
    return 0


def _load_manifest(cfg) -> pd.DataFrame:
    return pd.read_csv(resolve_path(cfg, "controls_manifest"))


def _duplicates_path(man_path: Path) -> Path:
    return man_path.with_name("controls_duplicates.csv")


def _volumes_duplicating_controls(cfg, manifest: pd.DataFrame) -> set[str]:
    """TCP volumes of records dropped as near-duplicates of a control (written by `controls`)."""
    path = _duplicates_path(resolve_path(cfg, "controls_manifest"))
    if not path.exists():
        return set()
    dups = pd.read_csv(path)
    hit = dups[dups["duplicate_of"].isin(set(manifest["id"])) & ~dups["id"].astype(str).str.startswith("Dataset")]
    return {str(i).split("_div")[0] for i in hit["id"]}


def _recs_by_id(cfg) -> dict:
    recs = load_jsonl(resolve_path(cfg, "texts_jsonl"))
    return {r.id: r for r in recs}


def cmd_train_lm(args) -> int:
    cfg = _cfg(args)
    if getattr(args, "max_tokens", None):
        cfg["lm_max_tokens"] = int(args.max_tokens)
    rng = seed_everything(int(cfg["seed"]))
    recs = load_jsonl(resolve_path(cfg, "texts_jsonl"))
    manifest = _load_manifest(cfg)
    control_ids = set(manifest["id"])
    target_ids = {r.id for r in recs if r.is_target}
    lo, hi = cfg["lm_date_range"]
    tcp_dir = resolve_path(cfg, "raw") / "tcp"
    if cfg.get("lm_source", "records") == "tcp" and tcp_dir.exists() and any(tcp_dir.glob("*.xml")):
        return _train_lm_tcp(cfg, rng, recs, manifest, target_ids, tcp_dir)
    pool = [
        r
        for r in recs
        if r.id not in control_ids
        and r.id not in target_ids
        and r.date is not None
        and lo <= r.date <= hi
    ]
    if len(pool) < 20:
        # fall back to all non-target, non-control regardless of date, then all non-target
        pool = [r for r in recs if r.id not in control_ids and r.id not in target_ids]
    if len(pool) < 10:
        pool = [r for r in recs if r.id not in target_ids]
    from cipher_test.coherence.train_lm import train_models, train_split

    train_docs, hold = train_split(pool, float(cfg["lm_holdout_frac"]), rng)
    run_root = resolve_path(cfg, "runs")
    lm_dir = run_root / "_lm"
    paths = train_models(
        train_docs,
        orders=[int(cfg["lm_order"]), int(cfg["lm_order_sensitivity"])],
        bos=bool(cfg["score_bos"]),
        eos=bool(cfg["score_eos"]),
        out_dir=lm_dir,
    )
    meta = {
        "n_pool": len(pool),
        "n_train": len(train_docs),
        "n_hold": len(hold),
        "train_ids": [r.id for r in train_docs],
        "hold_ids": [r.id for r in hold],
        "excluded_controls": sorted(control_ids),
        "excluded_targets": sorted(target_ids),
        "paths": {str(k): str(v) for k, v in paths.items()},
        "limitation": cfg["open_items"]["O4"]["dataset_identity"],
    }
    (lm_dir / "train_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (lm_dir / "holdout.jsonl").write_text(
        "\n".join(json.dumps(r.to_dict()) for r in hold), encoding="utf-8"
    )
    print(f"Trained KN models on {len(train_docs)} docs, holdout {len(hold)}")
    return 0


def _train_lm_tcp(cfg, rng, recs, manifest, target_ids, tcp_dir) -> int:
    """Train on whole EEBO-TCP volumes (PROTOCOL D1), excluding target and control volumes."""
    from cipher_test.coherence.lm_io import backend_of
    from cipher_test.coherence.train_lm import (
        iter_tcp_sentences,
        tcp_lm_plan,
        train_compact_models,
        train_models_from_sentences,
    )
    from cipher_test.ingest.tei import TARGET_TCP_IDS

    control_ids = set(manifest["id"])
    tcp_controls = manifest[manifest["source"].astype(str).str.startswith("EEBO-TCP")]["id"]
    control_volumes = {str(i).split("_div")[0] for i in tcp_controls}
    exclude = set(TARGET_TCP_IDS) | control_volumes | _volumes_duplicating_controls(cfg, manifest)
    lo, hi = cfg["lm_date_range"]
    backend = backend_of(cfg)
    max_tokens = int(cfg.get("lm_max_tokens", 2_000_000))
    train_paths, hold, hold_vols = tcp_lm_plan(
        tcp_dir,
        resolve_path(cfg, "interim") / "TCP.csv",
        (int(lo), int(hi)),
        exclude,
        float(cfg["lm_holdout_frac"]),
        rng,
    )
    used: list[str] = []
    sentences = iter_tcp_sentences(train_paths, max_tokens, used)
    lm_dir = resolve_path(cfg, "runs") / "_lm"
    orders = [int(cfg["lm_order"]), int(cfg["lm_order_sensitivity"])]
    print(f"Training {backend} KN models (orders {orders}, budget {max_tokens} tokens, holdout {len(hold_vols)} volumes) ...")
    types = None
    if backend == "compact":
        paths, n_tokens, types = train_compact_models(
            sentences, orders, bool(cfg["score_bos"]), bool(cfg["score_eos"]), lm_dir
        )
    else:
        sents = list(sentences)
        n_tokens = sum(len(x) for x in sents)
        paths = train_models_from_sentences(
            sents, orders=orders, bos=bool(cfg["score_bos"]), eos=bool(cfg["score_eos"]), out_dir=lm_dir
        )
    if not n_tokens:
        raise SystemExit("No TCP training text found in the LM date range.")
    print(f"Trained on {n_tokens} tokens from {len(used)} TCP volumes.")
    meta = {
        "source": "EEBO-TCP full text",
        "backend": backend,
        "max_tokens": max_tokens,
        "ngram_types": types,
        "n_tokens": n_tokens,
        "train_ids": used,
        "hold_ids": hold_vols,
        "excluded_controls": sorted(control_ids | control_volumes),
        "excluded_targets": sorted(target_ids | set(TARGET_TCP_IDS)),
        "paths": {str(k): str(v) for k, v in paths.items()},
    }
    (lm_dir / "train_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (lm_dir / "holdout.jsonl").write_text(
        "\n".join(json.dumps(r.to_dict()) for r in hold), encoding="utf-8"
    )
    (lm_dir / "PROXY_WEAK").unlink(missing_ok=True)
    print(f"Trained KN models on {len(used)} volumes, holdout {len(hold_vols)} volumes")
    return 0


def cmd_validate_lm(args) -> int:
    cfg = _cfg(args)
    rng = seed_everything(int(cfg["seed"]) + 1)
    from cipher_test.coherence.lm_io import backend_of, load_lm
    from cipher_test.coherence.validate import contiguous_vs_random_auc

    lm_dir = resolve_path(cfg, "runs") / "_lm"
    # The approximate scorer exists only in the dict model.
    backend = "dict" if args.scorer == "approx" else backend_of(cfg)
    lm = load_lm(lm_dir, int(cfg["lm_order"]), backend)
    hold_path = lm_dir / "holdout.jsonl"
    hold = []
    if hold_path.exists():
        hold = load_jsonl(hold_path)
    n_samples = int(args.samples or cfg.get("lm_auc_samples", 200))
    auc_min = float(cfg.get("lm_auc_min", 0.80))
    gate_lengths = [int(x) for x in cfg.get("lm_gate_lengths", [7])]
    scorer = args.scorer
    aucs = contiguous_vs_random_auc(
        hold,
        lm,
        rng,
        lengths=list(range(4, 11)),
        n_pos=n_samples,
        n_neg=n_samples,
        bos=bool(cfg["score_bos"]),
        eos=bool(cfg["score_eos"]),
        kind=scorer,
    )
    meta = {"backend": backend, "scorer": scorer, "samples_per_class": n_samples, "auc_min": auc_min,
            "gate_lengths": gate_lengths, "n_holdout_docs": len(hold), "lm_order": int(cfg["lm_order"])}
    print("AUC by L:", {k: round(v, 4) for k, v in aucs.items()})
    if scorer != "modified" or args.samples:
        # Comparison runs: report, but leave the gate files (used by the pipeline) alone.
        tag = f"{backend}_{scorer}_n{n_samples}"
        (lm_dir / f"proxy_auc_{tag}.json").write_text(
            json.dumps({"meta": meta, "auc": {str(k): v for k, v in aucs.items()}}, indent=2), encoding="utf-8"
        )
        print(f"Comparison run ({tag}); gate files not updated.")
        return 0
    (lm_dir / "proxy_auc.json").write_text(json.dumps({str(k): v for k, v in aucs.items()}, indent=2), encoding="utf-8")
    (lm_dir / "proxy_auc_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    failing = {L: aucs.get(L, float("nan")) for L in gate_lengths}
    failing = {L: a for L, a in failing.items() if a != a or a < auc_min}
    (lm_dir / "PROXY_WEAK").unlink(missing_ok=True)
    if failing:
        print(
            f"STOP/REPORT: proxy AUC below {auc_min} at L = {sorted(failing)} ({failing}). "
            "The proxy cannot detect coherence reliably; a negative result would be uninformative."
        )
        (lm_dir / "PROXY_WEAK").write_text(json.dumps({str(k): v for k, v in failing.items()}), encoding="utf-8")
    else:
        print(f"PASS: proxy AUC >= {auc_min} at every gate length {gate_lengths}.")
    return 0


def cmd_freeze(args) -> int:
    cfg = _cfg(args)
    run_dir = freeze_run(cfg, getattr(args, "run_id", None))
    missing = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))["files_missing"]
    if missing:
        print(f"WARNING: not found, so not locked with the plan: {', '.join(missing)}")
    print(f"Frozen {run_dir}")
    return 0


def _claimed_key(cfg: dict[str, Any], target: str) -> tuple[int, ...]:
    """Skip-count key claimed for a target ("T1" or "T2"), read from config ``claimed``.

    For T2 this is the skip sequence 11-9. The third key number, 2, is a
    multiplier ((11 + 9) x 2 = 40 metrical feet) and is not part of the skip cycle.
    """
    return tuple(int(k) for k in cfg["claimed"][target]["key"])


def _key_label(key: tuple[int, ...] | list[int]) -> str:
    return "-".join(str(k) for k in key)


def _claimed_unit(cfg: dict[str, Any], target: str) -> str:
    return str(cfg["claimed"][target].get("counting_unit", "words"))


def _published_conventions(cfg: dict[str, Any], target: str) -> list[Convention]:
    """Splittings of the target's published reading(s), config ``claimed.<T>.conventions``.

    The fixed arm's statistic uses these for the target and every control alike (PROTOCOL
    "Review of 2026-12-16", point 2). Without the setting: all 16 mirror splittings.
    """
    from cipher_test.keys.menus import conventions_for_menu
    from cipher_test.tokenize import mirror_conventions

    spec = cfg["claimed"][target].get("conventions")
    return conventions_for_menu({"conventions": spec}) if spec else mirror_conventions()


def _published_names(cfg: dict[str, Any], target: str) -> set[str]:
    return {c.name for c in _published_conventions(cfg, target)}


def _fixed_conventions(cfg: dict[str, Any], target: str, every: bool = False) -> list[Convention]:
    """Splittings to score in the fixed arm: the published ones, then (``every``) the other mirror ones.

    Published first, so when two splittings give the same tokens on a text, the row kept
    carries the published name and the published filter in the report still finds it.
    """
    from cipher_test.tokenize import mirror_conventions

    pub = _published_conventions(cfg, target)
    return pub + [c for c in mirror_conventions() if c not in pub] if every else pub


# Arms of the main analysis (PROTOCOL §2a). orders: every order of the target's published key
# numbers, the same for every text; fixed: the claimed key alone; derived: keys read off each
# text's own printing. Control rows carry the arm in ``source`` ("orders", "fixed"; the derived
# arm's rows carry their template, KT1 / KT2 / broad).
ARMS = ("orders", "fixed", "derived")
ARM_SEED = {"derived": 0, "fixed": 1, "orders": 2}  # stable per-arm seeds (power)
ARM_NAME = {"orders": "key-orders", "fixed": "fixed", "derived": "derived"}  # display names


def _key_orders(cfg: dict[str, Any], target: str) -> list[tuple[int, ...]]:
    """Every order of a target's published key numbers (config ``key_orders``).

    ``numbers`` taken ``lengths`` at a time: T1, the 6 orders of 6, 2, 4; T2, the 12 orders of two or
    three of 2, 9, 11. No systematic search for the keys is reported, so each target is charged for
    every order of its numbers. Every control of the target's stratum gets the same keys.
    """
    from itertools import permutations

    spec = (cfg.get("key_orders") or {}).get(target)
    if not spec:
        raise ValueError(f"config key_orders has no entry for {target!r}")
    nums = [int(x) for x in spec["numbers"]]
    keys: list[tuple[int, ...]] = []
    for L in spec.get("lengths") or [len(nums)]:
        for k in permutations(nums, int(L)):
            if k not in keys:
                keys.append(k)
    if _claimed_key(cfg, target) not in keys:
        raise ValueError(f"key_orders for {target} must include the claimed key {_claimed_key(cfg, target)}")
    return keys


def _orders_phrase(cfg: dict[str, Any], target: str) -> str:
    """'6 orders of 6, 2, 4' / '12 orders of 2, 9, 11' (prose)."""
    nums = ", ".join(str(int(n)) for n in cfg["key_orders"][target]["numbers"])
    return f"{len(_key_orders(cfg, target))} orders of {nums}"


def _orders_label(cfg: dict[str, Any], target: str) -> str:
    """Table label of the key-orders arm: 'every order of 6, 2, 4 (6 keys)'."""
    nums = ", ".join(str(int(n)) for n in cfg["key_orders"][target]["numbers"])
    return f"every order of {nums} ({len(_key_orders(cfg, target))} keys)"


def _arm_rows(df: pd.DataFrame, arm: str) -> pd.DataFrame:
    """Control rows of one arm: key-orders and fixed by ``source``; derived is every other source."""
    if df.empty or "source" not in df.columns:
        return df
    if arm in ("orders", "fixed"):
        return df[df["source"] == arm]
    return df[~df["source"].isin(("orders", "fixed"))]


def _feet_null(cfg: dict[str, Any]) -> str:
    return str(cfg.get("feet_null", "matched"))


def _units_for(cfg: dict[str, Any], stratum: str) -> list[str]:
    """Counting units of a stratum's tests, for its texts and its target alike (PROTOCOL O7)."""
    units = (cfg.get("counting_units") or {}).get(stratum)
    if not units:
        raise ValueError(f"config counting_units has no entry for stratum {stratum!r}")
    return [str(u) for u in units]


def _scored_units(cfg: dict[str, Any], stratum: str) -> list[str]:
    """Units scored in `run` and `unblind`: the test units plus ``sensitivity_units``, which feed
    sensitivity rows only and never a statistic."""
    extra = [str(u) for u in ((cfg.get("sensitivity_units") or {}).get(stratum) or [])]
    units = _units_for(cfg, stratum)
    return units + [u for u in extra if u not in units]


STRATUM_OF = {"T1": "S1", "T2": "S2"}


def _attested(rec, lexicon, cfg: dict[str, Any]) -> set[int]:
    from cipher_test.keys.templates import attested_values

    n = int((cfg.get("structural") or {}).get("multiplier_min_sources", 1))
    return attested_values(rec, lexicon, min_sources=n)


def _score_fixed(rec, key, unit, lexicon, lm, rng, cfg, source, conventions):
    """Score one claimed key on one text under ``conventions`` (see _fixed_conventions), in one unit."""
    return _score_family(rec, [key], unit, lexicon, lm, rng, cfg, source, conventions)


def _family_items(rec, keys, conventions, source):
    from cipher_test.keys.menus import SearchItem
    from cipher_test.tokenize import unique_conventions_for

    convs = unique_conventions_for(rec, conventions)
    return [SearchItem(key=tuple(k), convention=c, start=0, direction="forward", source=source)
            for k in keys for c in convs]


def _score_family(rec, keys, unit, lexicon, lm, rng, cfg, source, conventions, cache=None):
    """Score every key in ``keys`` on one text under ``conventions``, in one unit.

    ``cache`` may be shared across units and keys of one text: the null of a string depends only
    on the text, splitting, unit, length and part-word mix, never on the key.
    """
    items = _family_items(rec, keys, conventions, source)
    return score_search_space(
        rec,
        items,
        lm,
        rng,
        min_len=int(cfg["min_len"]),
        null_draws=int(cfg["null_draws"]),
        bos=bool(cfg["score_bos"]),
        eos=bool(cfg["score_eos"]),
        counting_unit=unit,
        closure_alt_enabled=bool(cfg["open_items"]["O2"]["closure_alt_enabled"]),
        cache={} if cache is None else cache,
        score=True,
        attested=_attested(rec, lexicon, cfg),
        feet_null=_feet_null(cfg),
    )


def _score_orders(rec, target, stratum, lexicon, lm, rng, cfg, units=None):
    """The key-orders arm on one text: every order of the target's key numbers, under the
    splittings of the target's published reading(s), in ``units`` (default: the stratum's scored
    units, sensitivity units included). Returns (rows, K_tried); K_tried counts the test units only."""
    keys, convs = _key_orders(cfg, target), _published_conventions(cfg, target)
    units = list(units) if units else _scored_units(cfg, stratum)
    cache: dict = {}
    rows = []
    for unit in units:
        rows.extend(_score_family(rec, keys, unit, lexicon, lm, rng, cfg, "orders", convs, cache))
    return rows, len(_family_items(rec, keys, convs, "orders")) * len(_units_for(cfg, stratum))


def _latest_run(cfg) -> Path:
    runs = resolve_path(cfg, "runs")
    dirs = [p for p in runs.iterdir() if p.is_dir() and (p / "FROZEN").exists()]
    if not dirs:
        raise SystemExit("No frozen run found. Run `python -m cipher_test freeze` first.")
    return sorted(dirs, key=lambda p: p.name)[-1]


def _run_dir(cfg, run_id: str | None) -> Path:
    if run_id:
        return resolve_path(cfg, "runs") / run_id
    return _latest_run(cfg)


def _score_records(
    recs,
    menu,
    lexicon,
    lm,
    rng,
    cfg,
    counting_unit="words",
    score=True,
    units=None,
    k_units=None,
):
    """Score each record's derived search space in every counting unit.

    ``K_tried`` counts (key, convention) pairs summed over ``k_units`` (default: ``units``), i.e.
    the multiplicity each text was given in its tests; sensitivity units are scored, not counted.
    """
    units = list(units) if units else [counting_unit]
    n_k = len(k_units) if k_units else len(units)
    rows = []
    cache = {}
    k_tried = {}
    for rec in recs:
        items = key_search_space(rec, menu, lexicon)
        attested = _attested(rec, lexicon, cfg)
        k_tried[rec.id] = len(items) * n_k
        for unit in units:
            scored = score_search_space(
                rec,
                items,
                lm if score else None,
                rng,
                min_len=int(cfg["min_len"]),
                null_draws=int(cfg["null_draws"]),
                bos=bool(cfg["score_bos"]),
                eos=bool(cfg["score_eos"]),
                counting_unit=unit,
                closure_alt_enabled=bool(cfg["open_items"]["O2"]["closure_alt_enabled"]),
                cache=cache,
                score=score,
                attested=attested,
                feet_null=_feet_null(cfg),
            )
            rows.extend(scored)
    return rows, k_tried


def cmd_run(args) -> int:
    cfg = _cfg(args)
    run_dir = _run_dir(cfg, getattr(args, "run_id", None))
    if not is_frozen(run_dir):
        raise SystemExit("Run is not frozen.")
    rng = seed_everything(int(cfg["seed"]) + 2)
    from cipher_test.coherence.lm_io import backend_of, load_lm

    menu_name = getattr(args, "menu", None) or "mirror"
    arm = _arm_choice(getattr(args, "arm", None))
    menu = load_menu(menu_name, cfg)
    lexicon = load_lexicon(cfg)
    recs = _recs_by_id(cfg)
    man = _load_manifest(cfg)
    lm = load_lm(resolve_path(cfg, "runs") / "_lm", int(cfg["lm_order"]), backend_of(cfg))
    all_rows = []
    k_tried = {}
    k_orders = {}
    if arm in {"derived", "all"}:
        for stratum in ("S1", "S2"):
            ids = list(man.loc[man["stratum"] == stratum, "id"])
            subset = [recs[i] for i in ids if i in recs]
            units = _scored_units(cfg, stratum)
            print(f"Scoring derived {stratum} n={len(subset)} menu={menu_name} units={units}")
            rows, kt = _score_records(subset, menu, lexicon, lm, rng, cfg, units=units,
                                      k_units=_units_for(cfg, stratum))
            all_rows.extend(rows)
            k_tried.update(kt)

    if arm in {"fixed", "all"}:
        # The claimed rule exactly as stated: claimed key in the claimed counting unit.
        for stratum, target in (("S1", "T1"), ("S2", "T2")):
            key, unit = _claimed_key(cfg, target), _claimed_unit(cfg, target)
            ids = list(man.loc[man["stratum"] == stratum, "id"])
            subset = [recs[i] for i in ids if i in recs]
            print(f"Scoring fixed {stratum} key={key} unit={unit}")
            convs = _fixed_conventions(cfg, target, every=True)
            for rec in subset:
                all_rows.extend(_score_fixed(rec, key, unit, lexicon, lm, rng, cfg, "fixed", convs))

    if arm in {"orders", "all"}:
        # Every order of each target's key numbers, the same for every control.
        # Scored last, so the derived and fixed arms draw the same random numbers as before.
        for stratum, target in (("S1", "T1"), ("S2", "T2")):
            ids = list(man.loc[man["stratum"] == stratum, "id"])
            subset = [recs[i] for i in ids if i in recs]
            print(f"Scoring key orders {stratum} n={len(subset)} keys={len(_key_orders(cfg, target))} "
                  f"units={_scored_units(cfg, stratum)}", flush=True)
            for rec in subset:
                rows, k = _score_orders(rec, target, stratum, lexicon, lm, rng, cfg)
                all_rows.extend(rows)
                k_orders[rec.id] = k

    df = pd.DataFrame([r.to_dict() for r in all_rows])
    df.to_parquet(run_dir / "control_scores.parquet", index=False)
    (run_dir / "k_tried.json").write_text(json.dumps(k_tried, indent=2), encoding="utf-8")
    (run_dir / "k_tried_orders.json").write_text(json.dumps(k_orders, indent=2), encoding="utf-8")
    print(f"Wrote {len(df)} control rows to {run_dir}")
    return 0


def _arm_choice(arm: str | None) -> str:
    """--arm value: one arm, or all of them ("both" is the older spelling of "all")."""
    return "all" if arm in (None, "both", "all") else str(arm)


def cmd_unblind(args) -> int:
    cfg = _cfg(args)
    run_dir = _run_dir(cfg, getattr(args, "run_id", None))
    if not is_frozen(run_dir):
        raise SystemExit("Run is not frozen.")
    rng = seed_everything(int(cfg["seed"]) + 3)
    from cipher_test.coherence.lm_io import backend_of, load_lm

    lexicon = load_lexicon(cfg)
    menu = load_menu("mirror", cfg)
    recs = _recs_by_id(cfg)
    lm = load_lm(resolve_path(cfg, "runs") / "_lm", int(cfg["lm_order"]), backend_of(cfg))
    # Each target gets exactly the units of its stratum (PROTOCOL O7).
    rows, kt = [], {}
    for rec, stratum in ((recs["T1_sonnets_dedication"], "S1"), (recs["T2_to_the_reader"], "S2")):
        r, k = _score_records([rec], menu, lexicon, lm, rng, cfg, units=_scored_units(cfg, stratum),
                              k_units=_units_for(cfg, stratum))
        rows.extend(r)
        kt.update(k)
    # claimed keys in their claimed units, under every mirror convention
    claimed = []
    for rec, target in ((recs["T1_sonnets_dedication"], "T1"), (recs["T2_to_the_reader"], "T2")):
        claimed.extend(
            _score_fixed(rec, _claimed_key(cfg, target), _claimed_unit(cfg, target), lexicon, lm, rng, cfg, "claimed",
                         _fixed_conventions(cfg, target, every=True))
        )
    # every order of the key numbers, as every control of the stratum got them
    orders_rows, k_rep = [], {}
    for rec, target, stratum in ((recs["T1_sonnets_dedication"], "T1", "S1"), (recs["T2_to_the_reader"], "T2", "S2")):
        r, k = _score_orders(rec, target, stratum, lexicon, lm, rng, cfg)
        orders_rows.extend(r)
        k_rep[rec.id] = k
    pd.DataFrame([r.to_dict() for r in rows]).to_parquet(run_dir / "target_derived.parquet", index=False)
    pd.DataFrame([r.to_dict() for r in claimed]).to_parquet(run_dir / "target_claimed.parquet", index=False)
    pd.DataFrame([r.to_dict() for r in orders_rows]).to_parquet(run_dir / "target_orders.parquet", index=False)
    for name, new in (("k_tried.json", kt), ("k_tried_orders.json", k_rep)):
        kt_path = run_dir / name
        existing = json.loads(kt_path.read_text(encoding="utf-8")) if kt_path.exists() else {}
        existing.update(new)
        kt_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    mark_unblinded(run_dir)
    print("Unblinded targets.")
    return 0


TARGET_OF = {"S1": "T1", "S2": "T2"}
TARGET_ID = {"T1": "T1_sonnets_dedication", "T2": "T2_to_the_reader"}


def _pn_path(run_dir: Path) -> Path:
    return run_dir / "power_negative.json"


def _pn_update(run_dir: Path, section: str, value, deviations: list[str]) -> None:
    """Write one section of power_negative.json, keeping the other sections."""
    path = _pn_path(run_dir)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[section] = value
    devs = [d for d in data.get("deviations", []) if not d.startswith(section + ":")]
    data["deviations"] = devs + [f"{section}: {d}" for d in deviations]
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def _stat_by_text(df: pd.DataFrame, ids: set[str]) -> dict[str, float]:
    sub = df[df["text_id"].isin(ids) & df["z"].notna() & (~df["dropped_short"])]
    return {tid: float(g["z"].max()) for tid, g in sub.groupby("text_id")}


def _null_draws_arg(cfg, args) -> tuple[int, list[str]]:
    spec = int(cfg["null_draws"])
    r = int(getattr(args, "null_draws", None) or spec)
    return r, ([f"null_draws={r} (spec {spec})"] if r < spec else [])


def _arm_control_rows(cfg, controls: pd.DataFrame, arm: str, target: str) -> pd.DataFrame:
    """Control rows that make an arm's statistic: rows in the stratum's test units (sensitivity
    units left out), and in the key-orders and fixed arms only the splittings of the target's
    published reading(s)."""
    rows = _arm_rows(controls, arm)
    if not rows.empty and "unit" in rows.columns:
        rows = rows[rows["unit"].isin(_units_for(cfg, STRATUM_OF[target]))]
    if arm in ("orders", "fixed") and not rows.empty:
        rows = rows[rows["convention"].isin(_published_names(cfg, target))]
    return rows


def _arm_statistic(cfg, arm, target, stratum, menu, lexicon, lm, rng, run_cfg):
    """rec -> the arm's statistic on that text (its best z), as the main analysis computes it."""
    if arm == "derived":
        units = _units_for(cfg, stratum)

        def statistic(rec):
            rows, _ = _score_records([rec], menu, lexicon, lm, rng, run_cfg, units=units)
            return zmax_of(rows)
    elif arm == "fixed":
        key, unit, pub = _claimed_key(cfg, target), _claimed_unit(cfg, target), _published_conventions(cfg, target)

        def statistic(rec):
            return zmax_of(_score_fixed(rec, key, unit, lexicon, lm, rng, run_cfg, "fixed", pub))
    elif arm == "orders":
        def statistic(rec):
            return zmax_of(_score_orders(rec, target, stratum, lexicon, lm, rng, run_cfg,
                                         units=_units_for(cfg, stratum))[0])
    else:
        raise ValueError(f"unknown arm {arm!r}")
    return statistic


def _plant_items(cfg, arm, target, rec, menu, lexicon):
    """Where a power trial may plant its phrase: a key of the host's own derived search (derived
    arm), or the claimed key under the published splittings (fixed and key-orders arms: the planted
    phrase sits where the claimed string sits on the target)."""
    if arm == "derived":
        return key_search_space(rec, menu, lexicon)
    return _family_items(rec, [_claimed_key(cfg, target)], _published_conventions(cfg, target), arm)


def cmd_power(args) -> int:
    """Positive control (README §8.5) on the controls of a frozen run, after `run`."""
    cfg = _cfg(args)
    run_dir = _run_dir(cfg, getattr(args, "run_id", None))
    if not is_frozen(run_dir):
        raise SystemExit("Run is not frozen.")
    scores_path = run_dir / "control_scores.parquet"
    if not scores_path.exists():
        raise SystemExit("No control_scores.parquet: run `cipher-test run` first (power needs the control statistics).")
    from cipher_test.coherence.lm_io import backend_of, load_lm
    from cipher_test.keys.menus import SearchItem
    from cipher_test.stats.power import host_items, phrase_docs, power_at_length

    pcfg = cfg.get("power") or {}
    lengths = [int(x) for x in (args.lengths or pcfg.get("phrase_lengths", [4, 5, 6, 7, 8, 9, 10]))]
    n_plant = int(args.n_plant or pcfg.get("n_plant", 40))
    alpha = float(pcfg.get("alpha", cfg["alpha"]))
    null_draws, deviations = _null_draws_arg(cfg, args)
    spec_n = int(pcfg.get("n_plant", 40))
    if n_plant < spec_n:
        deviations.append(f"n_plant={n_plant} (spec {spec_n})")
    run_cfg = dict(cfg, null_draws=null_draws)
    strata = [args.stratum] if args.stratum else ["S1", "S2"]
    arms = list(ARMS) if _arm_choice(args.arm) == "all" else [args.arm]

    lm = load_lm(resolve_path(cfg, "runs") / "_lm", int(cfg["lm_order"]), backend_of(cfg))
    docs = phrase_docs(load_jsonl(resolve_path(cfg, "runs") / "_lm" / "holdout.jsonl"))
    menu, lexicon = load_menu("mirror", cfg), load_lexicon(cfg)
    recs, man = _recs_by_id(cfg), _load_manifest(cfg)
    controls = pd.read_parquet(scores_path)
    rng = seed_everything(int(cfg["seed"]) + 4)

    out = {}
    for si, stratum in enumerate(strata):
        target = TARGET_OF[stratum]
        ids = set(man.loc[man["stratum"] == stratum, "id"])
        unit = _claimed_unit(cfg, target)  # the message is planted in the target's own unit
        res = {"n_controls": len(ids), "plant_unit": unit}
        for arm in arms:
            reference = _stat_by_text(_arm_control_rows(cfg, controls, arm, target), ids)
            statistic = _arm_statistic(cfg, arm, target, stratum, menu, lexicon, lm, rng, run_cfg)
            items_of = {cid: _plant_items(cfg, arm, target, recs[cid], menu, lexicon) for cid in reference}
            curve = {}
            for L in lengths:
                hosts = {cid: (recs[cid], host_items(items_of[cid], recs[cid], unit, L)) for cid in reference}
                row = power_at_length(
                    hosts, reference, L, unit, n_plant, docs, statistic,
                    alpha=alpha, seed=[int(cfg["seed"]), 4, si, ARM_SEED[arm]],
                )
                curve[str(L)] = row
                print(f"power {stratum} {arm} L={L}: hosts={row['hosts']} n_ref={row['n_ref']} "
                      f"tried={row['tried']} detected={row['detected']} rate={row['rate']}", flush=True)
            res[arm] = {"n_with_statistic": len(reference), "curve": curve}
        out[stratum] = res
    out["meta"] = {"alpha": alpha, "n_plant": n_plant, "null_draws": null_draws, "lengths": lengths,
                   "phrase_source": "LM held-out volumes (runs/_lm/holdout.jsonl)",
                   "primary_arm": _primary_arms(cfg)}
    _pn_update(run_dir, "power", out, deviations)
    print(f"Wrote power to {_pn_path(run_dir)}")
    return 0


def cmd_negative(args) -> int:
    """Negative controls: shuffled targets (after freeze) and other keys (after unblind)."""
    cfg = _cfg(args)
    run_dir = _run_dir(cfg, getattr(args, "run_id", None))
    if not is_frozen(run_dir):
        raise SystemExit("Run is not frozen.")
    from cipher_test.coherence.lm_io import backend_of, load_lm
    from cipher_test.stats.negative import (
        keys_of_form, other_keys_summary, permuted_record, score_keys, summarise,
    )
    from cipher_test.tokenize import unique_conventions_for

    ncfg = cfg.get("negative") or {}
    null_draws, deviations = _null_draws_arg(cfg, args)
    run_cfg = dict(cfg, null_draws=null_draws)
    arms = ["shuffled", "other_keys"] if args.arm == "both" else [args.arm.replace("-", "_")]
    unblinded = (run_dir / "UNBLINDED").exists()
    if "other_keys" in arms and not unblinded:
        if args.arm != "both":
            raise SystemExit("The other-keys arm scores the claimed key on the real target: run `unblind` first.")
        print("Skipping other keys: the run is not unblinded yet (it scores the claimed key on the target).")
        arms.remove("other_keys")
    lm = load_lm(resolve_path(cfg, "runs") / "_lm", int(cfg["lm_order"]), backend_of(cfg))
    menu, lexicon, recs = load_menu("mirror", cfg), load_lexicon(cfg), _recs_by_id(cfg)
    seed = int(cfg["seed"])

    if "shuffled" in arms:
        n_perm = int(args.permutations or ncfg.get("permutations", 1000))
        spec = int(ncfg.get("permutations", 1000))
        devs = list(deviations) + ([f"permutations={n_perm} (spec {spec})"] if n_perm < spec else [])
        section = {}
        primary = _primary_arms(cfg)
        for ti, (h, target, stratum) in enumerate((("H1", "T1", "S1"), ("H2", "T2", "S2"))):
            rec = recs[TARGET_ID[target]]
            arm = primary[h]  # each shuffle gets the target's primary statistic
            # one line per permutation, so a stopped run resumes where it left off
            ck = run_dir / f"negative_shuffled_{target}.jsonl"
            done = {}
            if ck.exists():
                for line in ck.read_text(encoding="utf-8").splitlines():
                    row = json.loads(line)
                    if row.get("null_draws") == null_draws and row.get("arm", "derived") == arm:
                        done[int(row["k"])] = row["zmax"]
            with ck.open("a", encoding="utf-8") as fh:
                for k in range(n_perm):
                    if k in done:
                        continue
                    prng = np.random.default_rng([seed, 5, ti, k])
                    perm = permuted_record(rec, prng, tag=f"perm{k}")
                    statistic = _arm_statistic(cfg, arm, target, stratum, menu, lexicon, lm, prng, run_cfg)
                    done[k] = statistic(perm)
                    fh.write(json.dumps({"k": k, "zmax": done[k], "null_draws": null_draws, "arm": arm}) + "\n")
                    fh.flush()
                    if (k + 1) % 50 == 0:
                        print(f"shuffled {target}: {k + 1}/{n_perm}", flush=True)
            vals = [done[k] for k in range(n_perm)]
            summary = summarise(vals)
            summary["no_key"] = sum(v is None for v in vals)
            summary["zmax"] = vals
            summary["arm"] = arm
            section[TARGET_ID[target]] = summary
            print(f"shuffled {target}: n={summary.get('n')} mean={summary.get('mean')} p95={summary.get('p95')}")
        _pn_update(run_dir, "negative_perm", section, devs)

    if "other_keys" in arms:
        lo, hi = int(ncfg.get("key_min", 1)), int(ncfg.get("key_max", 30))
        section = {}
        for ti, target in enumerate(("T1", "T2")):
            rec = recs[TARGET_ID[target]]
            claimed, unit = _claimed_key(cfg, target), _claimed_unit(cfg, target)
            keys = keys_of_form(len(claimed), lo, hi)
            convs = unique_conventions_for(rec, _published_conventions(cfg, target))
            per_key = score_keys(
                rec, keys, convs, unit, lm, np.random.default_rng([seed, 6, ti]),
                min_len=int(cfg["min_len"]), null_draws=null_draws,
                bos=bool(cfg["score_bos"]), eos=bool(cfg["score_eos"]), feet_null=_feet_null(cfg),
            )
            summary = other_keys_summary(per_key, claimed)
            summary.update({"unit": unit, "key_range": [lo, hi], "n_keys": len(keys), "conventions": len(convs)})
            section[TARGET_ID[target]] = summary
            print(f"other keys {target}: {summary['all'].get('n')} keys scored, "
                  f"{summary['all'].get('keys_at_or_above_claimed')} at or above the claimed key")
        _pn_update(run_dir, "other_keys", section, deviations)
    print(f"Wrote negative controls to {_pn_path(run_dir)}")
    return 0


def _fmt(x, nd=3):
    if x is None or (isinstance(x, float) and x != x):
        return "NA"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def _fmt_key(k) -> str:
    if k is None:
        return ""
    if hasattr(k, "tolist"):
        k = k.tolist()
    if isinstance(k, str):
        return k
    try:
        return "-".join(str(int(x)) for x in k)
    except Exception:
        return str(k)


def _primary_arms(cfg) -> dict[str, str]:
    """Primary arm per hypothesis (config ``primary_arm``); derived for both if unset."""
    arms = {"H1": "derived", "H2": "derived"}
    arms.update({str(k): str(v) for k, v in (cfg.get("primary_arm") or {}).items()})
    bad = {h: a for h, a in arms.items() if a not in ARMS}
    if bad:
        raise SystemExit(f"primary_arm must be one of {', '.join(ARMS)}: {bad}")
    return arms


def _arm_order(primary: str) -> list[str]:
    """The primary arm first, then the supporting arms."""
    return [primary] + [a for a in ARMS if a != primary]


def _target_L(cfg, target: str) -> int:
    """Length of the target's claimed string in its claimed unit (T2: 4 feet; power plants count feet)."""
    c = cfg["claimed"][target]
    if c.get("claimed_positions"):
        return len(c["claimed_positions"])
    return len((c.get("message_ca") or c.get("message") or "").replace(",", " ").split())


def _power_text(cfg, pn: dict) -> str:
    power = pn.get("power") or {}
    if not power:
        return "Power curve not stored for this run (`cipher-test power`)."
    meta = power.get("meta", {})
    alpha = meta.get("alpha", cfg["alpha"])
    arms = meta.get("primary_arm") or _primary_arms(cfg)
    out = [
        f"Planted natural phrases from the LM's held-out volumes ({meta.get('n_plant')} per length; "
        f"detected = rank p <= {alpha} against the other controls; Holm column: p <= {alpha / 2}). "
        f"The inconclusive rule reads the Holm column: the smaller of the two p-values must clear {alpha / 2}."
    ]
    for h, stratum, target in (("H1", "S1", "T1"), ("H2", "S2", "T2")):
        res = power.get(stratum)
        if not res:
            continue
        L_t = _target_L(cfg, target)
        primary_arm = arms.get(h, "derived")
        for arm in _arm_order(primary_arm):
            a = res.get(arm)
            if not a:
                continue
            role = "primary" if arm == primary_arm else "supporting"
            out += ["", f"**{stratum}, {ARM_NAME.get(arm, arm)} arm, {role}** (planted in {res.get('plant_unit')}; "
                        f"{a.get('n_with_statistic')} of {res.get('n_controls')} controls have a statistic):", "",
                    "| L | hosts | tried | detected | power | power (Holm) | note |", "|---|---|---|---|---|---|---|"]
            for L, row in a.get("curve", {}).items():
                mark = " (target)" if int(L) == L_t else ""
                out.append(f"| {L}{mark} | {row.get('hosts')} | {row.get('tried')} | {row.get('detected')} | "
                           f"{_fmt(row.get('rate'))} | {_fmt(row.get('rate_holm_first'))} | {row.get('note', '')} |")
            row_t = a.get("curve", {}).get(str(L_t))
            rate_t = row_t.get("rate_holm_first") if row_t else None
            if rate_t is not None and rate_t < 0.80:
                if role == "primary":
                    out += ["", f"Power at {target}'s L = {L_t} is {_fmt(rate_t)} at p <= {alpha / 2} (< 0.80): a "
                                f"non-significant {h} result is **inconclusive**, not negative."]
                else:
                    out += ["", f"Supporting arm: power at {target}'s L = {L_t} is {_fmt(rate_t)} at p <= {alpha / 2}."]
    devs = [d for d in pn.get("deviations", []) if d.startswith("power")]
    if devs:
        out += ["", "Deviations: " + "; ".join(devs) + "."]
    return "\n".join(out)


def _negative_text(pn: dict, z_t: dict) -> str:
    out = []
    perm = pn.get("negative_perm") or {}
    if perm:
        arms = ", ".join(f"{tid}: {ARM_NAME.get(row.get('arm', 'derived'), row.get('arm'))} arm" for tid, row in perm.items())
        out += [f"Shuffled targets (words permuted, lines and title kept; each target's primary statistic, {arms}):",
                "",
                "| target | permutations | with a key | mean Zmax | 95th pct | target Zmax | share >= target |",
                "|---|---|---|---|---|---|---|"]
        for tid, row in perm.items():
            vals = [v for v in row.get("zmax", []) if v is not None]
            zt = z_t.get(tid)
            share = (sum(v >= zt for v in vals) / len(vals)) if (vals and zt is not None) else None
            n_all = len(row.get("zmax", [])) or row.get("n")
            out.append(f"| {tid} | {n_all} | {row.get('n')} | {_fmt(row.get('mean', row.get('mean_zmax')))} | "
                       f"{_fmt(row.get('p95'))} | {_fmt(zt)} | {_fmt(share)} |")
    else:
        out.append("Shuffled-target control not stored for this run (`cipher-test negative`).")
    other = pn.get("other_keys") or {}
    if other:
        out += ["", "Other keys (every key of the claimed form on the real target, best over the published splittings):", "",
                "| target | keys scored | claimed key | claimed z | keys >= claimed | rank p | same-sum keys | same-sum >= claimed |",
                "|---|---|---|---|---|---|---|---|"]
        for tid, row in other.items():
            a, ss = row.get("all", {}), row.get("same_sum", {})
            out.append(f"| {tid} | {a.get('n')} | {_fmt_key(row.get('claimed'))} | {_fmt(row.get('claimed_z'))} | "
                       f"{a.get('keys_at_or_above_claimed')} | {_fmt(a.get('rank_p'), 4)} | {ss.get('n')} | "
                       f"{ss.get('keys_at_or_above_claimed')} |")
        for tid, row in other.items():
            tops = "; ".join(f"{_fmt_key(t['key'])} z={_fmt(t['z'])}: {t.get('message', '')}" for t in row.get("top", [])[:3])
            if tops:
                out.append(f"\nHighest-scoring other keys for {tid}: {tops}")
    else:
        out += ["", "Other-keys control not stored for this run (`cipher-test negative`, after unblind)."]
    devs = [d for d in pn.get("deviations", []) if not d.startswith("power")]
    if devs:
        out += ["", "Deviations: " + "; ".join(devs) + "."]
    return "\n".join(out)


CLAIM_CONTROLS = {"T1": "the S1 dedications", "T2": "the S2 paratexts"}
UNIT_NAME = {"words": "words", "metrical_feet": "metrical feet"}


def _full_claim_text(cfg, arms: dict[str, str], holms: list[float], pn: dict) -> str:
    """Pre-stated full-claim rule for each hypothesis tested in the key-orders or fixed arm (PROTOCOL §2a, point 1)."""
    alpha = float(cfg["alpha"])
    k_alpha = float((cfg.get("full_claim") or {}).get("other_keys_alpha", 0.05))
    ncfg = cfg.get("negative") or {}
    lo, hi = int(ncfg.get("key_min", 1)), int(ncfg.get("key_max", 30))
    blocks = []
    for i, (h, target) in enumerate((("H1", "T1"), ("H2", "T2"))):
        if arms.get(h) not in ("fixed", "orders"):
            blocks.append(f"**{h} ({target})** is tested in the derived arm, which already models reading a key off "
                          "the page; no extra rule.")
            continue
        key = _fmt_key(_claimed_key(cfg, target))
        unit = UNIT_NAME.get(_claimed_unit(cfg, target), _claimed_unit(cfg, target))
        n_form = (hi - lo + 1) ** len(_claimed_key(cfg, target))
        hp = holms[i] if i < len(holms) else float("nan")
        met1 = hp == hp and hp <= alpha
        ok = ((pn.get("other_keys") or {}).get(TARGET_ID[target]) or {}).get("all") or {}
        rank_p, n_keys = ok.get("rank_p"), ok.get("n")
        if rank_p is None and ok.get("keys_at_or_above_claimed") is not None and n_keys:
            rank_p = (1 + ok["keys_at_or_above_claimed"]) / n_keys  # files written before rank_p: n counts the claimed key
        if arms.get(h) == "orders":
            units = " and ".join(UNIT_NAME.get(u, u) for u in _units_for(cfg, "S1" if target == "T1" else "S2"))
            narrow = (f"the {_orders_phrase(cfg, target)}, counted in {units}, give {target} a higher best z than "
                      f"they give {CLAIM_CONTROLS[target]}")
        else:
            narrow = f"the key {key}, counted in {unit}, gives {target} a higher z than it gives {CLAIM_CONTROLS[target]}"
        lines = [
            f"**{h} ({target}).** A significant {h} supports only the narrow claim: {narrow}. The full claim (that "
            f"{key} itself stands out among keys) counts as supported only if (1) {h} is significant after Holm "
            f"(p ≤ {alpha}) and (2) {key} is in the top {k_alpha:.0%} of the keys of its form ({lo}–{hi}; "
            f"{n_form:,} in all) that give a string of at least {int(cfg['min_len'])} {unit} on {target}, under the "
            f"published splittings (other-keys rank p ≤ {k_alpha}; ties count against {key}).",
            "",
            f"- (1) {h} Holm-adjusted p = {_fmt(hp, 4)}: {'met' if met1 else 'not met'}.",
        ]
        if rank_p is None:
            lines.append("- (2) Other-keys control not stored (`cipher-test negative --arm other-keys`, after unblind): "
                         "undetermined.")
            met2 = None
        else:
            met2 = rank_p <= k_alpha
            lines.append(f"- (2) Rank p of {key} among the {n_keys} keys of its form that give a long enough string: "
                         f"{_fmt(rank_p, 4)}: {'met' if met2 else 'not met'}.")
        if not met1:
            verdict = f"{h} is not significant: this test supports neither the narrow nor the full claim for {target}."
        elif met2 is None:
            verdict = (f"The narrow claim for {target} is supported; the full claim is undetermined until the "
                       "other-keys control is run.")
        elif met2:
            verdict = f"Both conditions are met: this test supports the full claim for {target}."
        else:
            verdict = (f"Only the narrow claim for {target} is supported: {key} does not stand out among the keys "
                       f"of its form on {target}.")
        blocks.append("\n".join(lines + ["", f"**{verdict}**"]))
    return "Rules fixed before the run.\n\n" + "\n\n".join(blocks)


def cmd_report(args) -> int:
    cfg = _cfg(args)
    run_dir = _run_dir(cfg, getattr(args, "run_id", None))
    reports = resolve_path(cfg, "reports")
    figdir = reports / "figures"
    figdir.mkdir(parents=True, exist_ok=True)
    man = _load_manifest(cfg)
    recs = _recs_by_id(cfg)
    freeze_hash = (run_dir / "FROZEN").read_text(encoding="utf-8").strip()
    derived = pd.read_parquet(run_dir / "target_derived.parquet") if (run_dir / "target_derived.parquet").exists() else pd.DataFrame()
    claimed = pd.read_parquet(run_dir / "target_claimed.parquet") if (run_dir / "target_claimed.parquet").exists() else pd.DataFrame()
    orders_t = pd.read_parquet(run_dir / "target_orders.parquet") if (run_dir / "target_orders.parquet").exists() else pd.DataFrame()
    controls = pd.read_parquet(run_dir / "control_scores.parquet") if (run_dir / "control_scores.parquet").exists() else pd.DataFrame()
    k_tried = json.loads((run_dir / "k_tried.json").read_text(encoding="utf-8")) if (run_dir / "k_tried.json").exists() else {}
    k_rep_path = run_dir / "k_tried_orders.json"
    k_orders = json.loads(k_rep_path.read_text(encoding="utf-8")) if k_rep_path.exists() else {}
    pn_path = run_dir / "power_negative.json"
    pn = json.loads(pn_path.read_text(encoding="utf-8")) if pn_path.exists() else {}
    bundle_path = run_dir / "bundle.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8")) if bundle_path.exists() else {}

    def zmax_table(df, text_ids):
        out = {}
        if df.empty:
            return out
        sub = df[df["text_id"].isin(text_ids) & df["z"].notna() & (~df["dropped_short"])]
        for tid, g in sub.groupby("text_id"):
            out[tid] = float(g["z"].max())
        return out

    s1_ids = set(man.loc[man["stratum"] == "S1", "id"])
    s2_ids = set(man.loc[man["stratum"] == "S2", "id"])
    # control rows per arm: key-orders and fixed by source; derived = KT1 / KT2 / broad rows
    ctrl_derived = _arm_rows(controls, "derived")
    ctrl_fixed = _arm_rows(controls, "fixed")
    ctrl_by_arm = {"orders": _arm_rows(controls, "orders"), "fixed": ctrl_fixed, "derived": ctrl_derived}
    target_by_arm = {"orders": orders_t, "fixed": claimed, "derived": derived}
    hyp = {"H1": ("T1", "T1_sonnets_dedication", s1_ids), "H2": ("T2", "T2_to_the_reader", s2_ids)}
    arms = _primary_arms(cfg)
    alpha = float(cfg["alpha"])
    seed = int(cfg["seed"])
    # key-orders and fixed arms: the splittings of each target's published reading(s) (review point 2)
    pub_names = {h: _published_names(cfg, hyp[h][0]) for h in hyp}

    def _pub_only(df, h):
        if df.empty or "convention" not in df.columns:
            return df
        return df[df["convention"].isin(pub_names[h])]

    def _best_target_row(d, tid):
        if d.empty:
            return None
        sub = d[(d["text_id"] == tid) & d["z"].notna() & (~d["dropped_short"])]
        if sub.empty:
            return None
        r = sub.loc[sub["z"].idxmax()]
        return {"key": _fmt_key(r["key"]), "convention": r["convention"], "unit": r.get("unit", "words"),
                "L": int(r["L"]), "string": str(r["message"])}

    def arm_test(h, arm, d=None, c=None, ids=None, every=False, units=None):
        """Rank test of one hypothesis in one arm: orders = best z over the key orders,
        fixed = best z of the claimed key, derived = Zmax.

        Rows are kept in the stratum's test units unless ``units`` names others (sensitivity).
        The key-orders and fixed arms keep only the published splittings unless ``every`` (all 16).
        """
        _, tid, sids = hyp[h]
        if d is None:
            d = target_by_arm[arm]
        if c is None:
            c = ctrl_by_arm[arm]
        keep = units or _units_for(cfg, "S1" if h == "H1" else "S2")
        if "unit" in d.columns:
            d = d[d["unit"].isin(keep)]
        if "unit" in c.columns:
            c = c[c["unit"].isin(keep)]
        if arm in ("orders", "fixed") and not every:
            d, c = _pub_only(d, h), _pub_only(c, h)
        zt = zmax_table(d, [tid]).get(tid)
        best = _best_target_row(d, tid)
        null = zmax_table(c, sids if ids is None else ids)
        if not null:
            return {"stat": zt, "n": 0, "p": float("nan"), "min_p": float("nan"), "null": {}, "best": best}
        p, _, n = one_sided_rank_p(zt if zt is not None else float("-inf"), list(null.values()))
        return {"stat": zt, "n": n, "p": p, "min_p": 1.0 / (1 + n), "null": null, "best": best}

    tests = {(h, arm): arm_test(h, arm) for h in hyp for arm in ARMS}
    prim = [tests[(h, arms[h])] for h in ("H1", "H2")]
    # Holm keeps the chance of any false positive across the two primary tests at alpha.
    # It does not treat H1 and H2 as one question (review point 1); no combined p is given.
    holms = holm([t["p"] if t["p"] == t["p"] else 1.0 for t in prim], alpha=alpha)
    # each target's primary statistic (the shuffled-target control is compared with it)
    z_t = {hyp[h][1]: tests[(h, arms[h])]["stat"] for h in hyp}

    def _arm_label(h, arm):
        target = hyp[h][0]
        if arm == "orders":
            return _orders_label(cfg, target)
        return f"fixed key {_key_label(_claimed_key(cfg, target))}" if arm == "fixed" else "derived keys (Zmax)"

    primary = [
        {"h": h, "target": hyp[h][0], "arm": _arm_label(h, arms[h]), "zmax": _fmt(t["stat"]), "n": t["n"],
         "p": _fmt(t["p"], 4), "holm": _fmt(holms[i], 4)}
        for i, (h, t) in enumerate(zip(("H1", "H2"), prim))
    ]
    fixed = []  # supporting arms of each hypothesis
    for h in ("H1", "H2"):
        for arm in _arm_order(arms[h])[1:]:
            t = tests[(h, arm)]
            fixed.append({"h": h, "target": hyp[h][0], "arm": _arm_label(h, arm), "z": _fmt(t["stat"]),
                          "n": t["n"], "p": _fmt(t["p"], 4), "min_p": _fmt(t["min_p"], 3)})

    # Controls cluster by volume and author (review point 5): the p is a rank among these
    # controls, and the clustered rows show how it moves with one control per volume or author.
    cl_cfg = cfg.get("clusters") or {}
    vol_of = {str(i): str(v) for i, v in zip(man["id"], man["source"])} if "source" in man.columns else {}
    auth_of = {}
    if "author_attributed" in man.columns:
        for i, a in zip(man["id"], man["author_attributed"]):
            a = " ".join("".join(ch if ch.isalnum() else " " for ch in str(a)).lower().split()) if a == a and a else ""
            auth_of[str(i)] = a or str(i)
    clustered = []
    for hi, h in enumerate(("H1", "H2")):
        t = tests[(h, arms[h])]
        for ci, (label, cmap) in enumerate((("volume", vol_of), ("author", auth_of))):
            if not t["null"]:
                continue
            r = one_per_cluster_p(
                t["stat"] if t["stat"] is not None else float("-inf"), t["null"], cmap,
                draws=int(cl_cfg.get("draws", 1000)), rng=np.random.default_rng([seed, 7, hi, ci]),
            )
            clustered.append({"h": h, "by": label, "n": t["n"], **r})

    # structural (intervals resample volumes, review point 5)
    boot = int(cl_cfg.get("bootstrap", 2000))

    def _cluster_rate(flags, k):
        return rate_with_cluster_ci({str(i): bool(f) for i, f in flags.items()}, vol_of, B=boot,
                                    rng=np.random.default_rng([seed, 8, k]))

    structural_lines = []
    if not ctrl_fixed.empty:
        for k_i, (h, t_name) in enumerate((("H1", "T1"), ("H2", "T2"))):
            key, label = list(_claimed_key(cfg, t_name)), _key_label(_claimed_key(cfg, t_name))
            sub = _pub_only(ctrl_fixed, h)
            sub = sub[sub["key"].apply(lambda x: list(x) == key)]
            # one row per text: exhaustion or closure under any published splitting
            if "text_id" in sub.columns and not sub.empty:
                rex = _cluster_rate(sub.groupby("text_id")["exhaustion"].any(), 2 * k_i)
                rcl = _cluster_rate(sub.groupby("text_id")["closure"].any(), 2 * k_i + 1)
                ar = analytic_rates(tuple(key))
                structural_lines.append(
                    f"Fixed {label} (published splittings, n={rex['n']} in {rex['clusters']} volumes): "
                    f"exhaustion {rex['rate']:.3f} (95% interval {rex['ci95'][0]:.3f}–{rex['ci95'][1]:.3f}), "
                    f"analytic ≈ {ar['exhaustion_rate']:.3f}; "
                    f"closure {rcl['rate']:.3f} (95% interval {rcl['ci95'][0]:.3f}–{rcl['ci95'][1]:.3f}), "
                    f"analytic ≈ {ar['closure_rate']:.3f}."
                )
    if not ctrl_derived.empty and "text_id" in ctrl_derived.columns:
        idx = ctrl_derived[ctrl_derived["z"].notna()].groupby("text_id")["z"].idxmax()
        best = ctrl_derived.loc[idx]
        structural_lines.append(
            "Derived (highest-scoring key): exhaustion "
            f"{best['exhaustion'].mean():.3f}, closure {best['closure'].mean():.3f}."
        )
        any_ex = ctrl_derived.groupby("text_id")["exhaustion"].any().mean()
        any_cl = ctrl_derived.groupby("text_id")["closure"].any().mean()
        structural_lines.append(
            f"Derived (any key in search space): exhaustion {any_ex:.3f}, closure {any_cl:.3f}."
        )
        # "(key sum) x (attested value) == N" coincidence, e.g. T2's (11 + 9) x 2 = 40 feet
        if "multiplier" in ctrl_derived.columns:
            for stratum_name, ids in (("S1", s1_ids), ("S2", s2_ids)):
                sub = ctrl_derived[ctrl_derived["text_id"].isin(ids)]
                if sub.empty:
                    continue
                hit = sub.assign(m=sub["multiplier"].notna() & sub["exhaustion"]).groupby("text_id")["m"].any()
                r = _cluster_rate(hit, 10 + int(stratum_name[1]))
                structural_lines.append(
                    f"Derived {stratum_name}: texts where some key exhausts the text and key sum x an "
                    f"attested value = N: {r['rate']:.3f} (95% interval {r['ci95'][0]:.3f}–{r['ci95'][1]:.3f}, "
                    f"n={r['n']} in {r['clusters']} volumes)."
                )

    # highest-scoring controls of each hypothesis's primary arm: each text's best string
    top_controls = []
    n_top = 10
    for h, stratum in (("H1", "S1"), ("H2", "S2")):
        pool = _arm_control_rows(cfg, ctrl_by_arm[arms[h]], arms[h], hyp[h][0])
        if pool.empty or "z" not in pool.columns:
            continue
        pool = pool[pool["text_id"].isin(hyp[h][2]) & pool["z"].notna() & (~pool["dropped_short"])]
        if pool.empty:
            continue
        best = pool.loc[pool.groupby("text_id")["z"].idxmax()].sort_values("z", ascending=False).head(n_top)
        for i, (_, r) in enumerate(best.iterrows(), 1):
            top_controls.append(
                {
                    "stratum": stratum,
                    "arm": ARM_NAME[arms[h]],
                    "rank": i,
                    "id": r["text_id"],
                    "key": _fmt_key(r["key"]),
                    "unit": r.get("unit", "words"),
                    "convention": r["convention"],
                    "z": _fmt(r["z"]),
                    "message": str(r["message"])[:80],
                }
            )

    # figures
    figures = []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        for h, stratum, color in (("H1", "S1", "#7a8b6f"), ("H2", "S2", "#6f7a8b")):
            t = tests[(h, arms[h])]
            if not t["null"]:
                continue
            target = hyp[h][0]
            stat_name = {"fixed": "best z of the claimed key", "orders": "best z over the key orders",
                         "derived": "Zmax"}[arms[h]]
            fig, ax = plt.subplots()
            ax.hist(list(t["null"].values()), bins=20, color=color, alpha=0.85)
            if t["stat"] is not None:
                ax.axvline(t["stat"], color="#b33", label=target)
                ax.legend()
            ax.set_xlabel(f"{stat_name} ({stratum}, primary arm)")
            name = f"null_{stratum.lower()}.png"
            fig.tight_layout()
            fig.savefig(figdir / name)
            plt.close(fig)
            figures.append({"src": f"figures/{name}", "alt": f"{stratum} {stat_name} histogram with {target} marked"})
    except Exception as e:
        structural_lines.append(f"(figure generation skipped: {e})")

    aucs = []
    lm_auc = resolve_path(cfg, "runs") / "_lm" / "proxy_auc.json"
    proxy_verdict = ""
    if lm_auc.exists():
        raw = json.loads(lm_auc.read_text(encoding="utf-8"))
        for k, v in sorted(raw.items(), key=lambda kv: int(kv[0])):
            aucs.append((k, _fmt(v)))
        a7 = raw.get("7")
        if a7 is None or a7 != a7 or a7 < 0.80:
            proxy_verdict = (
                f"**Proxy weak:** AUC at L=7 is {_fmt(a7)}. "
                "A non-significant primary result is uninformative."
            )
        else:
            proxy_verdict = f"AUC at L=7 is {_fmt(a7)} (≥ 0.80). Proxy retained."


    n_s1 = int((man["stratum"] == "S1").sum()) if not man.empty else 0
    n_s2 = int((man["stratum"] == "S2").sum()) if not man.empty else 0
    min_n = int(cfg["min_stratum_for_significance"])
    def _stratum_note(h):
        # README §6: a control whose search space gives no message of min_len drops out.
        parts = []
        for arm in _arm_order(arms[h]):
            n_stat = tests[(h, arm)]["n"]
            role = "primary" if arm == arms[h] else "supporting"
            part = f"{ARM_NAME.get(arm, arm)} arm ({role}): {n_stat} with a statistic"
            if n_stat < min_n:
                part += f", FLAG: effective n<{min_n}"
            parts.append(part)
        return "; ".join(parts)

    strata_rows = [
        {"name": "S1 (dedications ~ T1)", "n": n_s1, "note": _stratum_note("H1")},
        {"name": "S2 (reader/commendatory/prefatory ~ T2)", "n": n_s2, "note": _stratum_note("H2")},
    ]
    layout_none = float((man["layout_fidelity"] == "none").mean()) if not man.empty else 0
    layout_warning = ""
    if layout_none > 0.5:
        layout_warning = f"F1/F6 unavailable for {layout_none:.0%} of controls (layout_fidelity=none)."

    review_path = reports / "control_review_flag.txt"
    review_flag = review_path.read_text(encoding="utf-8").strip() if review_path.exists() else "unknown"

    power_txt = _power_text(cfg, pn)
    negative_txt = _negative_text(pn, z_t)

    # Sensitivity from frozen scores (no new target-tuning). Each hypothesis in its primary arm.
    sens_rows = []
    if not controls.empty and not (derived.empty and claimed.empty and orders_t.empty):
        def _p_for(min_len=None, drop_jonson=False, drop_title_regex=False, units=None, every=False, arm_of=None,
                   verse_only=False):
            ids = {"H1": set(s1_ids), "H2": set(s2_ids)}
            if drop_title_regex:
                keep = set(man.loc[man["genre_evidence"] != "title_regex", "id"])
                ids = {h: v & keep for h, v in ids.items()}
            if drop_jonson:
                ids["H2"] = {i for i in ids["H2"] if "jonson" not in (recs.get(i).author_attributed or "").lower()}
            if verse_only:  # texts recorded line by line as verse (manifest layout verse_lines), as T2 is
                verse = set(man.loc[man["layout_fidelity"] == "verse_lines", "id"]) if "layout_fidelity" in man.columns else set()
                ids["H2"] = ids["H2"] & verse
            out = []
            for h in ("H1", "H2"):
                arm = arm_of or arms[h]
                d = target_by_arm[arm].copy()
                c = ctrl_by_arm[arm].copy()
                if min_len is not None:
                    d, c = d[d["L"] >= min_len], c[c["L"] >= min_len]
                t = arm_test(h, arm, d=d, c=c, ids=ids[h], every=every, units=units)
                out += [t["p"], t["n"]]
            return out[0], out[2], out[1], out[3]

        both = _units_for(cfg, "S2") + [u for u in _scored_units(cfg, "S2") if u not in _units_for(cfg, "S2")]
        for label, kwargs, only_h2 in [
            ("primary min_len=4", {}, False),
            ("min_len=3", {"min_len": 3}, False),
            ("min_len=5", {"min_len": 5}, False),
            ("exclude Jonson from S2", {"drop_jonson": True}, False),
            ("exclude title_regex", {"drop_title_regex": True}, False),
            ("poem in words and feet, best of both (S2/T2)", {"units": both}, True),
            ("poem in words only (S2/T2)", {"units": ["words"]}, True),
            ("poem group: verse texts only (S2)", {"verse_only": True}, True),
            ("fixed key alone (supporting): best of all 16 splittings", {"every": True, "arm_of": "fixed"}, False),
        ]:
            pa, pb, na, nb = _p_for(**kwargs)
            if only_h2:
                sens_rows.append(f"| {label} | — | {_fmt(pb, 4)} | — | {nb} |")
            else:
                sens_rows.append(f"| {label} | {_fmt(pa, 4)} | {_fmt(pb, 4)} | {na} | {nb} |")
    sensitivity_txt = (
        "Broad menu, 3-gram LM, alternate length windows and the plain feet null need separate run_ids "
        "(they change the search, the corpus or the scores). The following use the frozen mirror scores only, "
        f"each hypothesis in its primary arm (H1: {ARM_NAME[arms['H1']]}, H2: {ARM_NAME[arms['H2']]}), except the last row, which "
        "is the claimed key alone (supporting arm) with each control's best of all 16 splittings. The poem rows "
        "change only H2 (— for H1): its best over words and feet (the design before 2026-12-18), words alone, and "
        "the S2 texts recorded line by line as verse, as T2 is.\n\n"
        "| analysis | p H1 | p H2 | n1 | n2 |\n|---|---|---|---|---|\n"
        + "\n".join(sens_rows)
        if sens_rows
        else "Sensitivity table empty."
    )

    kt_lines = ["| id | K_tried (key orders) | K_tried (derived) |", "|---|---|---|"]
    for k in sorted(set(k_tried) | set(k_orders)):
        kt_lines.append(f"| {k} | {k_orders.get(k, 'NA')} | {k_tried.get(k, 'NA')} |")

    data_summary = (
        f"Ingested records: {len(recs)}. Controls in manifest: {len(man)}. "
        f"Genre evidence: {man['genre_evidence'].value_counts().to_dict() if not man.empty else {}}."
    )
    primary_note = ""
    small = [h for h, t in zip(("H1", "H2"), prim) if t["n"] < min_n]
    if small:
        primary_note = (f"{' and '.join(small)}: fewer than {min_n} controls have a statistic in the primary arm. "
                        "Label as underpowered.")
    def _orders_question(h):
        target, stratum = hyp[h][0], "S1" if h == "H1" else "S2"
        units = " and ".join(UNIT_NAME.get(u, u) for u in _units_for(cfg, stratum))
        return (f"do the {_orders_phrase(cfg, target)}, counted in {units} under the splitting(s) of the published "
                f"reading(s), give {target} a higher best z than they give {CLAIM_CONTROLS[target]}? Every control "
                "gets the same keys, units and splittings. No systematic search for the keys is reported, so this "
                "charges the target for every order of its key numbers; it does not test reading a key off the page "
                "(see the full-claim rule).")

    question = {
        ("H1", "orders"): _orders_question("H1"),
        ("H2", "orders"): _orders_question("H2"),
        ("H1", "fixed"): ("does the key 6-2-4, read under the splittings of the two published readings, give T1 a "
                          "higher z (best over those splittings) than it gives the S1 dedications? This is narrower than the claim: it "
                          "does not test the freedom to read a key off the page (see the full-claim rule)."),
        ("H1", "derived"): "does the whole derived procedure give T1 a higher Zmax than it gives the S1 dedications?",
        ("H2", "fixed"): ("does the key 11-9, read under the splitting of the published reading, give T2 a higher "
                          "z (best over that splitting) than it gives the S2 paratexts?"),
        ("H2", "derived"): ("does the whole derived procedure, including reading keys off the page, give T2 a higher "
                            "Zmax than it gives the S2 paratexts that yield a key?"),
    }
    question_lines = [f"- **{h}** asks: {question[(h, arms[h])]}" for h in ("H1", "H2")]
    source_lines = []
    for h in ("H1", "H2"):
        b = tests[(h, arms[h])].get("best")
        if b:
            source_lines.append(f"- {h}: {hyp[h][0]}'s statistic comes from key {b['key']} in {b['unit']}, splitting "
                                f"`{b['convention']}`: “{b['string']}”.")
    full_claim_txt = _full_claim_text(cfg, arms, holms, pn)

    ctx = {
        "run_id": run_dir.name,
        "freeze_hash": freeze_hash,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_summary": data_summary,
        "transcription_note": "See reports/transcription_diffs.md.",
        "o4": cfg["open_items"]["O4"]["dataset_identity"],
        "layout_coverage": man["layout_fidelity"].value_counts().to_dict() if not man.empty else {},
        "layout_warning": layout_warning,
        "strata_rows": strata_rows,
        "aucs": aucs,
        "proxy_verdict": proxy_verdict,
        "primary": primary,
        "question_lines": "\n".join(question_lines),
        "source_lines": "\n".join(source_lines),
        "clustered": [
            {"h": r["h"], "by": r["by"], "n": r["n"], "clusters": r["n_clusters"], "median": _fmt(r["median"], 4),
             "range": f"{_fmt(r['lo'], 4)}–{_fmt(r['hi'], 4)}", "min_p": _fmt(r["min_p"], 3), "draws": r["draws"]}
            for r in clustered
        ],
        "full_claim": full_claim_txt,
        "primary_note": primary_note,
        "fixed": fixed,
        "structural": "\n\n".join(structural_lines) or "No structural rows (controls not scored).",
        "power": power_txt,
        "negative": negative_txt,
        "sensitivity": sensitivity_txt,
        "top_controls": top_controls,
        "multiplicity": "\n".join(kt_lines),
        "limitations": proxy_verdict,
        "review_flag": review_flag,
        "history": bundle.get("decisions_log") or "Not recorded in this run's freeze (`config/decisions_log.md`).",
        "figures": figures,
        "results_json": {
            "primary": primary,
            "fixed": fixed,
            "primary_arm": arms,
            "p1": prim[0]["p"],
            "p2": prim[1]["p"],
            "holm": holms,
            "clustered": clustered,
            "statistic_source": {h: tests[(h, arms[h])].get("best") for h in ("H1", "H2")},
            "z_t": z_t,
            "n_s1": n_s1,
            "n_s2": n_s2,
            "k_tried": k_tried,
        },
    }
    md_path, html_path = render_report(ctx, reports)
    print(f"Wrote {md_path} and {html_path}")
    if not getattr(args, "no_pdf", False):
        from cipher_test.report.pdf import markdown_to_pdf

        pdf_path = markdown_to_pdf(
            md_path, reports / "report.pdf", title="Counted Acrostic Cipher Test", figures=figures
        )
        print(f"Wrote {pdf_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cipher_test")
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--config", default="config/default.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("ingest", parents=[parent])
    s.set_defaults(func=cmd_ingest)
    s = sub.add_parser("select-tcp", parents=[parent], help="write data/raw/tcp_manifest.csv (no download)")
    s.add_argument("--year-min", type=int, default=1590)
    s.add_argument("--year-max", type=int, default=1640)
    s.add_argument("--sample", type=int, default=None, help="seeded random sample size (default: all)")
    s.set_defaults(func=cmd_select_tcp)
    s = sub.add_parser("fetch-tcp", parents=[parent], help="download the TCP ids in the manifest")
    s.set_defaults(func=cmd_fetch_tcp)
    s = sub.add_parser("controls", parents=[parent])
    s.add_argument("--yes", action="store_true", help="skip interactive pause")
    s.set_defaults(func=cmd_controls)
    s = sub.add_parser("train-lm", parents=[parent])
    s.add_argument("--max-tokens", type=int, default=None, help="override lm_max_tokens (training budget)")
    s.set_defaults(func=cmd_train_lm)
    s = sub.add_parser("validate-lm", parents=[parent])
    s.add_argument("--scorer", choices=["modified", "approx"], default="modified",
                   help="modified Kneser-Ney (used by the pipeline) or the earlier approximation, for comparison")
    s.add_argument("--samples", type=int, default=None,
                   help="samples per class and length; overrides lm_auc_samples (comparison run, gate files untouched)")
    s.set_defaults(func=cmd_validate_lm)
    s = sub.add_parser("freeze", parents=[parent])
    s.add_argument("--run-id")
    s.set_defaults(func=cmd_freeze)
    s = sub.add_parser("run", parents=[parent])
    s.add_argument("--run-id")
    s.add_argument("--menu", choices=["mirror", "broad"], default="mirror")
    s.add_argument("--arm", choices=["orders", "fixed", "derived", "all", "both"], default="all")
    s.set_defaults(func=cmd_run)
    s = sub.add_parser("unblind", parents=[parent])
    s.add_argument("--run-id")
    s.set_defaults(func=cmd_unblind)
    s = sub.add_parser("power", parents=[parent], help="positive control: planted messages in the controls (after run)")
    s.add_argument("--run-id")
    s.add_argument("--arm", choices=["orders", "fixed", "derived", "all", "both"], default="all")
    s.add_argument("--stratum", choices=["S1", "S2"], default=None)
    s.add_argument("--lengths", type=int, nargs="+", default=None, help="override power.phrase_lengths")
    s.add_argument("--n-plant", type=int, default=None, help="override power.n_plant (logged as a deviation if lower)")
    s.add_argument("--null-draws", type=int, default=None, help="override null_draws (logged as a deviation if lower)")
    s.set_defaults(func=cmd_power)
    s = sub.add_parser("negative", parents=[parent], help="negative controls: shuffled targets, other keys")
    s.add_argument("--run-id")
    s.add_argument("--arm", choices=["shuffled", "other-keys", "both"], default="both")
    s.add_argument("--permutations", type=int, default=None, help="override negative.permutations")
    s.add_argument("--null-draws", type=int, default=None, help="override null_draws (logged as a deviation if lower)")
    s.set_defaults(func=cmd_negative)
    s = sub.add_parser("report", parents=[parent])
    s.add_argument("--run-id")
    s.add_argument("--no-pdf", action="store_true", help="skip the PDF export")
    s.set_defaults(func=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)
