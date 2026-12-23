from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, PackageLoader, select_autoescape

from cipher_test.config import ROOT


def _env() -> Environment:
    try:
        return Environment(
            loader=PackageLoader("cipher_test.report", "templates"),
            autoescape=select_autoescape(enabled_extensions=("html", "html.j2")),
        )
    except Exception:
        from jinja2 import FileSystemLoader
        tdir = Path(__file__).parent / "templates"
        return Environment(loader=FileSystemLoader(str(tdir)))


def render_report(ctx: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    env = _env()
    md = env.get_template("report.md.j2").render(**ctx)
    md_path = out_dir / "report.md"
    md_path.write_text(md, encoding="utf-8")
    try:
        import markdown as _md
        body_html = _md.markdown(md, extensions=["tables"])
    except Exception:
        body_html = "<pre>" + md.replace("<", "&lt;") + "</pre>"
    html = env.get_template("report.html.j2").render(
        run_id=ctx.get("run_id", ""),
        body_html=body_html,
        figures=ctx.get("figures") or [],
    )
    html_path = out_dir / "report.html"
    html_path.write_text(html, encoding="utf-8")
    (out_dir / "results.json").write_text(
        json.dumps(ctx.get("results_json") or {}, indent=2, default=str),
        encoding="utf-8",
    )
    return md_path, html_path
