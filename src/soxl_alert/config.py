"""Configuration loading. Paths in the config are relative to the project root."""

from __future__ import annotations

from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_config(path: str | Path | None = None) -> dict:
    path = Path(path) if path else PROJECT_ROOT / "config" / "default.yaml"
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)
