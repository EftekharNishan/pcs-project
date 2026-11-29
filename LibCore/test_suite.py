"""
Automated verification test suite for LibCore.

Covers:
1. All 4 Pillars of OOP (Abstraction, Encapsulation, Inheritance, Polymorphism).
2. Data Structures (dict O(1) lookups, collections.deque FIFO waitlist, lists).
3. Custom Merge Sort (title, year, popularity; asc & desc) + AST no-shortcut check.
4. Custom Binary Search (exact, prefix, multi-match, missing, empty query).
5. Recursion #1: Multi-level nested AnthologySeries availability & page aggregation.
6. Recursion #2: Nested {year: {month: [LoanRecord]}} overdue fine aggregation.
7. JSON persistence save/reload roundtrip and corrupt-JSON recovery.
8. Portable storage path resolution & Dark/Light theme config persistence.
9. Desktop Tkinter GUI 5-view smoke test, live Light/Dark switch, and clean UI copy checks.

Run with:
    python test_suite.py
"""

from __future__ import annotations

import ast
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.algorithms import (
    binary_search_by_title,
    calculate_nested_fines,
    inspect_series_availability,
    merge_sort_items,
)
from core.library_manager import LibraryManager
from models.library_item import AnthologySeries, Book, LibraryItem, Magazine
from models.member import LoanRecord, Member
from utils.path_helper import (
    get_data_file_path,
    get_storage_dir,
    load_app_config,
    save_app_config,
)


class TestOOPPillars(unittest.TestCase):
    """Verify Abstraction, Encapsulation, Inheritance, and Polymorphism."""

    def test_abstraction_cannot_instantiate_base(self) -> None:
        with self.assertRaises(TypeError):
            LibraryItem("X-1", "Abstract", "Author", 2020)  # type: ignore[abstract]

    def test_polymorphic_loan_duration_and_fines(self) -> None:
        book = Book("B1", "Test Book", "Author", 2021, pages=300)
        mag = Magazine("M1", "Test Mag", "Ed", 2025, cover_price=8.00)
        series = AnthologySeries("A1", "Test Series", "Ed", 2024)

        items: list[LibraryItem] = [book, mag, series]
        self.assertEqual([i.get_loan_duration() for i in items], [14, 7, 21])

        self.assertEqual(book.calculate_fine(14), 0.00)
        self.assertEqual(mag.calculate_fine(7), 0.00)
        self.assertEqual(series.calculate_fine(21), 0.00)

        self.assertEqual(book.calculate_fine(19), 2.50)
        self.assertEqual(mag.calculate_fine(11), 1.00)
        self.assertEqual(mag.calculate_fine(100), 8.00)
        self.assertEqual(series.calculate_fine(26), 5.00)

    def test_encapsulation_inventory_and_member_guards(self) -> None:
        with self.assertRaises(ValueError):
            Book("B2", "Bad Stock", "Auth", 2022, total_copies=2, available_copies=3)
        with self.assertRaises(ValueError):
            Book("B3", "Neg Stock", "Auth", 2022, total_copies=2, available_copies=-1)

        book = Book("B4", "Single Copy", "Auth", 2022, total_copies=1)
        self.assertTrue(book.checkout_copy())
        self.assertEqual(book.available_copies, 0)
        self.assertEqual(book.borrow_count, 1)
        self.assertFalse(book.checkout_copy())
        self.assertTrue(book.return_copy())
        self.assertFalse(book.return_copy())

        member = Member("M-99", "Student", "s@ucsi.edu.bd", max_loans=1, is_active=True)
        member.add_loan("B4")
        allowed, _ = member.can_borrow("B4")
        self.assertFalse(allowed)
        allowed, _ = member.can_borrow("B5")
        self.assertFalse(allowed)
        member.remove_loan("B4")
        member.set_active(False)
        allowed, _ = member.can_borrow("B4")
        self.assertFalse(allowed)


class TestCustomAlgorithms(unittest.TestCase):
    """Verify from-scratch Merge Sort, Binary Search, and zero built-in shortcuts."""

    def setUp(self) -> None:
        self.items: list[LibraryItem] = [
            Book("BK-1", "Clean Code", "Martin", 2008, borrow_count=42),
            Book("BK-2", "Clean Architecture", "Martin", 2017, borrow_count=37),
            Book("BK-3", "Clean Agile", "Martin", 2019, borrow_count=19),
            Book("BK-4", "Algorithms Unlocked", "Cormen", 2013, borrow_count=55),
            Magazine("MG-1", "IEEE Spectrum", "IEEE", 2026, borrow_count=21),
        ]

    def test_no_builtin_sort_or_search_shortcuts_in_algorithms_module(self) -> None:
        source = (PROJECT_ROOT / "core" / "algorithms.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotEqual(alias.name, "bisect")
            if isinstance(node, ast.ImportFrom):
                self.assertNotEqual(node.module, "bisect")
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    self.assertNotEqual(node.func.id, "sorted")
                elif isinstance(node.func, ast.Attribute):
                    self.assertNotIn(node.func.attr, {"sort", "index"})

    def test_merge_sort_title_year_popularity(self) -> None:
        by_title_asc, cmp_t = merge_sort_items(self.items, sort_by="title", descending=False)
        self.assertEqual(
            [i.title for i in by_title_asc],
            [
                "Algorithms Unlocked",
                "Clean Agile",
                "Clean Architecture",
                "Clean Code",
                "IEEE Spectrum",
            ],
        )
        self.assertGreater(cmp_t, 0)

        by_title_desc, _ = merge_sort_items(self.items, sort_by="title", descending=True)
        self.assertEqual([i.title for i in by_title_desc], list(reversed([i.title for i in by_title_asc])))

        by_year_asc, _ = merge_sort_items(self.items, sort_by="year", descending=False)
        self.assertEqual([i.year for i in by_year_asc], [2008, 2013, 2017, 2019, 2026])

        by_pop_desc, _ = merge_sort_items(self.items, sort_by="popularity", descending=True)
        self.assertEqual([i.borrow_count for i in by_pop_desc], [55, 42, 37, 21, 19])

        self.assertEqual(merge_sort_items([], "title"), ([], 0))
        single, cmp_s = merge_sort_items([self.items[0]], "title")
        self.assertEqual(len(single), 1)
        self.assertEqual(cmp_s, 0)

    def test_binary_search_exact_prefix_multi_and_missing(self) -> None:
        exact, cmp_e = binary_search_by_title(self.items, "ieee spectrum")
        self.assertEqual([i.item_id for i in exact], ["MG-1"])
        self.assertGreater(cmp_e, 0)

        multi, cmp_m = binary_search_by_title(self.items, "Clean")
        self.assertEqual(
            [i.title for i in multi],
            ["Clean Agile", "Clean Architecture", "Clean Code"],
        )
        self.assertGreater(cmp_m, 0)

        missing, cmp_miss = binary_search_by_title(self.items, "Quantum Computing")
        self.assertEqual(missing, [])
        self.assertGreater(cmp_miss, 0)

        empty, cmp_empty = binary_search_by_title(self.items, "   ")
        self.assertEqual((empty, cmp_empty), ([], 0))


class TestDomainRecursion(unittest.TestCase):
    """Verify both recursive domain functions."""

    def test_recursive_anthology_tree_inspection(self) -> None:
        nested_sub = AnthologySeries(
            "SUB-1",
            "Nested Sub-Series",
            "Knuth",
            2011,
            total_copies=1,
            available_copies=1,
            volumes=[
                Book("V3", "Volume 3", "Knuth", 1998, total_copies=1, available_copies=0, pages=800),
                Book("V4", "Volume 4", "Knuth", 2011, total_copies=2, available_copies=2, pages=912),
            ],
        )
        root_series = AnthologySeries(
            "ROOT-1",
            "Master Set",
            "Knuth",
            2011,
            total_copies=2,
            available_copies=1,
            volumes=[
                Book("V1", "Volume 1", "Knuth", 1997, total_copies=2, available_copies=2, pages=672),
                nested_sub,
            ],
        )

        report = inspect_series_availability(root_series)
        self.assertFalse(report["all_available"])
        self.assertEqual(report["total_volumes"], 3)
        self.assertEqual(report["available_volumes"], 2)
        self.assertEqual(report["total_pages"], 672 + 800 + 912)
        self.assertEqual(report["missing_items"], ["Volume 3 (V3)"])
        self.assertGreaterEqual(len(report["tree_lines"]), 5)

        nested_sub.volumes[0].return_copy()
        report_ok = inspect_series_availability(root_series)
        self.assertTrue(report_ok["all_available"])
        self.assertEqual(report_ok["available_volumes"], 3)
        self.assertEqual(report_ok["missing_items"], [])

    def test_recursive_nested_fines(self) -> None:
        nested = {
            "2025": {
                "11": [
                    LoanRecord("B1", "Book 1", "Book", 18, 2.00, fine_paid=False),
                    LoanRecord("M1", "Mag 1", "Magazine", 11, 1.00, fine_paid=True),
                ],
                "12": [
                    LoanRecord("A1", "Series 1", "AnthologySeries", 25, 4.00, fine_paid=False),
                ],
            },
            "2026": {
                "09": [
                    LoanRecord("B2", "Book 2", "Book", 17, 1.50, fine_paid=False),
                ]
            },
        }
        self.assertEqual(calculate_nested_fines(nested), 7.50)
        self.assertEqual(calculate_nested_fines({}), 0.00)
        self.assertEqual(calculate_nested_fines(None), 0.00)


class TestManagerWaitlistAndPersistence(unittest.TestCase):
    """Verify FIFO deque waitlist promotion, JSON roundtrip, and config persistence."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_file = Path(self._tmp.name) / "library_data.json"
        self.mgr = LibraryManager(data_path=self.data_file)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fifo_waitlist_enqueue_and_popleft_promotion(self) -> None:
        self.mgr.add_item(Book("BK-900", "Rare Book", "Author", 2024, total_copies=1))
        for idx in (1, 2, 3):
            self.mgr.add_member(
                Member(f"MEM-90{idx}", f"Patron {idx}", f"p{idx}@ucsi.edu.bd", max_loans=3)
            )

        r1 = self.mgr.checkout_item("MEM-901", "BK-900")
        self.assertEqual(r1["status"], "checked_out")

        r_dup_hold = self.mgr.checkout_item("MEM-901", "BK-900")
        self.assertEqual(r_dup_hold["status"], "error")

        r2 = self.mgr.checkout_item("MEM-902", "BK-900")
        self.assertEqual(r2["status"], "waitlisted")
        self.assertEqual(r2["position"], 1)

        r2_dup = self.mgr.checkout_item("MEM-902", "BK-900")
        self.assertEqual(r2_dup["status"], "error")

        r3 = self.mgr.checkout_item("MEM-903", "BK-900")
        self.assertEqual(r3["status"], "waitlisted")
        self.assertEqual(r3["position"], 2)

        ret = self.mgr.return_item("MEM-901", "BK-900", days_held=20, mark_fine_paid=False)
        self.assertEqual(ret["status"], "returned")
        self.assertEqual(ret["fine"], 3.00)
        self.assertEqual(ret["promoted_member_id"], "MEM-902")
        self.assertEqual(list(self.mgr.waitlists["BK-900"]), ["MEM-903"])
        self.assertEqual(self.mgr.get_member_unpaid_fines("MEM-901"), 3.00)

        pay = self.mgr.pay_member_fines("MEM-901")
        self.assertEqual(pay["amount_paid"], 3.00)
        self.assertEqual(self.mgr.get_member_unpaid_fines("MEM-901"), 0.00)

    def test_json_save_reload_roundtrip_and_corrupt_recovery(self) -> None:
        self.mgr.add_item(Book("BK-999", "Roundtrip Book", "Tester", 2025, total_copies=2))
        self.mgr.add_member(Member("MEM-999", "Roundtrip User", "rt@ucsi.edu.bd", max_loans=3))
        self.mgr.checkout_item("MEM-999", "BK-999")

        reloaded = LibraryManager(data_path=self.data_file)
        self.assertFalse(reloaded.recovered_from_corrupt)
        self.assertIn("BK-999", reloaded.catalog)
        self.assertEqual(reloaded.catalog["BK-999"].available_copies, 1)
        self.assertIn("BK-999", reloaded.members["MEM-999"].active_loan_ids)
        series_report = reloaded.inspect_series("AS-301")
        self.assertEqual(series_report["total_volumes"], 4)

        self.data_file.write_text("{not valid json!!!", encoding="utf-8")
        recovered = LibraryManager(data_path=self.data_file)
        self.assertTrue(recovered.recovered_from_corrupt)
        self.assertIn("BK-101", recovered.catalog)
        self.assertIn("AS-301", recovered.catalog)

    def test_path_helper_and_theme_config_persistence(self) -> None:
        self.assertEqual(get_storage_dir(), PROJECT_ROOT)
        self.assertEqual(get_data_file_path().name, "library_data.json")

        cfg_path = Path(self._tmp.name) / "libcore_config.json"
        self.assertEqual(load_app_config(cfg_path)["theme"], "dark")
        save_app_config({"theme": "light"}, cfg_path)
        self.assertEqual(load_app_config(cfg_path)["theme"], "light")
        # Corrupt config falls back cleanly to dark
        cfg_path.write_text("{bad json", encoding="utf-8")
        self.assertEqual(load_app_config(cfg_path)["theme"], "dark")

        with tempfile.TemporaryDirectory() as fake_appdata:
            with mock.patch.object(sys, "frozen", True, create=True), mock.patch.dict(
                os.environ, {"LOCALAPPDATA": fake_appdata}
            ):
                frozen_dir = get_storage_dir()
                self.assertEqual(frozen_dir, Path(fake_appdata) / "LibCore")
                self.assertTrue(frozen_dir.exists())


class TestDesktopUIAndCopyStandards(unittest.TestCase):
    """Verify 5-view GUI, live Dark/Light switching, zero em dashes, and clean UI copy."""

    def test_ui_files_contain_no_em_dashes_or_internal_jargon(self) -> None:
        forbidden_jargon = [
            "O(n log n)",
            "O(log n)",
            "O(1)",
            "collections.deque",
            "ALGORITHM TELEMETRY",
            "Polymorphic",
            "Recursive",
            "calculate_nested_fines(",
            "inspect_series_availability",
        ]
        ui_files = [
            PROJECT_ROOT / "ui" / "app_window.py",
            PROJECT_ROOT / "ui" / "dialogs.py",
            PROJECT_ROOT / "ui" / "theme.py",
            PROJECT_ROOT / "main.py",
        ]
        for path in ui_files:
            content = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", content, f"Em dash found in {path.name}")
            # Inspect string literals inside AST to confirm zero jargon in visible UI text
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for term in forbidden_jargon:
                        self.assertNotIn(
                            term,
                            node.value,
                            f"Forbidden UI jargon {term!r} found in {path.name}: {node.value!r}",
                        )

    def test_app_window_renders_all_views_and_switches_themes(self) -> None:
        import tkinter as tk
        from ui.app_window import LibCoreApp
        from ui.theme import get_theme_name

        with tempfile.TemporaryDirectory() as tmp:
            mgr = LibraryManager(data_path=Path(tmp) / "ui_test.json")
            cfg = Path(tmp) / "libcore_config.json"
            try:
                root = tk.Tk()
            except tk.TclError as exc:
                self.skipTest(f"Display unavailable for Tkinter test: {exc}")

            root.withdraw()
            try:
                app = LibCoreApp(root, mgr, config_path=cfg)
                root.update_idletasks()
                for view_key in ("catalog", "borrow", "members", "activity", "settings"):
                    app._switch_view(view_key)
                    root.update_idletasks()

                # Switch to Light mode live and verify persistence
                app.set_theme_mode("light")
                self.assertEqual(get_theme_name(), "light")
                self.assertEqual(load_app_config(cfg)["theme"], "light")
                self.assertEqual(app._current_view, "settings")

                # Switch back to Dark mode live and verify persistence
                app.set_theme_mode("dark")
                self.assertEqual(get_theme_name(), "dark")
                self.assertEqual(load_app_config(cfg)["theme"], "dark")

                # Exercise search and category filter through UI hooks
                app._switch_view("catalog")
                app._search_var.set("Clean")
                app._run_binary_search()
                self.assertEqual(len(app.catalog_tree.get_children()), 3)
                app._clear_search()
                self.assertEqual(len(app.catalog_tree.get_children()), len(mgr.catalog))
            finally:
                root.destroy()


if __name__ == "__main__":
    verbosity = 2
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
