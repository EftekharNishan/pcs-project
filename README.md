# LibCore

LibCore is an offline desktop library management application written in Python 3 (`tkinter` + `ttk`). It manages books, magazines, and multi-volume sets, handles member checkouts and first-in first-out waitlists, calculates overdue fines by item type, and saves data locally to JSON.

## Project Structure

```text
LibCore/
├── main.py                # Desktop application entry point
├── test_suite.py          # Automated unit & UI verification tests
├── build_exe.py           # Optional PyInstaller Windows .exe builder
├── requirements.txt       # Standard library at runtime; PyInstaller for packaging
├── models/
│   ├── library_item.py    # LibraryItem (ABC), Book, Magazine, AnthologySeries
│   └── member.py          # Member and LoanRecord models
├── core/
│   ├── algorithms.py      # Custom Merge Sort, Binary Search, and recursive functions
│   └── library_manager.py # Catalog, member, waitlist, and JSON persistence manager
├── ui/
│   ├── theme.py           # Light and Dark color palettes and ttk styles
│   ├── app_window.py      # Main five-view workspace
│   └── dialogs.py         # Modal forms and series volume viewer
└── utils/
    ├── path_helper.py     # Local storage & config path resolver
    └── seed_data.py       # Initial sample catalog and member records
```

## How to Run

Requires **Python 3.10+** (uses the Python standard library only; no `pip install` needed to run).

```bash
cd LibCore
python main.py
```

On first launch, LibCore automatically creates `library_data.json` with sample books, magazines, multi-volume sets, members, and waitlists.

## Run Tests

```bash
cd LibCore
python test_suite.py
```

## Build Standalone Windows `.exe` (Optional)

```bash
cd LibCore
pip install pyinstaller
python build_exe.py
```

The standalone executable is generated at `LibCore/dist/LibCore.exe`.
