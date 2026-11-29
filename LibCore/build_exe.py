"""
Build script to package LibCore into a single portable Windows executable
(`dist/LibCore.exe`) via PyInstaller.

Usage:
    python build_exe.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_pyinstaller_python() -> Path | None:
    """Return a Python executable that has PyInstaller available."""
    candidates: list[Path] = [Path(sys.executable)]
    venv_py = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
    if venv_py.exists():
        candidates.append(venv_py)

    for py in candidates:
        probe = subprocess.run(
            [str(py), "-m", "PyInstaller", "--version"],
            capture_output=True,
            text=True,
        )
        if probe.returncode == 0:
            return py
    return None


def main() -> int:
    py = _resolve_pyinstaller_python()
    if py is None:
        print(
            "ERROR: PyInstaller is not installed in the active Python environment.\n"
            "Install it with one of:\n"
            "  pip install pyinstaller\n"
            "  uv venv .venv && uv pip install --python .venv/Scripts/python.exe pyinstaller\n"
            "Then re-run: python build_exe.py"
        )
        return 1

    # Clean stale PyInstaller spec/build folders for deterministic builds
    for folder in ("build",):
        target = PROJECT_ROOT / folder
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)

    cmd = [
        str(py),
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--clean",
        "--name",
        "LibCore",
        "main.py",
    ]

    print(f"Building LibCore.exe using: {py}")
    print("Command:", " ".join(cmd))
    completed = subprocess.run(cmd, cwd=PROJECT_ROOT)
    if completed.returncode != 0:
        print(f"ERROR: PyInstaller failed with exit code {completed.returncode}.")
        return completed.returncode

    exe_path = PROJECT_ROOT / "dist" / "LibCore.exe"
    if not exe_path.exists():
        print("ERROR: Build reported success, but dist/LibCore.exe was not found.")
        return 1

    size_mb = exe_path.stat().st_size / (1024 * 1024)
    print("\n" + "=" * 68)
    print(f"BUILD COMPLETE: {exe_path} ({size_mb:.2f} MB)")
    print("=" * 68)
    print("How to share & run on any Windows PC (no Python installation required):")
    print(f"  1. Copy {exe_path} to a USB drive, ZIP archive, or target PC.")
    print("  2. Double-click LibCore.exe to launch immediately.")
    print(
        "  3. Persistent data is saved automatically to %LOCALAPPDATA%\\LibCore\\library_data.json"
    )
    print("     so running from Downloads or a read-only USB folder works cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
