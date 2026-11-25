"""Factory configuration: configs/factory.toml, overridden per subfactory by its factory.toml."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SUBFACTORIES = ROOT / "subfactories"
RUNTIME = ROOT / ".factory"  # runner pid, lock and log
TEMPLATES = ROOT / "templates"


def _merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load(subfactory_dir: Path | None = None) -> dict[str, Any]:
    cfg = tomllib.loads((ROOT / "configs" / "factory.toml").read_text())
    if subfactory_dir is not None and (subfactory_dir / "factory.toml").exists():
        cfg = _merge(cfg, tomllib.loads((subfactory_dir / "factory.toml").read_text()))
    return cfg


def resolve_model(cfg: dict[str, Any], name: str) -> tuple[str, str]:
    """An alias from [models], or a literal provider/id."""
    if name in cfg["models"]:
        m = cfg["models"][name]
        return m["provider"], m["id"]
    provider, _, model_id = name.partition("/")
    if not model_id:
        raise ValueError(f"unknown model {name!r}: not an alias in [models] and not provider/id")
    return provider, model_id


def path(cfg: dict[str, Any], key: str) -> Path:
    """A [paths] entry; a relative path is relative to the repository root."""
    p = Path(cfg["paths"][key]).expanduser()
    return p if p.is_absolute() else ROOT / p
