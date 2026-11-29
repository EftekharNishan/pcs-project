"""
LibCore Desktop Application Entrypoint.

Run in development:
    python main.py

Build standalone portable Windows executable:
    python build_exe.py
"""

from __future__ import annotations

import ctypes
import platform
import sys
import tkinter as tk
from pathlib import Path

# Ensure LibCore root is importable even when launched from a parent folder.
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.library_manager import LibraryManager
from ui.app_window import LibCoreApp


def _enable_high_dpi() -> None:
    """Enable sharp HiDPI rendering on Windows displays when supported."""
    if platform.system() != "Windows":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main() -> None:
    _enable_high_dpi()
    root = tk.Tk()
    manager = LibraryManager()
    LibCoreApp(root, manager)
    root.mainloop()


if __name__ == "__main__":
    main()
