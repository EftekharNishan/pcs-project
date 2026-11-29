"""
Path resolution and lightweight UI configuration persistence for LibCore.

Ensures reliable read/write access to ``library_data.json`` and
``libcore_config.json`` in both:
1. Development mode (running directly via ``python main.py``): stores files in
   the project root directory.
2. Frozen portable executable mode (``LibCore.exe`` built by PyInstaller):
   stores files in ``%LOCALAPPDATA%\\LibCore`` (falling back to ``~/LibCore``)
   so double-clicking the executable from a USB drive, Downloads folder, or
   read-only folder never raises ``PermissionError``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


APP_DIR_NAME = "LibCore"
DATA_FILENAME = "library_data.json"
CONFIG_FILENAME = "libcore_config.json"
DEFAULT_CONFIG: dict[str, Any] = {"theme": "dark"}


def is_frozen() -> bool:
    """Return True when running from a PyInstaller-bundled executable."""
    return bool(getattr(sys, "frozen", False))


def get_storage_dir() -> Path:
    """Return a writable directory for persistent LibCore data files."""
    if is_frozen():
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            base_dir = Path(local_app_data) / APP_DIR_NAME
        else:
            base_dir = Path.home() / APP_DIR_NAME
    else:
        base_dir = Path(__file__).resolve().parent.parent

    try:
        base_dir.mkdir(parents=True, exist_ok=True)
        return base_dir
    except OSError:
        fallback = Path.home() / APP_DIR_NAME
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def get_data_file_path() -> Path:
    """Return the full path to ``library_data.json``."""
    return get_storage_dir() / DATA_FILENAME


def get_config_file_path() -> Path:
    """Return the full path to ``libcore_config.json``."""
    return get_storage_dir() / CONFIG_FILENAME


def load_app_config(config_path: Path | None = None) -> dict[str, Any]:
    """Load persisted UI settings (e.g., Dark/Light theme), falling back safely."""
    path = config_path or get_config_file_path()
    config = dict(DEFAULT_CONFIG)
    if not path.exists():
        return config
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            theme = str(loaded.get("theme", "dark")).strip().lower()
            if theme in ("dark", "light"):
                config["theme"] = theme
    except Exception:
        pass
    return config


def save_app_config(config: dict[str, Any], config_path: Path | None = None) -> None:
    """Atomically save UI configuration to ``libcore_config.json``."""
    path = config_path or get_config_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    sanitized = {
        "theme": "light" if str(config.get("theme", "dark")).lower() == "light" else "dark"
    }
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(sanitized, indent=2), encoding="utf-8")
    tmp_path.replace(path)
