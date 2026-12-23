from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    cfg_path = Path(path) if path else ROOT / "config" / "default.yaml"
    if not cfg_path.is_absolute():
        cfg_path = (Path.cwd() / cfg_path).resolve()
        if not cfg_path.exists():
            cfg_path = ROOT / path if path else ROOT / "config" / "default.yaml"
    cfg = load_yaml(cfg_path)
    cfg["_config_path"] = str(cfg_path)
    cfg["_root"] = str(ROOT)
    return cfg


def resolve_path(cfg: dict[str, Any], key: str, default: str | None = None) -> Path:
    raw = cfg.get("paths", {}).get(key, default)
    if raw is None:
        raise KeyError(key)
    p = Path(raw)
    if not p.is_absolute():
        p = ROOT / p
    return p


def load_menu(name: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    root = ROOT if cfg is None else Path(cfg.get("_root", ROOT))
    return load_yaml(root / "config" / "menus" / f"{name}.yaml")


def load_genre_map(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    root = ROOT if cfg is None else Path(cfg.get("_root", ROOT))
    return load_yaml(root / "config" / "genre_map.yaml")


def load_lexicon(cfg: dict[str, Any] | None = None) -> dict[int, list[str]]:
    root = ROOT if cfg is None else Path(cfg.get("_root", ROOT))
    raw = load_yaml(root / "config" / "number_lexicon.yaml")
    return {int(k): [str(x).lower() for x in v] for k, v in raw["entries"].items()}
