"""Settings persisted as JSON in the per-user config directory."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

DEFAULTS = {
    "output_dir": None,  # None = next to each source file
    "overwrite": False,
    "enable_plugins": False,
    "keep_data_uris": False,
}


def config_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / "MarkItDownGUI"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "MarkItDownGUI"
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "markitdown-gui"


def settings_path() -> Path:
    return config_dir() / "settings.json"


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return cfg
    if isinstance(data, dict):
        cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    return cfg


def save(cfg: dict) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
