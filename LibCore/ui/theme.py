"""
Design tokens, typography scale, Light/Dark palettes, ttk styling, and
reusable surface components for LibCore.

Palettes:
- Light Mode: crisp black-and-white editorial surface system with a single
  restrained cobalt blue accent (#2563EB).
- Dark Mode: clean dark-and-white workspace with a single restrained cobalt
  blue accent (#2F80ED).
"""

from __future__ import annotations

import platform
import tkinter as tk
from tkinter import ttk
from typing import Callable


# -- Dual Theme Palettes ----------------------------------------------------

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "mode": "dark",
        "bg_canvas": "#0E1014",
        "bg_surface": "#161920",
        "bg_surface_alt": "#1D212A",
        "bg_row_even": "#13161C",
        "bg_row_odd": "#181C24",
        "bg_hover": "#232834",
        "bg_input": "#11141A",
        "border": "#272C37",
        "border_focus": "#2F80ED",
        "text_primary": "#F8FAFC",
        "text_secondary": "#A1A9B8",
        "text_muted": "#737C8C",
        "accent": "#2F80ED",
        "accent_hover": "#256CC9",
        "accent_active": "#1E58A5",
        "accent_fg": "#FFFFFF",
        "accent_text": "#79C0FF",
        "success": "#3FB950",
        "success_bg": "#13261A",
        "success_btn_bg": "#1A3824",
        "success_btn_hover": "#224B30",
        "success_btn_fg": "#B7F5C4",
        "warning": "#D29922",
        "warning_bg": "#261F12",
        "danger": "#F85149",
        "danger_bg": "#2A1517",
        "danger_btn_bg": "#3A1C20",
        "danger_btn_hover": "#522329",
        "danger_btn_fg": "#FF9B95",
        "info_bg": "#132033",
        "selection_bg": "#1E3A5F",
        "selection_fg": "#F8FAFC",
        "scroll_thumb": "#2D3340",
        "scroll_active": "#3F4758",
        "tag_ok": "#56D364",
        "tag_warn": "#E3B341",
        "tag_err": "#FF7B72",
    },
    "light": {
        "mode": "light",
        "bg_canvas": "#F6F7F9",
        "bg_surface": "#FFFFFF",
        "bg_surface_alt": "#F0F2F5",
        "bg_row_even": "#FFFFFF",
        "bg_row_odd": "#F8F9FB",
        "bg_hover": "#E8ECEF",
        "bg_input": "#FFFFFF",
        "border": "#DCE0E6",
        "border_focus": "#2563EB",
        "text_primary": "#0F1419",
        "text_secondary": "#4B5563",
        "text_muted": "#6B7280",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_active": "#1E40AF",
        "accent_fg": "#FFFFFF",
        "accent_text": "#1D4ED8",
        "success": "#15803D",
        "success_bg": "#ECFDF3",
        "success_btn_bg": "#15803D",
        "success_btn_hover": "#166534",
        "success_btn_fg": "#FFFFFF",
        "warning": "#B45309",
        "warning_bg": "#FEF3C7",
        "danger": "#B91C1C",
        "danger_bg": "#FEE2E2",
        "danger_btn_bg": "#FEF2F2",
        "danger_btn_hover": "#FEE2E2",
        "danger_btn_fg": "#B91C1C",
        "info_bg": "#EFF6FF",
        "selection_bg": "#DBEAFE",
        "selection_fg": "#0F1419",
        "scroll_thumb": "#C4CBD4",
        "scroll_active": "#9CA5B2",
        "tag_ok": "#15803D",
        "tag_warn": "#B45309",
        "tag_err": "#B91C1C",
    },
}

# Active palette dictionary mutated in place when switching themes.
COLORS: dict[str, str] = dict(THEMES["dark"])


def get_theme_name() -> str:
    """Return the active theme name ('dark' or 'light')."""
    return COLORS["mode"]


def set_theme(mode: str) -> str:
    """Switch the active COLORS dictionary to 'light' or 'dark'."""
    normalized = "light" if str(mode).strip().lower() == "light" else "dark"
    COLORS.clear()
    COLORS.update(THEMES[normalized])
    return normalized


# -- Typography Tokens ------------------------------------------------------

def _sans_family() -> str:
    return "Segoe UI" if platform.system() == "Windows" else "Helvetica"


def _mono_family() -> str:
    return "Consolas" if platform.system() == "Windows" else "Courier New"


SANS = _sans_family()
MONO = _mono_family()

FONTS = {
    "brand": (SANS, 16, "bold"),
    "page_title": (SANS, 17, "bold"),
    "section": (SANS, 11, "bold"),
    "body": (SANS, 10),
    "body_bold": (SANS, 10, "bold"),
    "small": (SANS, 9),
    "small_bold": (SANS, 9, "bold"),
    "kpi_value": (SANS, 18, "bold"),
    "kpi_label": (SANS, 9),
    "mono": (MONO, 10),
    "mono_small": (MONO, 9),
    "mono_bold": (MONO, 10, "bold"),
}


# -- ttk Theme Configuration ------------------------------------------------

def apply_libcore_theme(root: tk.Tk, mode: str | None = None) -> ttk.Style:
    """Configure ttk styles on the 'clam' theme for the active Light or Dark mode."""
    if mode is not None:
        set_theme(mode)

    root.configure(bg=COLORS["bg_canvas"])
    style = ttk.Style(root)

    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        ".",
        background=COLORS["bg_canvas"],
        foreground=COLORS["text_primary"],
        fieldbackground=COLORS["bg_input"],
        bordercolor=COLORS["border"],
        darkcolor=COLORS["bg_surface"],
        lightcolor=COLORS["bg_surface"],
        troughcolor=COLORS["bg_row_even"],
        font=FONTS["body"],
    )

    style.configure("TFrame", background=COLORS["bg_canvas"])
    style.configure("Surface.TFrame", background=COLORS["bg_surface"])
    style.configure(
        "TLabel",
        background=COLORS["bg_canvas"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )
    style.configure(
        "Surface.TLabel",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )
    style.configure(
        "Muted.TLabel",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_secondary"],
        font=FONTS["small"],
    )

    style.configure(
        "LibCore.TEntry",
        fieldbackground=COLORS["bg_input"],
        foreground=COLORS["text_primary"],
        insertcolor=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=(10, 6),
    )
    style.map(
        "LibCore.TEntry",
        bordercolor=[("focus", COLORS["border_focus"])],
        lightcolor=[("focus", COLORS["border_focus"])],
    )

    style.configure(
        "LibCore.TCombobox",
        fieldbackground=COLORS["bg_input"],
        background=COLORS["bg_surface_alt"],
        foreground=COLORS["text_primary"],
        arrowcolor=COLORS["text_secondary"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=(8, 5),
    )
    style.map(
        "LibCore.TCombobox",
        fieldbackground=[("readonly", COLORS["bg_input"])],
        foreground=[("readonly", COLORS["text_primary"])],
        bordercolor=[("focus", COLORS["border_focus"])],
        arrowcolor=[("active", COLORS["text_primary"])],
    )

    root.option_add("*TCombobox*Listbox.background", COLORS["bg_surface"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["text_primary"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["accent_fg"])
    root.option_add("*TCombobox*Listbox.font", FONTS["body"])

    style.configure(
        "LibCore.TCheckbutton",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        indicatorcolor=COLORS["bg_input"],
        indicatorrelief="flat",
        font=FONTS["body"],
    )
    style.map(
        "LibCore.TCheckbutton",
        background=[("active", COLORS["bg_surface"])],
        indicatorcolor=[("selected", COLORS["accent"])],
    )

    style.configure(
        "LibCore.Treeview",
        background=COLORS["bg_row_even"],
        fieldbackground=COLORS["bg_row_even"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        borderwidth=0,
        rowheight=28,
        font=FONTS["body"],
    )
    style.map(
        "LibCore.Treeview",
        background=[("selected", COLORS["selection_bg"])],
        foreground=[("selected", COLORS["selection_fg"])],
    )
    style.configure(
        "LibCore.Treeview.Heading",
        background=COLORS["bg_surface_alt"],
        foreground=COLORS["text_secondary"],
        bordercolor=COLORS["border"],
        relief="flat",
        padding=(8, 6),
        font=FONTS["small_bold"],
    )
    style.map(
        "LibCore.Treeview.Heading",
        background=[("active", COLORS["bg_hover"])],
        foreground=[("active", COLORS["text_primary"])],
    )

    for orient in ("Vertical", "Horizontal"):
        style.configure(
            f"LibCore.{orient}.TScrollbar",
            background=COLORS["scroll_thumb"],
            troughcolor=COLORS["bg_row_even"],
            bordercolor=COLORS["bg_row_even"],
            arrowcolor=COLORS["text_muted"],
            relief="flat",
            width=10,
        )
        style.map(
            f"LibCore.{orient}.TScrollbar",
            background=[("active", COLORS["scroll_active"]), ("pressed", COLORS["accent"])],
        )

    return style


# -- Reusable Surface & Button Components -----------------------------------

class CardFrame(tk.Frame):
    """Elevated surface container with a subtle 1px hairline border."""

    def __init__(self, parent: tk.Misc, padding: int = 14, **kwargs) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_surface"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["border"],
            **kwargs,
        )
        self.body = tk.Frame(self, bg=COLORS["bg_surface"])
        self.body.pack(fill="both", expand=True, padx=padding, pady=padding)


class ActionButton(tk.Button):
    """Flat, crisp, keyboard-accessible button styled for the active theme."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        variant: str = "secondary",
        padx: int = 12,
        pady: int = 6,
        font=None,
        **kwargs,
    ) -> None:
        variants = {
            "primary": (
                COLORS["accent"],
                COLORS["accent_hover"],
                COLORS["accent_active"],
                COLORS["accent_fg"],
                COLORS["accent"],
            ),
            "secondary": (
                COLORS["bg_surface_alt"],
                COLORS["bg_hover"],
                COLORS["bg_hover"],
                COLORS["text_primary"],
                COLORS["border"],
            ),
            "danger": (
                COLORS["danger_btn_bg"],
                COLORS["danger_btn_hover"],
                COLORS["danger_btn_hover"],
                COLORS["danger_btn_fg"],
                COLORS["danger"],
            ),
            "success": (
                COLORS["success_btn_bg"],
                COLORS["success_btn_hover"],
                COLORS["success"],
                COLORS["success_btn_fg"],
                COLORS["success"],
            ),
        }
        bg, hover, active, fg, border = variants.get(variant, variants["secondary"])
        self._bg_normal = bg
        self._bg_hover = hover

        super().__init__(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=active,
            activeforeground=fg,
            disabledforeground=COLORS["text_muted"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=border,
            highlightcolor=COLORS["border_focus"],
            cursor="hand2",
            padx=padx,
            pady=pady,
            font=font or FONTS["body_bold"],
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event: tk.Event) -> None:
        if str(self["state"]) != "disabled":
            self.configure(bg=self._bg_hover)

    def _on_leave(self, _event: tk.Event) -> None:
        self.configure(bg=self._bg_normal)


def create_styled_treeview(
    parent: tk.Misc,
    columns: list[tuple[str, str, int, str]],
    height: int = 12,
) -> tuple[tk.Frame, ttk.Treeview]:
    """
    Create a framed Treeview with vertical and horizontal scrollbars and
    alternating row tags styled for the active theme.

    ``columns`` entries: ``(col_id, heading_text, width_px, anchor)``
    """
    container = tk.Frame(
        parent,
        bg=COLORS["bg_row_even"],
        highlightthickness=1,
        highlightbackground=COLORS["border"],
    )

    col_ids = [c[0] for c in columns]
    tree = ttk.Treeview(
        container,
        columns=col_ids,
        show="headings",
        style="LibCore.Treeview",
        height=height,
        selectmode="browse",
    )

    for col_id, heading, width, anchor in columns:
        tree.heading(col_id, text=heading, anchor=anchor)
        tree.column(col_id, width=width, minwidth=max(50, width // 2), anchor=anchor)

    v_scroll = ttk.Scrollbar(
        container,
        orient="vertical",
        command=tree.yview,
        style="LibCore.Vertical.TScrollbar",
    )
    h_scroll = ttk.Scrollbar(
        container,
        orient="horizontal",
        command=tree.xview,
        style="LibCore.Horizontal.TScrollbar",
    )
    tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

    tree.grid(row=0, column=0, sticky="nsew")
    v_scroll.grid(row=0, column=1, sticky="ns")
    h_scroll.grid(row=1, column=0, sticky="ew")

    container.grid_rowconfigure(0, weight=1)
    container.grid_columnconfigure(0, weight=1)

    tree.tag_configure("even", background=COLORS["bg_row_even"])
    tree.tag_configure("odd", background=COLORS["bg_row_odd"])
    tree.tag_configure("status_ok", foreground=COLORS["tag_ok"])
    tree.tag_configure("status_warn", foreground=COLORS["tag_warn"])
    tree.tag_configure("status_err", foreground=COLORS["tag_err"])
    tree.tag_configure("muted", foreground=COLORS["text_muted"])

    return container, tree
