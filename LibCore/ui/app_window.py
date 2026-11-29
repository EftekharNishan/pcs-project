"""
Main desktop workspace for LibCore.

Views:
1. Catalog: browse, search, sort, add items, and view multi-volume sets.
2. Loans & Waitlist: check out items, join waitlists, and process returns.
3. Members: manage member accounts, active loans, and overdue fee balances.
4. Activity: review chronological library circulation and catalog events.
5. Settings: switch Light/Dark appearance (persisted) and manage local data.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Any

from core.algorithms import calculate_nested_fines
from core.library_manager import LibraryManager
from models.library_item import AnthologySeries, LibraryItem
from ui.dialogs import (
    AddItemDialog,
    AddMemberDialog,
    ConfirmActionDialog,
    SeriesTreeDialog,
)
from ui.theme import (
    ActionButton,
    COLORS,
    CardFrame,
    FONTS,
    apply_libcore_theme,
    create_styled_treeview,
    get_theme_name,
)
from utils.path_helper import (
    get_config_file_path,
    load_app_config,
    save_app_config,
)


CATEGORY_DISPLAY_TO_MODEL = {
    "All": "All",
    "Book": "Book",
    "Magazine": "Magazine",
    "Multi-Volume Set": "AnthologySeries",
}
MODEL_TO_CATEGORY_DISPLAY = {
    "Book": "Book",
    "Magazine": "Magazine",
    "AnthologySeries": "Multi-Volume Set",
}

SORT_DISPLAY_TO_KEY = {
    "Title": "title",
    "Year": "year",
    "Most Borrowed": "popularity",
}
SORT_KEY_TO_DISPLAY = {v: k for k, v in SORT_DISPLAY_TO_KEY.items()}

ACTION_CODE_TO_LABEL = {
    "CHECKOUT": "Checkout",
    "RETURN": "Return",
    "WAITLIST_ADD": "Waitlist Added",
    "WAITLIST_PROMOTE": "Reservation Ready",
    "FINE_PAID": "Fine Paid",
    "ITEM_ADD": "Catalog Added",
    "MEMBER_ADD": "Member Added",
    "MEMBER_STATUS": "Member Status",
    "SEED_INIT": "Catalog Initialized",
    "SYSTEM": "System",
}
ACTION_FILTER_OPTIONS = [
    ("All", "All"),
    ("Checkout", "CHECKOUT"),
    ("Return", "RETURN"),
    ("Waitlist Added", "WAITLIST_ADD"),
    ("Reservation Ready", "WAITLIST_PROMOTE"),
    ("Fine Paid", "FINE_PAID"),
    ("Catalog Added", "ITEM_ADD"),
    ("Member Added", "MEMBER_ADD"),
    ("System", "SYSTEM"),
]
ACTION_LABEL_TO_CODE = dict(ACTION_FILTER_OPTIONS)

MONTH_NAMES = {
    "01": "January",
    "02": "February",
    "03": "March",
    "04": "April",
    "05": "May",
    "06": "June",
    "07": "July",
    "08": "August",
    "09": "September",
    "10": "October",
    "11": "November",
    "12": "December",
}


class LibCoreApp:
    """Primary desktop application controller for LibCore."""

    NAV_ITEMS = [
        ("catalog", "Catalog"),
        ("borrow", "Loans & Waitlist"),
        ("members", "Members"),
        ("activity", "Activity"),
        ("settings", "Settings"),
    ]

    def __init__(
        self,
        root: tk.Tk,
        manager: LibraryManager | None = None,
        config_path: Path | None = None,
    ) -> None:
        self.root = root
        self.manager = manager or LibraryManager()
        self.config_path = config_path or get_config_file_path()
        self.config = load_app_config(self.config_path)

        self.root.title("LibCore - Library Management")
        self.root.minsize(1180, 740)
        self._center_window(1280, 780)
        apply_libcore_theme(self.root, mode=self.config.get("theme", "dark"))

        # Persistent view and filter state across live theme rebuilds
        self._current_view: str = "catalog"
        self._toast_after_id: str | None = None
        self._root_container: tk.Frame | None = None

        self._sort_by: str = "title"
        self._sort_desc: bool = False
        self._type_filter_var = tk.StringVar(value="All")
        self._search_var = tk.StringVar(value="")
        self._sort_by_var = tk.StringVar(value="Title")
        self._sort_dir_var = tk.StringVar(value="Ascending")
        self._catalog_summary_var = tk.StringVar(value="")

        self._checkout_member_var = tk.StringVar()
        self._checkout_item_var = tk.StringVar()
        self._checkout_preview_var = tk.StringVar(value="Select a member and catalog item.")
        self._return_days_var = tk.StringVar(value="14")
        self._return_paid_var = tk.BooleanVar(value=False)
        self._return_preview_var = tk.StringVar(
            value="Select an active loan to calculate any overdue fee."
        )
        self._selected_return_loan: tuple[str, str] | None = None

        self._activity_filter_var = tk.StringVar(value="All")
        self._status_save_var = tk.StringVar()
        self._status_counts_var = tk.StringVar()

        self._build_interface()
        self._switch_view(self._current_view)
        self._refresh_all()

        if self.manager.recovered_from_corrupt:
            self.show_banner(
                "Saved library data was unreadable and has been restored to the default catalog.",
                level="warning",
            )

    def _center_window(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2 - 16)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _build_interface(self) -> None:
        """Build (or cleanly rebuild) the entire workspace using the active theme."""
        if self._toast_after_id:
            try:
                self.root.after_cancel(self._toast_after_id)
            except tk.TclError:
                pass
            self._toast_after_id = None

        if self._root_container is not None:
            self._root_container.destroy()

        self._nav_buttons: dict[str, tuple[tk.Frame, tk.Frame, tk.Label]] = {}
        self._views: dict[str, tk.Frame] = {}

        self._root_container = tk.Frame(self.root, bg=COLORS["bg_canvas"])
        self._root_container.pack(fill="both", expand=True)

        self._build_shell(self._root_container)
        self._build_catalog_view()
        self._build_borrow_view()
        self._build_members_view()
        self._build_activity_view()
        self._build_settings_view()

    def set_theme_mode(self, mode: str) -> None:
        """Switch between Light and Dark theme live and persist to config."""
        normalized = "light" if str(mode).strip().lower() == "light" else "dark"
        if normalized == get_theme_name():
            return

        self.config["theme"] = normalized
        save_app_config(self.config, self.config_path)
        apply_libcore_theme(self.root, mode=normalized)

        active_view = self._current_view
        self._build_interface()
        self._switch_view(active_view)
        self._refresh_all()
        label = "Light" if normalized == "light" else "Dark"
        self.show_banner(f"Switched appearance to {label} mode.", level="info")

    # -- Application Shell --------------------------------------------------

    def _build_shell(self, parent: tk.Frame) -> None:
        shell = tk.Frame(parent, bg=COLORS["bg_canvas"])
        shell.pack(fill="both", expand=True)

        # Fixed 220px left navigation rail
        self.rail = tk.Frame(shell, bg=COLORS["bg_surface"], width=220)
        self.rail.pack(side="left", fill="y")
        self.rail.pack_propagate(False)

        tk.Frame(shell, bg=COLORS["border"], width=1).pack(side="left", fill="y")

        brand_box = tk.Frame(self.rail, bg=COLORS["bg_surface"], padx=18, pady=20)
        brand_box.pack(fill="x")
        tk.Label(
            brand_box,
            text="LibCore",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["brand"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            brand_box,
            text="Library Management",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        tk.Frame(self.rail, bg=COLORS["border"], height=1).pack(fill="x", padx=14, pady=(0, 12))

        nav_container = tk.Frame(self.rail, bg=COLORS["bg_surface"])
        nav_container.pack(fill="x")

        for key, label in self.NAV_ITEMS:
            row = tk.Frame(nav_container, bg=COLORS["bg_surface"], cursor="hand2")
            row.pack(fill="x", pady=2)
            indicator = tk.Frame(row, bg=COLORS["bg_surface"], width=3)
            indicator.pack(side="left", fill="y")
            lbl = tk.Label(
                row,
                text=label,
                bg=COLORS["bg_surface"],
                fg=COLORS["text_secondary"],
                font=FONTS["body_bold"],
                anchor="w",
                padx=16,
                pady=10,
                cursor="hand2",
            )
            lbl.pack(side="left", fill="x", expand=True)

            for widget in (row, indicator, lbl):
                widget.bind("<Button-1>", lambda _e, k=key: self._switch_view(k))
                widget.bind("<Enter>", lambda _e, k=key: self._hover_nav(k, True))
                widget.bind("<Leave>", lambda _e, k=key: self._hover_nav(k, False))

            self._nav_buttons[key] = (row, indicator, lbl)

        # Quick summary card pinned at bottom of rail
        self.rail_summary = tk.Frame(self.rail, bg=COLORS["bg_surface_alt"], padx=14, pady=12)
        self.rail_summary.pack(side="bottom", fill="x", padx=12, pady=14)
        self.rail_summary.configure(
            highlightthickness=1, highlightbackground=COLORS["border"]
        )

        tk.Label(
            self.rail_summary,
            text="LIBRARY SUMMARY",
            bg=COLORS["bg_surface_alt"],
            fg=COLORS["text_muted"],
            font=FONTS["mono_small"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        self._rail_kpis: dict[str, tk.Label] = {}
        for k_key, k_label in [
            ("items", "Catalog Titles"),
            ("loans", "Active Loans"),
            ("waitlist", "Waitlist"),
            ("fines", "Unpaid Fines"),
        ]:
            line = tk.Frame(self.rail_summary, bg=COLORS["bg_surface_alt"])
            line.pack(fill="x", pady=2)
            tk.Label(
                line,
                text=k_label,
                bg=COLORS["bg_surface_alt"],
                fg=COLORS["text_secondary"],
                font=FONTS["small"],
            ).pack(side="left")
            val_lbl = tk.Label(
                line,
                text="0",
                bg=COLORS["bg_surface_alt"],
                fg=COLORS["text_primary"],
                font=FONTS["mono_bold"],
            )
            val_lbl.pack(side="right")
            self._rail_kpis[k_key] = val_lbl

        # Right main workspace
        workspace = tk.Frame(shell, bg=COLORS["bg_canvas"])
        workspace.pack(side="left", fill="both", expand=True)

        # Inline non-blocking notification banner
        self.banner_frame = tk.Frame(workspace, bg=COLORS["info_bg"])
        self.banner_accent = tk.Frame(self.banner_frame, bg=COLORS["accent"], width=4)
        self.banner_accent.pack(side="left", fill="y")
        self.banner_label = tk.Label(
            self.banner_frame,
            text="",
            bg=COLORS["info_bg"],
            fg=COLORS["text_primary"],
            font=FONTS["body"],
            anchor="w",
            padx=14,
            pady=9,
        )
        self.banner_label.pack(side="left", fill="x", expand=True)
        self.banner_close = tk.Label(
            self.banner_frame,
            text="Dismiss",
            bg=COLORS["info_bg"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
            padx=14,
            cursor="hand2",
        )
        self.banner_close.pack(side="right")
        self.banner_close.bind("<Button-1>", lambda _e: self._hide_banner())

        self.view_host = tk.Frame(workspace, bg=COLORS["bg_canvas"])
        self.view_host.pack(fill="both", expand=True, padx=22, pady=(18, 12))

        # Bottom status bar
        tk.Frame(parent, bg=COLORS["border"], height=1).pack(fill="x")
        status_bar = tk.Frame(parent, bg=COLORS["bg_surface"], height=30, padx=16)
        status_bar.pack(fill="x")
        status_bar.pack_propagate(False)

        tk.Label(
            status_bar,
            textvariable=self._status_save_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["mono_small"],
        ).pack(side="left")

        tk.Label(
            status_bar,
            textvariable=self._status_counts_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["mono_small"],
        ).pack(side="right")

    def _hover_nav(self, key: str, entering: bool) -> None:
        if key == self._current_view:
            return
        row, indicator, lbl = self._nav_buttons[key]
        bg = COLORS["bg_hover"] if entering else COLORS["bg_surface"]
        fg = COLORS["text_primary"] if entering else COLORS["text_secondary"]
        row.configure(bg=bg)
        indicator.configure(bg=bg)
        lbl.configure(bg=bg, fg=fg)

    def _switch_view(self, key: str) -> None:
        self._current_view = key
        for nav_key, (row, indicator, lbl) in self._nav_buttons.items():
            if nav_key == key:
                row.configure(bg=COLORS["bg_surface_alt"])
                indicator.configure(bg=COLORS["accent"])
                lbl.configure(bg=COLORS["bg_surface_alt"], fg=COLORS["text_primary"])
            else:
                row.configure(bg=COLORS["bg_surface"])
                indicator.configure(bg=COLORS["bg_surface"])
                lbl.configure(bg=COLORS["bg_surface"], fg=COLORS["text_secondary"])

        for v_key, frame in self._views.items():
            if v_key == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        if key == "catalog":
            self._apply_catalog_view()
        elif key == "borrow":
            self._refresh_borrow_view()
        elif key == "members":
            self._refresh_members_view()
        elif key == "activity":
            self._refresh_activity_view()
        elif key == "settings":
            self._refresh_settings_view()

    def show_banner(self, message: str, level: str = "info") -> None:
        """Display a non-blocking inline feedback banner with auto-dismiss."""
        palette = {
            "info": (COLORS["info_bg"], COLORS["accent"]),
            "success": (COLORS["success_bg"], COLORS["success"]),
            "warning": (COLORS["warning_bg"], COLORS["warning"]),
            "error": (COLORS["danger_bg"], COLORS["danger"]),
        }
        bg, accent = palette.get(level, palette["info"])
        self.banner_frame.configure(bg=bg)
        self.banner_accent.configure(bg=accent)
        self.banner_label.configure(bg=bg, fg=COLORS["text_primary"], text=message)
        self.banner_close.configure(bg=bg, fg=COLORS["text_secondary"])
        self.banner_frame.pack(fill="x", before=self.view_host)

        if self._toast_after_id:
            self.root.after_cancel(self._toast_after_id)
        self._toast_after_id = self.root.after(6500, self._hide_banner)

    def _hide_banner(self) -> None:
        self.banner_frame.pack_forget()
        self._toast_after_id = None

    # -- View 1: Catalog ----------------------------------------------------

    def _build_catalog_view(self) -> None:
        view = tk.Frame(self.view_host, bg=COLORS["bg_canvas"])
        self._views["catalog"] = view

        header = tk.Frame(view, bg=COLORS["bg_canvas"])
        header.pack(fill="x", pady=(0, 14))
        left_h = tk.Frame(header, bg=COLORS["bg_canvas"])
        left_h.pack(side="left")
        tk.Label(
            left_h,
            text="Catalog",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_primary"],
            font=FONTS["page_title"],
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            left_h,
            text="Browse, search, and manage books, magazines, and multi-volume sets.",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        right_h = tk.Frame(header, bg=COLORS["bg_canvas"])
        right_h.pack(side="right", anchor="center")
        ActionButton(
            right_h,
            "View Volumes",
            command=self._open_series_inspector,
            variant="secondary",
        ).pack(side="left", padx=(0, 8))
        ActionButton(
            right_h,
            "+ Add Item",
            command=self._open_add_item_dialog,
            variant="primary",
        ).pack(side="left")

        # KPI Cards Strip
        kpi_strip = tk.Frame(view, bg=COLORS["bg_canvas"])
        kpi_strip.pack(fill="x", pady=(0, 12))
        self._cat_kpis: dict[str, tk.Label] = {}
        for idx, (k_id, k_title, accent_color) in enumerate(
            [
                ("total_items", "Catalog Titles", COLORS["text_primary"]),
                ("available_copies", "Available Copies", COLORS["success"]),
                ("out_of_stock", "Checked Out", COLORS["warning"]),
                ("anthologies", "Multi-Volume Sets", COLORS["accent"]),
            ]
        ):
            card = CardFrame(kpi_strip, padding=12)
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 10, 0))
            kpi_strip.grid_columnconfigure(idx, weight=1)
            tk.Label(
                card.body,
                text=k_title.upper(),
                bg=COLORS["bg_surface"],
                fg=COLORS["text_muted"],
                font=FONTS["mono_small"],
                anchor="w",
            ).pack(fill="x")
            val = tk.Label(
                card.body,
                text="0",
                bg=COLORS["bg_surface"],
                fg=accent_color,
                font=FONTS["kpi_value"],
                anchor="w",
            )
            val.pack(fill="x", pady=(4, 0))
            self._cat_kpis[k_id] = val

        # Search & Filter Toolbar
        toolbar_card = CardFrame(view, padding=12)
        toolbar_card.pack(fill="x", pady=(0, 10))
        bar = toolbar_card.body

        tk.Label(
            bar,
            text="Search Title",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 8))

        search_entry = ttk.Entry(
            bar,
            textvariable=self._search_var,
            style="LibCore.TEntry",
            width=26,
        )
        search_entry.pack(side="left", padx=(0, 6))
        search_entry.bind("<Return>", lambda _e: self._run_binary_search())

        ActionButton(
            bar,
            "Search",
            command=self._run_binary_search,
            variant="primary",
            padx=10,
            pady=4,
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 4))

        ActionButton(
            bar,
            "Clear",
            command=self._clear_search,
            variant="secondary",
            padx=10,
            pady=4,
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 16))

        tk.Label(
            bar,
            text="Category",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 6))

        type_cb = ttk.Combobox(
            bar,
            textvariable=self._type_filter_var,
            values=list(CATEGORY_DISPLAY_TO_MODEL.keys()),
            state="readonly",
            style="LibCore.TCombobox",
            width=16,
        )
        type_cb.pack(side="left", padx=(0, 14))
        type_cb.bind("<<ComboboxSelected>>", lambda _e: self._apply_catalog_view())

        tk.Label(
            bar,
            text="Sort by",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 6))

        sort_cb = ttk.Combobox(
            bar,
            textvariable=self._sort_by_var,
            values=list(SORT_DISPLAY_TO_KEY.keys()),
            state="readonly",
            style="LibCore.TCombobox",
            width=14,
        )
        sort_cb.pack(side="left", padx=(0, 6))
        sort_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_sort_controls_changed())

        dir_cb = ttk.Combobox(
            bar,
            textvariable=self._sort_dir_var,
            values=["Ascending", "Descending"],
            state="readonly",
            style="LibCore.TCombobox",
            width=11,
        )
        dir_cb.pack(side="left")
        dir_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_sort_controls_changed())

        # Subtle catalog summary line
        summary_strip = tk.Frame(view, bg=COLORS["bg_surface_alt"], padx=12, pady=6)
        summary_strip.pack(fill="x", pady=(0, 10))
        summary_strip.configure(highlightthickness=1, highlightbackground=COLORS["border"])
        tk.Label(
            summary_strip,
            textvariable=self._catalog_summary_var,
            bg=COLORS["bg_surface_alt"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        # Catalog Table
        columns = [
            ("item_id", "ID", 85, "center"),
            ("title", "Title", 310, "w"),
            ("author", "Author / Editor", 190, "w"),
            ("type", "Category", 130, "center"),
            ("year", "Year", 70, "e"),
            ("copies", "Available", 95, "e"),
            ("popularity", "Borrows", 75, "e"),
            ("status", "Status", 120, "center"),
        ]
        table_frame, self.catalog_tree = create_styled_treeview(view, columns, height=13)
        table_frame.pack(fill="both", expand=True)

        self.catalog_tree.heading("title", command=lambda: self._toggle_header_sort("title"))
        self.catalog_tree.heading("year", command=lambda: self._toggle_header_sort("year"))
        self.catalog_tree.heading(
            "popularity", command=lambda: self._toggle_header_sort("popularity")
        )
        self.catalog_tree.bind("<<TreeviewSelect>>", lambda _e: self._update_item_inspector())
        self.catalog_tree.bind("<Double-1>", lambda _e: self._on_catalog_double_click())

        # Selected Item Details Bar
        insp_card = CardFrame(view, padding=12)
        insp_card.pack(fill="x", pady=(10, 0))
        insp = insp_card.body

        self._insp_title_var = tk.StringVar(value="Select an item to view catalog details.")
        self._insp_meta_var = tk.StringVar(
            value="Loan terms, edition details, waitlist count, and series volume availability appear here."
        )

        left_i = tk.Frame(insp, bg=COLORS["bg_surface"])
        left_i.pack(side="left", fill="x", expand=True)
        tk.Label(
            left_i,
            textvariable=self._insp_title_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["body_bold"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            left_i,
            textvariable=self._insp_meta_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x", pady=(3, 0))

        self._insp_checkout_btn = ActionButton(
            insp,
            "Check Out / Reserve",
            command=self._quick_jump_to_borrow,
            variant="secondary",
            padx=10,
            pady=4,
            font=FONTS["small_bold"],
        )
        self._insp_checkout_btn.pack(side="right", padx=(8, 0))

        self._insp_series_btn = ActionButton(
            insp,
            "View Volumes",
            command=self._open_series_inspector,
            variant="primary",
            padx=10,
            pady=4,
            font=FONTS["small_bold"],
        )
        self._insp_series_btn.pack(side="right")

    def _selected_model_category(self) -> str:
        return CATEGORY_DISPLAY_TO_MODEL.get(self._type_filter_var.get(), "All")

    def _toggle_header_sort(self, key: str) -> None:
        if self._sort_by == key:
            self._sort_desc = not self._sort_desc
        else:
            self._sort_by = key
            self._sort_desc = False
        self._sort_by_var.set(SORT_KEY_TO_DISPLAY.get(self._sort_by, "Title"))
        self._sort_dir_var.set("Descending" if self._sort_desc else "Ascending")
        self._search_var.set("")
        self._refresh_catalog()

    def _on_sort_controls_changed(self) -> None:
        self._sort_by = SORT_DISPLAY_TO_KEY.get(self._sort_by_var.get(), "title")
        self._sort_desc = self._sort_dir_var.get() == "Descending"
        self._search_var.set("")
        self._refresh_catalog()

    def _apply_catalog_view(self) -> None:
        if self._search_var.get().strip():
            self._run_binary_search()
        else:
            self._refresh_catalog()

    def _run_binary_search(self) -> None:
        query = self._search_var.get().strip()
        if not query:
            self._refresh_catalog()
            return
        display_cat = self._type_filter_var.get()
        model_cat = self._selected_model_category()
        matches, _ = self.manager.search_catalog_by_title(query, item_type=model_cat)
        self._populate_catalog_tree(matches)
        noun = "title" if len(matches) == 1 else "titles"
        cat_note = f" in {display_cat}" if display_cat != "All" else ""
        self._catalog_summary_var.set(
            f"Found {len(matches)} matching {noun} for \"{query}\"{cat_note}."
        )
        if not matches:
            self.show_banner(
                f"No catalog titles start with \"{query}\".",
                level="warning",
            )

    def _clear_search(self) -> None:
        self._search_var.set("")
        self._refresh_catalog()

    def _refresh_catalog(self) -> None:
        display_cat = self._type_filter_var.get()
        model_cat = self._selected_model_category()
        items, _ = self.manager.get_sorted_catalog(
            sort_by=self._sort_by,
            descending=self._sort_desc,
            item_type=model_cat,
        )
        self._update_sort_heading_indicators()
        self._populate_catalog_tree(items)
        sort_label = SORT_KEY_TO_DISPLAY.get(self._sort_by, "Title")
        order = "Descending" if self._sort_desc else "Ascending"
        noun = "item" if len(items) == 1 else "items"
        cat_note = f" in {display_cat}" if display_cat != "All" else ""
        self._catalog_summary_var.set(
            f"Showing {len(items)} {noun}{cat_note}, sorted by {sort_label} ({order})."
        )

    def _update_sort_heading_indicators(self) -> None:
        arrow = " ▼" if self._sort_desc else " ▲"
        labels = {
            "title": "Title",
            "year": "Year",
            "popularity": "Borrows",
        }
        for col, base_text in labels.items():
            suffix = arrow if self._sort_by == col else ""
            self.catalog_tree.heading(col, text=f"{base_text}{suffix}")

    def _populate_catalog_tree(self, items: list[LibraryItem]) -> None:
        self.catalog_tree.delete(*self.catalog_tree.get_children())
        for idx, item in enumerate(items):
            stripe = "even" if idx % 2 == 0 else "odd"
            q_len = len(self.manager.waitlists.get(item.item_id, ()))
            if item.available_copies > 0:
                status_text = "Available"
                status_tag = "status_ok"
            elif q_len > 0:
                status_text = f"Waitlist ({q_len})"
                status_tag = "status_warn"
            else:
                status_text = "Checked Out"
                status_tag = "status_err"

            display_type = MODEL_TO_CATEGORY_DISPLAY.get(
                item.get_item_type(), item.get_item_type()
            )
            self.catalog_tree.insert(
                "",
                "end",
                iid=item.item_id,
                values=(
                    item.item_id,
                    item.title,
                    item.author,
                    display_type,
                    item.year,
                    f"{item.available_copies} / {item.total_copies}",
                    item.borrow_count,
                    status_text,
                ),
                tags=(stripe, status_tag),
            )
        self._update_item_inspector()

    def _get_selected_catalog_item(self) -> LibraryItem | None:
        sel = self.catalog_tree.selection()
        if not sel:
            return None
        return self.manager.catalog.get(sel[0])

    def _update_item_inspector(self) -> None:
        item = self._get_selected_catalog_item()
        if not item:
            self._insp_title_var.set("Select an item to view catalog details.")
            self._insp_meta_var.set(
                "Loan terms, edition details, waitlist count, and series volume availability appear here."
            )
            return

        q_len = len(self.manager.waitlists.get(item.item_id, ()))
        display_type = MODEL_TO_CATEGORY_DISPLAY.get(
            item.get_item_type(), item.get_item_type()
        )
        self._insp_title_var.set(f"{item.item_id} | {item.title} ({display_type})")
        self._insp_meta_var.set(
            f"{item.get_detail_summary()}  |  {item.get_fine_policy_description()}  |  "
            f"Waitlist: {q_len}"
        )

    def _on_catalog_double_click(self) -> None:
        item = self._get_selected_catalog_item()
        if isinstance(item, AnthologySeries):
            self._open_series_inspector()

    def _open_series_inspector(self) -> None:
        item = self._get_selected_catalog_item()
        if item is None or not isinstance(item, AnthologySeries):
            sets = [
                it for it in self.manager.catalog.values() if isinstance(it, AnthologySeries)
            ]
            if not sets:
                self.show_banner("There are no multi-volume sets in the catalog yet.", level="warning")
                return
            item = sets[0]

        report = self.manager.inspect_series(item.item_id)
        SeriesTreeDialog(self.root, item, report)

    def _open_add_item_dialog(self) -> None:
        dlg = AddItemDialog(
            self.root,
            id_generator=self.manager.generate_next_item_id,
            on_submit=self.manager.add_item,
        )
        self.root.wait_window(dlg)
        if dlg.result_item:
            self._refresh_all()
            display_type = MODEL_TO_CATEGORY_DISPLAY.get(
                dlg.result_item.get_item_type(), dlg.result_item.get_item_type()
            )
            self.show_banner(
                f"Added {display_type} \"{dlg.result_item.title}\" ({dlg.result_item.item_id}).",
                level="success",
            )

    def _quick_jump_to_borrow(self) -> None:
        item = self._get_selected_catalog_item()
        self._switch_view("borrow")
        if item:
            for val in self.checkout_item_cb["values"]:
                if val.startswith(f"{item.item_id} |"):
                    self._checkout_item_var.set(val)
                    self._update_checkout_preview()
                    break

    # -- View 2: Loans & Waitlist -------------------------------------------

    def _build_borrow_view(self) -> None:
        view = tk.Frame(self.view_host, bg=COLORS["bg_canvas"])
        self._views["borrow"] = view

        tk.Label(
            view,
            text="Loans & Waitlist",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_primary"],
            font=FONTS["page_title"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            view,
            text="Check out catalog items, manage reservations, and process returns.",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x", pady=(2, 14))

        grid = tk.Frame(view, bg=COLORS["bg_canvas"])
        grid.pack(fill="both", expand=True)
        grid.grid_columnconfigure(0, weight=5)
        grid.grid_columnconfigure(1, weight=7)
        grid.grid_rowconfigure(0, weight=1)

        left_col = tk.Frame(grid, bg=COLORS["bg_canvas"])
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        # Card A: Check Out or Reserve
        co_card = CardFrame(left_col, padding=14)
        co_card.pack(fill="x", pady=(0, 12))
        co = co_card.body

        tk.Label(
            co,
            text="Check Out or Reserve",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        tk.Label(
            co,
            text="Member",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
            anchor="w",
        ).pack(fill="x")
        self.checkout_member_cb = ttk.Combobox(
            co,
            textvariable=self._checkout_member_var,
            state="readonly",
            style="LibCore.TCombobox",
        )
        self.checkout_member_cb.pack(fill="x", pady=(3, 10))
        self.checkout_member_cb.bind("<<ComboboxSelected>>", lambda _e: self._update_checkout_preview())

        tk.Label(
            co,
            text="Catalog Item",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
            anchor="w",
        ).pack(fill="x")
        self.checkout_item_cb = ttk.Combobox(
            co,
            textvariable=self._checkout_item_var,
            state="readonly",
            style="LibCore.TCombobox",
        )
        self.checkout_item_cb.pack(fill="x", pady=(3, 10))
        self.checkout_item_cb.bind("<<ComboboxSelected>>", lambda _e: self._update_checkout_preview())

        tk.Label(
            co,
            textvariable=self._checkout_preview_var,
            bg=COLORS["bg_surface_alt"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=390,
            padx=10,
            pady=8,
        ).pack(fill="x", pady=(0, 10))

        ActionButton(
            co,
            "Check Out / Join Waitlist",
            command=self._handle_checkout,
            variant="primary",
        ).pack(anchor="e")

        # Card B: Return Item
        ret_card = CardFrame(left_col, padding=14)
        ret_card.pack(fill="both", expand=True)
        ret = ret_card.body

        tk.Label(
            ret,
            text="Return Item",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        self._return_loan_label = tk.Label(
            ret,
            text="Select an active loan from the list to process a return.",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
            wraplength=390,
            justify="left",
        )
        self._return_loan_label.pack(fill="x", pady=(0, 10))

        days_row = tk.Frame(ret, bg=COLORS["bg_surface"])
        days_row.pack(fill="x", pady=(0, 10))
        tk.Label(
            days_row,
            text="Days Held",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 10))

        days_entry = ttk.Entry(
            days_row,
            textvariable=self._return_days_var,
            style="LibCore.TEntry",
            width=10,
        )
        days_entry.pack(side="left", padx=(0, 14))
        days_entry.bind("<KeyRelease>", lambda _e: self._update_return_fine_preview())

        ttk.Checkbutton(
            days_row,
            text="Mark fine paid now",
            variable=self._return_paid_var,
            style="LibCore.TCheckbutton",
        ).pack(side="left")

        tk.Label(
            ret,
            textvariable=self._return_preview_var,
            bg=COLORS["bg_surface_alt"],
            fg=COLORS["accent_text"],
            font=FONTS["mono_small"],
            anchor="w",
            justify="left",
            wraplength=390,
            padx=10,
            pady=8,
        ).pack(fill="x", pady=(0, 12))

        ActionButton(
            ret,
            "Process Return",
            command=self._handle_return,
            variant="success",
        ).pack(anchor="e")

        # Right column: Active Loans + Waitlist
        right_col = tk.Frame(grid, bg=COLORS["bg_canvas"])
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.grid_rowconfigure(0, weight=3)
        right_col.grid_rowconfigure(1, weight=2)
        right_col.grid_columnconfigure(0, weight=1)

        loans_card = CardFrame(right_col, padding=12)
        loans_card.grid(row=0, column=0, sticky="nsew", pady=(0, 12))
        tk.Label(
            loans_card.body,
            text="Active Loans",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        loan_cols = [
            ("member", "Member", 155, "w"),
            ("item_id", "ID", 75, "center"),
            ("title", "Title", 220, "w"),
            ("type", "Category", 115, "center"),
            ("duration", "Loan Period", 85, "e"),
        ]
        lf, self.active_loans_tree = create_styled_treeview(loans_card.body, loan_cols, height=8)
        lf.pack(fill="both", expand=True)
        self.active_loans_tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select_active_loan())

        wl_card = CardFrame(right_col, padding=12)
        wl_card.grid(row=1, column=0, sticky="nsew")
        tk.Label(
            wl_card.body,
            text="Waitlist",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        wl_cols = [
            ("item_id", "ID", 80, "center"),
            ("title", "Title", 220, "w"),
            ("depth", "Waiting", 65, "e"),
            ("queue", "Queue Order (Next in Line)", 260, "w"),
        ]
        wf, self.waitlist_tree = create_styled_treeview(wl_card.body, wl_cols, height=5)
        wf.pack(fill="both", expand=True)

    def _refresh_borrow_view(self) -> None:
        member_opts = [
            f"{m.member_id} | {m.name} ({len(m.active_loan_ids)}/{m.max_loans})"
            + ("" if m.is_active else " [Inactive]")
            for m in self.manager.members.values()
        ]
        self.checkout_member_cb["values"] = member_opts
        if member_opts and self._checkout_member_var.get() not in member_opts:
            self._checkout_member_var.set(member_opts[0])

        sorted_items, _ = self.manager.get_sorted_catalog("title", False)
        item_opts = [
            f"{it.item_id} | {it.title} ({it.available_copies}/{it.total_copies} available)"
            for it in sorted_items
        ]
        self.checkout_item_cb["values"] = item_opts
        if item_opts and self._checkout_item_var.get() not in item_opts:
            self._checkout_item_var.set(item_opts[0])

        self._update_checkout_preview()

        self.active_loans_tree.delete(*self.active_loans_tree.get_children())
        loans = self.manager.get_active_loans_snapshot()
        for idx, row in enumerate(loans):
            stripe = "even" if idx % 2 == 0 else "odd"
            iid = f"{row['member_id']}::{row['item_id']}"
            display_type = MODEL_TO_CATEGORY_DISPLAY.get(row["item_type"], row["item_type"])
            self.active_loans_tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    f"{row['member_name']} ({row['member_id']})",
                    row["item_id"],
                    row["item_title"],
                    display_type,
                    f"{row['loan_duration']} days",
                ),
                tags=(stripe,),
            )

        self._selected_return_loan = None
        if loans:
            first_iid = f"{loans[0]['member_id']}::{loans[0]['item_id']}"
            self.active_loans_tree.selection_set(first_iid)
            self._on_select_active_loan()
        else:
            self._return_loan_label.configure(text="There are no active loans right now.")
            self._return_preview_var.set("Check out an item to process returns.")

        self.waitlist_tree.delete(*self.waitlist_tree.get_children())
        for idx, (item_id, queue) in enumerate(self.manager.waitlists.items()):
            if not queue:
                continue
            item = self.manager.catalog.get(item_id)
            title = item.title if item else item_id
            ordered_names = []
            for pos, mid in enumerate(queue, start=1):
                m = self.manager.members.get(mid)
                ordered_names.append(f"#{pos} {m.name if m else mid} ({mid})")
            stripe = "even" if idx % 2 == 0 else "odd"
            self.waitlist_tree.insert(
                "",
                "end",
                values=(item_id, title, len(queue), " -> ".join(ordered_names)),
                tags=(stripe, "status_warn"),
            )

    def _parse_combo_id(self, value: str) -> str:
        return value.split("|", 1)[0].strip() if "|" in value else value.strip()

    def _update_checkout_preview(self) -> None:
        mid = self._parse_combo_id(self._checkout_member_var.get())
        iid = self._parse_combo_id(self._checkout_item_var.get())
        member = self.manager.members.get(mid)
        item = self.manager.catalog.get(iid)
        if not member or not item:
            self._checkout_preview_var.set("Select a member and catalog item.")
            return

        allowed, reason = member.can_borrow(iid)
        if not allowed:
            self._checkout_preview_var.set(f"Cannot borrow: {reason}")
        elif item.available_copies > 0:
            self._checkout_preview_var.set(
                f"Ready for checkout. {item.get_fine_policy_description()}."
            )
        else:
            q_len = len(self.manager.waitlists.get(iid, ()))
            self._checkout_preview_var.set(
                f"All copies checked out (0/{item.total_copies}). "
                f"Member will join waitlist at position #{q_len + 1}."
            )

    def _handle_checkout(self) -> None:
        mid = self._parse_combo_id(self._checkout_member_var.get())
        iid = self._parse_combo_id(self._checkout_item_var.get())
        res = self.manager.checkout_item(mid, iid)
        status = res.get("status")
        if status == "checked_out":
            self.show_banner(res["message"], level="success")
        elif status == "waitlisted":
            self.show_banner(res["message"], level="warning")
        else:
            self.show_banner(res.get("message", "Checkout failed."), level="error")
        self._refresh_all()

    def _on_select_active_loan(self) -> None:
        sel = self.active_loans_tree.selection()
        if not sel:
            self._selected_return_loan = None
            return
        mid, iid = sel[0].split("::", 1)
        self._selected_return_loan = (mid, iid)
        member = self.manager.members.get(mid)
        item = self.manager.catalog.get(iid)
        if member and item:
            display_type = MODEL_TO_CATEGORY_DISPLAY.get(
                item.get_item_type(), item.get_item_type()
            )
            self._return_loan_label.configure(
                text=f"Selected: {member.name} ({mid}) | {item.title} ({iid}, {display_type})"
            )
            self._update_return_fine_preview()

    def _update_return_fine_preview(self) -> None:
        if not self._selected_return_loan:
            return
        _, iid = self._selected_return_loan
        item = self.manager.catalog.get(iid)
        if not item:
            return
        try:
            days = int(self._return_days_var.get().strip())
            if days < 0:
                raise ValueError
            fine = item.calculate_fine(days)
            overdue = max(0, days - item.get_loan_duration())
            display_type = MODEL_TO_CATEGORY_DISPLAY.get(
                item.get_item_type(), item.get_item_type()
            )
            self._return_preview_var.set(
                f"{display_type} terms: {item.get_fine_policy_description()}\n"
                f"Held {days} day(s) ({overdue} overdue) | Overdue Fine: ${fine:.2f}"
            )
        except ValueError:
            self._return_preview_var.set("Enter a whole number of days (0 or greater).")

    def _handle_return(self) -> None:
        if not self._selected_return_loan:
            self.show_banner("Select an active loan from the list first.", level="warning")
            return
        mid, iid = self._selected_return_loan
        try:
            days = int(self._return_days_var.get().strip())
        except ValueError:
            self.show_banner("Days held must be a whole number (0 or greater).", level="error")
            return

        res = self.manager.return_item(
            member_id=mid,
            item_id=iid,
            days_held=days,
            mark_fine_paid=self._return_paid_var.get(),
        )
        if res.get("status") == "returned":
            level = "warning" if res.get("promoted_member_id") else "success"
            self.show_banner(res["message"], level=level)
        else:
            self.show_banner(res.get("message", "Return failed."), level="error")
        self._refresh_all()

    # -- View 3: Members ----------------------------------------------------

    def _build_members_view(self) -> None:
        view = tk.Frame(self.view_host, bg=COLORS["bg_canvas"])
        self._views["members"] = view

        header = tk.Frame(view, bg=COLORS["bg_canvas"])
        header.pack(fill="x", pady=(0, 14))
        left_h = tk.Frame(header, bg=COLORS["bg_canvas"])
        left_h.pack(side="left")
        tk.Label(
            left_h,
            text="Members",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_primary"],
            font=FONTS["page_title"],
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            left_h,
            text="Manage member accounts, borrowing limits, and overdue fines.",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        right_h = tk.Frame(header, bg=COLORS["bg_canvas"])
        right_h.pack(side="right")
        ActionButton(
            right_h,
            "Toggle Status",
            command=self._toggle_selected_member,
            variant="secondary",
        ).pack(side="left", padx=(0, 8))
        ActionButton(
            right_h,
            "Pay Overdue Fines",
            command=self._pay_selected_member_fines,
            variant="success",
        ).pack(side="left", padx=(0, 8))
        ActionButton(
            right_h,
            "+ Add Member",
            command=self._open_add_member_dialog,
            variant="primary",
        ).pack(side="left")

        split = tk.Frame(view, bg=COLORS["bg_canvas"])
        split.pack(fill="both", expand=True)
        split.grid_columnconfigure(0, weight=6)
        split.grid_columnconfigure(1, weight=5)
        split.grid_rowconfigure(0, weight=1)

        m_card = CardFrame(split, padding=12)
        m_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(
            m_card.body,
            text="Member Directory",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        m_cols = [
            ("member_id", "ID", 80, "center"),
            ("name", "Name", 160, "w"),
            ("contact", "Contact", 190, "w"),
            ("loans", "Loans", 70, "e"),
            ("status", "Status", 80, "center"),
            ("fines", "Overdue Fines", 100, "e"),
        ]
        mf, self.members_tree = create_styled_treeview(m_card.body, m_cols, height=16)
        mf.pack(fill="both", expand=True)
        self.members_tree.bind("<<TreeviewSelect>>", lambda _e: self._update_member_detail())

        d_card = CardFrame(split, padding=14)
        d_card.grid(row=0, column=1, sticky="nsew")
        det = d_card.body

        self._mem_detail_title = tk.StringVar(value="Select a member")
        self._mem_detail_sub = tk.StringVar(value="")
        self._mem_fine_total = tk.StringVar(value="Balance: $0.00")

        top_d = tk.Frame(det, bg=COLORS["bg_surface"])
        top_d.pack(fill="x", pady=(0, 10))
        tk.Label(
            top_d,
            textvariable=self._mem_detail_title,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(side="left")
        tk.Label(
            top_d,
            textvariable=self._mem_fine_total,
            bg=COLORS["bg_surface_alt"],
            fg=COLORS["warning"],
            font=FONTS["mono_bold"],
            padx=10,
            pady=4,
        ).pack(side="right")

        tk.Label(
            det,
            textvariable=self._mem_detail_sub,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(0, 10))

        tk.Label(
            det,
            text="Loan History & Overdue Fines",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        box_frame = tk.Frame(
            det,
            bg=COLORS["bg_input"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        box_frame.pack(fill="both", expand=True)

        self.member_history_text = tk.Text(
            box_frame,
            bg=COLORS["bg_input"],
            fg=COLORS["text_primary"],
            font=FONTS["mono_small"],
            relief="flat",
            wrap="word",
            padx=10,
            pady=10,
        )
        ms = ttk.Scrollbar(
            box_frame,
            orient="vertical",
            command=self.member_history_text.yview,
            style="LibCore.Vertical.TScrollbar",
        )
        self.member_history_text.configure(yscrollcommand=ms.set)
        self.member_history_text.pack(side="left", fill="both", expand=True)
        ms.pack(side="right", fill="y")

        self.member_history_text.tag_configure(
            "year", foreground=COLORS["accent_text"], font=FONTS["mono_bold"]
        )
        self.member_history_text.tag_configure("month", foreground=COLORS["text_primary"])
        self.member_history_text.tag_configure("unpaid", foreground=COLORS["tag_err"])
        self.member_history_text.tag_configure("paid", foreground=COLORS["tag_ok"])
        self.member_history_text.tag_configure("muted", foreground=COLORS["text_muted"])

    def _refresh_members_view(self) -> None:
        prev_sel = self.members_tree.selection()
        prev_id = prev_sel[0] if prev_sel else None

        self.members_tree.delete(*self.members_tree.get_children())
        for idx, member in enumerate(self.manager.members.values()):
            unpaid = calculate_nested_fines(member.grouped_history)
            stripe = "even" if idx % 2 == 0 else "odd"
            status_text = "Active" if member.is_active else "Inactive"
            tag_status = (
                "muted"
                if not member.is_active
                else ("status_err" if unpaid > 0 else "status_ok")
            )
            self.members_tree.insert(
                "",
                "end",
                iid=member.member_id,
                values=(
                    member.member_id,
                    member.name,
                    member.email_or_phone,
                    f"{len(member.active_loan_ids)} / {member.max_loans}",
                    status_text,
                    f"${unpaid:.2f}",
                ),
                tags=(stripe, tag_status),
            )

        if prev_id and prev_id in self.manager.members:
            self.members_tree.selection_set(prev_id)
        elif self.manager.members:
            first_id = next(iter(self.manager.members))
            self.members_tree.selection_set(first_id)
        self._update_member_detail()

    def _get_selected_member_id(self) -> str | None:
        sel = self.members_tree.selection()
        return sel[0] if sel else None

    def _update_member_detail(self) -> None:
        mid = self._get_selected_member_id()
        member = self.manager.members.get(mid) if mid else None

        self.member_history_text.configure(state="normal")
        self.member_history_text.delete("1.0", "end")

        if not member:
            self._mem_detail_title.set("Select a member")
            self._mem_detail_sub.set("")
            self._mem_fine_total.set("Balance: $0.00")
            self.member_history_text.configure(state="disabled")
            return

        total_unpaid = calculate_nested_fines(member.grouped_history)
        self._mem_detail_title.set(f"{member.name} ({member.member_id})")
        active_titles = [
            f"{iid} ({self.manager.catalog[iid].title})"
            if iid in self.manager.catalog
            else iid
            for iid in member.active_loan_ids
        ]
        loans_line = ", ".join(active_titles) if active_titles else "None"
        self._mem_detail_sub.set(
            f"Contact: {member.email_or_phone}  |  Status: {'Active' if member.is_active else 'Inactive'}  |  "
            f"Limit: {len(member.active_loan_ids)}/{member.max_loans}\n"
            f"Current Loans: {loans_line}"
        )
        self._mem_fine_total.set(f"Unpaid: ${total_unpaid:.2f}")

        if not member.grouped_history:
            self.member_history_text.insert(
                "end", "No returned loans recorded for this member yet.\n", "muted"
            )
        else:
            for year in sorted(member.grouped_history.keys()):
                months = member.grouped_history[year]
                year_unpaid = calculate_nested_fines(months)
                self.member_history_text.insert(
                    "end", f"{year}  (Unpaid: ${year_unpaid:.2f})\n", "year"
                )
                for month in sorted(months.keys()):
                    records = months[month]
                    month_unpaid = calculate_nested_fines(records)
                    month_name = MONTH_NAMES.get(month, f"Month {month}")
                    self.member_history_text.insert(
                        "end", f"  {month_name}  (Unpaid: ${month_unpaid:.2f})\n", "month"
                    )
                    for rec in records:
                        state_str = "Paid" if rec.fine_paid else "Unpaid"
                        tag = "paid" if rec.fine_paid else "unpaid"
                        display_type = MODEL_TO_CATEGORY_DISPLAY.get(
                            rec.item_type, rec.item_type
                        )
                        self.member_history_text.insert(
                            "end",
                            f"    [{state_str}] {rec.item_title} ({display_type}) | "
                            f"{rec.days_held}d | ${rec.fine_amount:.2f} | {rec.returned_at}\n",
                            tag,
                        )
                self.member_history_text.insert("end", "\n")

            self.member_history_text.insert(
                "end",
                f"Total Unpaid Balance: ${total_unpaid:.2f}\n",
                "year",
            )

        self.member_history_text.configure(state="disabled")

    def _open_add_member_dialog(self) -> None:
        dlg = AddMemberDialog(
            self.root,
            suggested_id=self.manager.generate_next_member_id(),
            on_submit=self.manager.add_member,
        )
        self.root.wait_window(dlg)
        if dlg.result_member:
            self._refresh_all()
            self.show_banner(
                f"Registered member {dlg.result_member.name} ({dlg.result_member.member_id}).",
                level="success",
            )

    def _toggle_selected_member(self) -> None:
        mid = self._get_selected_member_id()
        if not mid:
            self.show_banner("Select a member first.", level="warning")
            return
        res = self.manager.toggle_member_active(mid)
        self._refresh_all()
        self.show_banner(res["message"], level="info")

    def _pay_selected_member_fines(self) -> None:
        mid = self._get_selected_member_id()
        if not mid:
            self.show_banner("Select a member first.", level="warning")
            return
        res = self.manager.pay_member_fines(mid)
        self._refresh_all()
        level = "success" if res.get("status") == "ok" else "info"
        self.show_banner(res["message"], level=level)

    # -- View 4: Activity ---------------------------------------------------

    def _build_activity_view(self) -> None:
        view = tk.Frame(self.view_host, bg=COLORS["bg_canvas"])
        self._views["activity"] = view

        tk.Label(
            view,
            text="Activity Log",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_primary"],
            font=FONTS["page_title"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            view,
            text="Recent checkouts, returns, waitlist reservations, and catalog updates.",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x", pady=(2, 14))

        log_card = CardFrame(view, padding=12)
        log_card.pack(fill="both", expand=True)

        top_l = tk.Frame(log_card.body, bg=COLORS["bg_surface"])
        top_l.pack(fill="x", pady=(0, 8))
        tk.Label(
            top_l,
            text="Recent Events",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
        ).pack(side="left")

        filter_cb = ttk.Combobox(
            top_l,
            textvariable=self._activity_filter_var,
            values=[label for label, _code in ACTION_FILTER_OPTIONS],
            state="readonly",
            style="LibCore.TCombobox",
            width=18,
        )
        filter_cb.pack(side="right")
        filter_cb.bind("<<ComboboxSelected>>", lambda _e: self._refresh_activity_view())
        tk.Label(
            top_l,
            text="Filter by Event",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
        ).pack(side="right", padx=(0, 8))

        act_cols = [
            ("timestamp", "Date & Time", 145, "center"),
            ("action", "Event", 135, "center"),
            ("member", "Member", 90, "center"),
            ("item", "Item", 85, "center"),
            ("details", "Details", 520, "w"),
        ]
        af, self.activity_tree = create_styled_treeview(log_card.body, act_cols, height=18)
        af.pack(fill="both", expand=True)

    def _refresh_activity_view(self) -> None:
        self.activity_tree.delete(*self.activity_tree.get_children())
        selected_label = self._activity_filter_var.get()
        selected_code = ACTION_LABEL_TO_CODE.get(selected_label, "All")
        entries = list(reversed(self.manager.activity_log))
        if selected_code != "All":
            entries = [e for e in entries if e.get("action") == selected_code]

        for idx, entry in enumerate(entries):
            stripe = "even" if idx % 2 == 0 else "odd"
            action_code = entry.get("action", "")
            action_label = ACTION_CODE_TO_LABEL.get(action_code, action_code)
            tag_extra = (
                "status_warn"
                if "WAITLIST" in action_code
                else ("status_ok" if action_code in {"CHECKOUT", "RETURN", "FINE_PAID"} else "")
            )
            tags = (stripe, tag_extra) if tag_extra else (stripe,)
            self.activity_tree.insert(
                "",
                "end",
                values=(
                    entry.get("timestamp", "-"),
                    action_label,
                    entry.get("member_id", "-"),
                    entry.get("item_id", "-"),
                    entry.get("details", ""),
                ),
                tags=tags,
            )

    # -- View 5: Settings ---------------------------------------------------

    def _build_settings_view(self) -> None:
        view = tk.Frame(self.view_host, bg=COLORS["bg_canvas"])
        self._views["settings"] = view

        tk.Label(
            view,
            text="Settings",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_primary"],
            font=FONTS["page_title"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            view,
            text="Customize application appearance and manage local library files.",
            bg=COLORS["bg_canvas"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x", pady=(2, 14))

        # Appearance Card (Dark / Light switcher)
        app_card = CardFrame(view, padding=16)
        app_card.pack(fill="x", pady=(0, 14))
        ac = app_card.body

        tk.Label(
            ac,
            text="Appearance",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            ac,
            text="Choose between a crisp Light theme or a low-glare Dark theme. Your preference is saved automatically.",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x", pady=(4, 12))

        toggle_row = tk.Frame(ac, bg=COLORS["bg_surface"])
        toggle_row.pack(fill="x")

        current_mode = get_theme_name()
        ActionButton(
            toggle_row,
            "Light Mode",
            command=lambda: self.set_theme_mode("light"),
            variant="primary" if current_mode == "light" else "secondary",
            padx=18,
            pady=7,
        ).pack(side="left", padx=(0, 8))

        ActionButton(
            toggle_row,
            "Dark Mode",
            command=lambda: self.set_theme_mode("dark"),
            variant="primary" if current_mode == "dark" else "secondary",
            padx=18,
            pady=7,
        ).pack(side="left", padx=(0, 14))

        self._theme_status_label = tk.Label(
            toggle_row,
            text=f"Active theme: {'Light' if current_mode == 'light' else 'Dark'}",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
        )
        self._theme_status_label.pack(side="left")

        # Local Data & Storage Card
        store_card = CardFrame(view, padding=16)
        store_card.pack(fill="x")
        sc = store_card.body

        tk.Label(
            sc,
            text="Library Data",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            sc,
            text="All catalog items, member accounts, waitlists, and preferences are stored locally on this computer.",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x", pady=(4, 10))

        tk.Label(
            sc,
            text=f"Catalog data: {self.manager.data_path}",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["mono_small"],
            anchor="w",
        ).pack(fill="x", pady=(0, 3))

        tk.Label(
            sc,
            text=f"Settings file: {self.config_path}",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["mono_small"],
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        btn_row = tk.Frame(sc, bg=COLORS["bg_surface"])
        btn_row.pack(fill="x")

        ActionButton(
            btn_row,
            "Save Data Now",
            command=self._force_save,
            variant="primary",
        ).pack(side="left", padx=(0, 8))

        ActionButton(
            btn_row,
            "Reload from Disk",
            command=self._reload_from_disk,
            variant="secondary",
        ).pack(side="left", padx=(0, 8))

        ActionButton(
            btn_row,
            "Restore Sample Catalog",
            command=self._confirm_reset_data,
            variant="danger",
        ).pack(side="right")

    def _refresh_settings_view(self) -> None:
        current_mode = get_theme_name()
        if hasattr(self, "_theme_status_label"):
            self._theme_status_label.configure(
                text=f"Active theme: {'Light' if current_mode == 'light' else 'Dark'}"
            )

    def _force_save(self) -> None:
        self.manager.save()
        self._refresh_status_and_kpis()
        self.show_banner(f"Saved library data to {self.manager.data_path}.", level="success")

    def _reload_from_disk(self) -> None:
        loaded = self.manager.load_or_seed()
        self._refresh_all()
        if loaded:
            self.show_banner("Reloaded library data from disk.", level="info")
        else:
            self.show_banner(
                "Saved file was missing or unreadable. Restored the default sample catalog.",
                level="warning",
            )

    def _confirm_reset_data(self) -> None:
        ConfirmActionDialog(
            self.root,
            title="Restore Sample Catalog",
            message=(
                "Restoring the sample catalog will replace your current books, magazines, "
                "multi-volume sets, members, and waitlists with the default sample records.\n\n"
                "Do you want to continue?"
            ),
            confirm_label="Restore Sample Data",
            on_confirm=self._do_reset_data,
        )

    def _do_reset_data(self) -> None:
        self.manager.reset_to_seed()
        self._search_var.set("")
        self._refresh_all()
        self.show_banner("Restored the default sample library catalog.", level="info")

    # -- Global Refresh & Status Bar Sync -----------------------------------

    def _refresh_status_and_kpis(self) -> None:
        stats = self.manager.get_dashboard_stats()
        self._rail_kpis["items"].configure(text=str(stats["total_items"]))
        self._rail_kpis["loans"].configure(text=str(stats["active_loans"]))
        self._rail_kpis["waitlist"].configure(text=str(stats["waitlisted_entries"]))
        self._rail_kpis["fines"].configure(text=f"${stats['unpaid_fines']:.2f}")

        for key in ("total_items", "available_copies", "out_of_stock", "anthologies"):
            self._cat_kpis[key].configure(text=str(stats[key]))

        saved_at = self.manager.last_saved_at or "Not yet saved"
        self._status_save_var.set(f"Saved at {saved_at} | {self.manager.data_path.name}")
        self._status_counts_var.set(
            f"{stats['total_items']} titles ({stats['available_copies']}/{stats['total_copies']} copies) | "
            f"{stats['total_members']} members | {stats['active_loans']} active loans | "
            f"{stats['waitlisted_entries']} waitlisted | ${stats['unpaid_fines']:.2f} unpaid"
        )

    def _refresh_all(self) -> None:
        self._refresh_status_and_kpis()
        self._apply_catalog_view()
        self._refresh_borrow_view()
        self._refresh_members_view()
        self._refresh_activity_view()
        self._refresh_settings_view()
