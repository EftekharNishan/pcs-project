"""
Modal dialogs for LibCore:
- AddItemDialog: register a new Book, Magazine, or Multi-Volume Set.
- AddMemberDialog: register a new library member with configurable loan limit.
- SeriesTreeDialog: inspect volume availability and total page counts for a set.
- ConfirmActionDialog: confirmation prompt for destructive actions.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from models.library_item import AnthologySeries, Book, LibraryItem, Magazine
from models.member import Member
from ui.theme import ActionButton, COLORS, FONTS


DISPLAY_TO_MODEL_TYPE = {
    "Book": "Book",
    "Magazine": "Magazine",
    "Multi-Volume Set": "AnthologySeries",
}


def _center_dialog(dialog: tk.Toplevel, parent: tk.Misc, width: int, height: int) -> None:
    dialog.update_idletasks()
    px = parent.winfo_rootx()
    py = parent.winfo_rooty()
    pw = parent.winfo_width()
    ph = parent.winfo_height()
    x = px + max(0, (pw - width) // 2)
    y = py + max(0, (ph - height) // 2)
    dialog.geometry(f"{width}x{height}+{x}+{y}")


class BaseDialog(tk.Toplevel):
    """Consistent themed modal shell with Escape binding and inline error bar."""

    def __init__(self, parent: tk.Misc, title: str, width: int, height: int) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=COLORS["bg_surface"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        _center_dialog(self, parent, width, height)

        self._header = tk.Frame(self, bg=COLORS["bg_surface_alt"], height=48)
        self._header.pack(fill="x")
        self._header.pack_propagate(False)
        tk.Label(
            self._header,
            text=title,
            bg=COLORS["bg_surface_alt"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            padx=18,
        ).pack(side="left", fill="y")

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")

        self.content = tk.Frame(self, bg=COLORS["bg_surface"])
        self.content.pack(fill="both", expand=True, padx=20, pady=16)

        self.error_var = tk.StringVar(value="")
        self.error_label = tk.Label(
            self,
            textvariable=self.error_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["danger"],
            font=FONTS["small"],
            anchor="w",
            padx=20,
        )
        self.error_label.pack(fill="x", pady=(0, 6))

        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x")

        self.footer = tk.Frame(self, bg=COLORS["bg_surface_alt"], padx=18, pady=12)
        self.footer.pack(fill="x")


class AddItemDialog(BaseDialog):
    """Create a Book, Magazine, or Multi-Volume Set."""

    def __init__(
        self,
        parent: tk.Misc,
        id_generator: Callable[[str], str],
        on_submit: Callable[[LibraryItem], dict[str, Any]],
    ) -> None:
        super().__init__(parent, "Add Catalog Item", 540, 560)
        self._id_generator = id_generator
        self._on_submit = on_submit
        self.result_item: LibraryItem | None = None

        self.type_var = tk.StringVar(value="Book")
        self.id_var = tk.StringVar(value=id_generator("Book"))
        self.title_var = tk.StringVar()
        self.author_var = tk.StringVar()
        self.year_var = tk.StringVar(value="2026")
        self.copies_var = tk.StringVar(value="2")

        self.isbn_var = tk.StringVar(value="978-0000000000")
        self.genre_var = tk.StringVar(value="Computer Science")
        self.pages_var = tk.StringVar(value="320")

        self.issue_var = tk.StringVar(value="Vol. 1, Issue 1")
        self.publisher_var = tk.StringVar(value="Tech Press")
        self.price_var = tk.StringVar(value="10.00")

        self.volumes_text: tk.Text | None = None

        self._build_form()
        self._render_subtype_fields()

        ActionButton(self.footer, "Cancel", command=self.destroy, variant="secondary").pack(
            side="right", padx=(8, 0)
        )
        ActionButton(self.footer, "Add to Catalog", command=self._submit, variant="primary").pack(
            side="right"
        )

    def _add_field_row(self, parent: tk.Misc, row: int, label: str, var: tk.StringVar) -> ttk.Entry:
        tk.Label(
            parent,
            text=label,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
            anchor="w",
        ).grid(row=row, column=0, sticky="w", pady=(6, 2), padx=(0, 12))
        entry = ttk.Entry(parent, textvariable=var, style="LibCore.TEntry", width=36)
        entry.grid(row=row, column=1, sticky="ew", pady=(6, 2))
        return entry

    def _build_form(self) -> None:
        base = tk.Frame(self.content, bg=COLORS["bg_surface"])
        base.pack(fill="x")
        base.grid_columnconfigure(1, weight=1)

        tk.Label(
            base,
            text="Category",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 4), padx=(0, 12))

        type_combo = ttk.Combobox(
            base,
            textvariable=self.type_var,
            values=["Book", "Magazine", "Multi-Volume Set"],
            state="readonly",
            style="LibCore.TCombobox",
            width=34,
        )
        type_combo.grid(row=0, column=1, sticky="ew", pady=(0, 4))
        type_combo.bind("<<ComboboxSelected>>", self._on_type_change)

        self._add_field_row(base, 1, "Catalog ID", self.id_var)
        title_entry = self._add_field_row(base, 2, "Title", self.title_var)
        self._add_field_row(base, 3, "Author / Editor", self.author_var)
        self._add_field_row(base, 4, "Publication Year", self.year_var)
        self._add_field_row(base, 5, "Total Copies", self.copies_var)

        tk.Frame(self.content, bg=COLORS["border"], height=1).pack(fill="x", pady=12)

        self.subtype_frame = tk.Frame(self.content, bg=COLORS["bg_surface"])
        self.subtype_frame.pack(fill="both", expand=True)
        self.subtype_frame.grid_columnconfigure(1, weight=1)

        title_entry.focus_set()

    def _model_type(self) -> str:
        raw = self.type_var.get()
        return DISPLAY_TO_MODEL_TYPE.get(raw, raw)

    def _on_type_change(self, _event: tk.Event | None) -> None:
        self.id_var.set(self._id_generator(self._model_type()))
        self._render_subtype_fields()

    def _render_subtype_fields(self) -> None:
        for child in self.subtype_frame.winfo_children():
            child.destroy()

        item_type = self._model_type()
        if item_type == "Book":
            self._add_field_row(self.subtype_frame, 0, "ISBN", self.isbn_var)
            self._add_field_row(self.subtype_frame, 1, "Genre", self.genre_var)
            self._add_field_row(self.subtype_frame, 2, "Page Count", self.pages_var)
            policy = "Loan terms: 14 days, $0.50 per overdue day."
        elif item_type == "Magazine":
            self._add_field_row(self.subtype_frame, 0, "Issue Number", self.issue_var)
            self._add_field_row(self.subtype_frame, 1, "Publisher", self.publisher_var)
            self._add_field_row(self.subtype_frame, 2, "Cover Price ($)", self.price_var)
            policy = "Loan terms: 7 days, $0.25 per overdue day up to cover price."
        else:
            tk.Label(
                self.subtype_frame,
                text="Included Volumes (one per line: Title | Pages | Available/Total)",
                bg=COLORS["bg_surface"],
                fg=COLORS["text_secondary"],
                font=FONTS["small_bold"],
                anchor="w",
            ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

            self.volumes_text = tk.Text(
                self.subtype_frame,
                height=5,
                bg=COLORS["bg_input"],
                fg=COLORS["text_primary"],
                insertbackground=COLORS["text_primary"],
                relief="flat",
                highlightthickness=1,
                highlightbackground=COLORS["border"],
                font=FONTS["mono_small"],
                padx=8,
                pady=6,
            )
            self.volumes_text.grid(row=1, column=0, columnspan=2, sticky="ew")
            self.volumes_text.insert(
                "1.0",
                "Volume 1: Core Foundations | 380 | 2/2\n"
                "Volume 2: Advanced Practice | 440 | 1/2",
            )
            policy = "Loan terms: 21 days, $1.00 per overdue day."

        tk.Label(
            self.subtype_frame,
            text=policy,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
            anchor="w",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 0))

    def _submit(self) -> None:
        self.error_var.set("")
        try:
            item_type = self._model_type()
            item_id = self.id_var.get().strip()
            title = self.title_var.get().strip()
            author = self.author_var.get().strip()
            year = int(self.year_var.get().strip())
            copies = int(self.copies_var.get().strip())

            item: LibraryItem
            if item_type == "Book":
                item = Book(
                    item_id=item_id,
                    title=title,
                    author=author,
                    year=year,
                    total_copies=copies,
                    isbn=self.isbn_var.get().strip(),
                    genre=self.genre_var.get().strip(),
                    pages=int(self.pages_var.get().strip()),
                )
            elif item_type == "Magazine":
                item = Magazine(
                    item_id=item_id,
                    title=title,
                    author=author,
                    year=year,
                    total_copies=copies,
                    issue_number=self.issue_var.get().strip(),
                    publisher=self.publisher_var.get().strip(),
                    cover_price=float(self.price_var.get().strip()),
                )
            else:
                volumes: list[LibraryItem] = []
                raw_lines = (
                    self.volumes_text.get("1.0", "end").splitlines()
                    if self.volumes_text
                    else []
                )
                for idx, raw_line in enumerate(raw_lines, start=1):
                    line = raw_line.strip()
                    if not line:
                        continue
                    parts = [p.strip() for p in line.split("|")]
                    v_title = parts[0]
                    v_pages = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 300
                    v_avail, v_total = copies, copies
                    if len(parts) > 2 and "/" in parts[2]:
                        a_str, t_str = parts[2].split("/", 1)
                        v_avail = int(a_str.strip())
                        v_total = int(t_str.strip())
                    volumes.append(
                        Book(
                            item_id=f"{item_id}-V{idx}",
                            title=v_title,
                            author=author or "Various",
                            year=year,
                            total_copies=v_total,
                            available_copies=v_avail,
                            genre="Series Volume",
                            pages=v_pages,
                        )
                    )
                item = AnthologySeries(
                    item_id=item_id,
                    title=title,
                    author=author,
                    year=year,
                    total_copies=copies,
                    volumes=volumes,
                )

            outcome = self._on_submit(item)
            if outcome.get("status") != "ok":
                self.error_var.set(outcome.get("message", "Could not add item."))
                return

            self.result_item = item
            self.destroy()
        except ValueError as exc:
            self.error_var.set(f"Please check the entered values: {exc}")


class AddMemberDialog(BaseDialog):
    """Register a new library member."""

    def __init__(
        self,
        parent: tk.Misc,
        suggested_id: str,
        on_submit: Callable[[Member], dict[str, Any]],
    ) -> None:
        super().__init__(parent, "Add Member", 460, 340)
        self._on_submit = on_submit
        self.result_member: Member | None = None

        self.id_var = tk.StringVar(value=suggested_id)
        self.name_var = tk.StringVar()
        self.contact_var = tk.StringVar()
        self.max_loans_var = tk.StringVar(value="3")

        form = tk.Frame(self.content, bg=COLORS["bg_surface"])
        form.pack(fill="both", expand=True)
        form.grid_columnconfigure(1, weight=1)

        fields = [
            ("Member ID", self.id_var),
            ("Full Name", self.name_var),
            ("Email or Phone", self.contact_var),
            ("Borrowing Limit", self.max_loans_var),
        ]
        entries = []
        for idx, (label, var) in enumerate(fields):
            tk.Label(
                form,
                text=label,
                bg=COLORS["bg_surface"],
                fg=COLORS["text_secondary"],
                font=FONTS["small_bold"],
                anchor="w",
            ).grid(row=idx, column=0, sticky="w", pady=7, padx=(0, 12))
            ent = ttk.Entry(form, textvariable=var, style="LibCore.TEntry", width=30)
            ent.grid(row=idx, column=1, sticky="ew", pady=7)
            entries.append(ent)

        entries[1].focus_set()
        self.bind("<Return>", lambda _e: self._submit())

        ActionButton(self.footer, "Cancel", command=self.destroy, variant="secondary").pack(
            side="right", padx=(8, 0)
        )
        ActionButton(self.footer, "Add Member", command=self._submit, variant="primary").pack(
            side="right"
        )

    def _submit(self) -> None:
        self.error_var.set("")
        try:
            member = Member(
                member_id=self.id_var.get().strip(),
                name=self.name_var.get().strip(),
                email_or_phone=self.contact_var.get().strip(),
                max_loans=int(self.max_loans_var.get().strip()),
                is_active=True,
            )
            outcome = self._on_submit(member)
            if outcome.get("status") != "ok":
                self.error_var.set(outcome.get("message", "Could not register member."))
                return
            self.result_member = member
            self.destroy()
        except ValueError as exc:
            self.error_var.set(f"Please check the entered values: {exc}")


class SeriesTreeDialog(BaseDialog):
    """Display volume availability and page totals for a Multi-Volume Set."""

    def __init__(
        self,
        parent: tk.Misc,
        item: LibraryItem,
        report: dict[str, Any],
    ) -> None:
        super().__init__(parent, f"Series Volumes - {item.item_id}", 740, 520)

        status_ok = report["all_available"]
        badge_fg = COLORS["success"] if status_ok else COLORS["warning"]
        badge_bg = COLORS["success_bg"] if status_ok else COLORS["warning_bg"]
        badge_text = "ALL VOLUMES AVAILABLE" if status_ok else "PARTIALLY AVAILABLE"

        top = tk.Frame(self.content, bg=COLORS["bg_surface"])
        top.pack(fill="x", pady=(0, 12))

        tk.Label(
            top,
            text=item.title,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        ).pack(side="left")

        tk.Label(
            top,
            text=badge_text,
            bg=badge_bg,
            fg=badge_fg,
            font=FONTS["mono_small"],
            padx=10,
            pady=3,
        ).pack(side="right")

        metrics = tk.Frame(self.content, bg=COLORS["bg_surface_alt"], padx=12, pady=10)
        metrics.pack(fill="x", pady=(0, 12))

        stats_text = (
            f"Volumes Available: {report['available_volumes']} / {report['total_volumes']}    |    "
            f"Total Pages: {report['total_pages']:,}    |    "
            f"Checked Out: {len(report['missing_items'])}"
        )
        tk.Label(
            metrics,
            text=stats_text,
            bg=COLORS["bg_surface_alt"],
            fg=COLORS["text_primary"],
            font=FONTS["mono"],
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            self.content,
            text="Included Volumes and Sub-Collections",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["small_bold"],
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        text_frame = tk.Frame(
            self.content,
            bg=COLORS["bg_input"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        text_frame.pack(fill="both", expand=True)

        tree_box = tk.Text(
            text_frame,
            bg=COLORS["bg_input"],
            fg=COLORS["text_primary"],
            font=FONTS["mono"],
            relief="flat",
            wrap="none",
            padx=12,
            pady=10,
        )
        y_scroll = ttk.Scrollbar(
            text_frame, orient="vertical", command=tree_box.yview, style="LibCore.Vertical.TScrollbar"
        )
        x_scroll = ttk.Scrollbar(
            text_frame, orient="horizontal", command=tree_box.xview, style="LibCore.Horizontal.TScrollbar"
        )
        tree_box.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        tree_box.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        text_frame.grid_rowconfigure(0, weight=1)
        text_frame.grid_columnconfigure(0, weight=1)

        tree_box.tag_configure("avail", foreground=COLORS["tag_ok"])
        tree_box.tag_configure("unavail", foreground=COLORS["tag_err"])
        tree_box.tag_configure("series", foreground=COLORS["accent_text"])

        for line in report["tree_lines"]:
            tag = (
                "series"
                if "[SET:" in line
                else ("unavail" if "[CHECKED OUT]" in line else "avail")
            )
            tree_box.insert("end", line + "\n", tag)

        if report["missing_items"]:
            tree_box.insert("end", "\nCurrently Unavailable Volumes:\n", "unavail")
            for missing in report["missing_items"]:
                tree_box.insert("end", f"  - {missing}\n", "unavail")

        tree_box.configure(state="disabled")

        ActionButton(self.footer, "Close", command=self.destroy, variant="primary").pack(
            side="right"
        )


class ConfirmActionDialog(BaseDialog):
    """Confirmation prompt for destructive actions."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        message: str,
        confirm_label: str = "Confirm",
        on_confirm: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent, title, 450, 220)
        self._on_confirm = on_confirm
        self.confirmed = False

        tk.Label(
            self.content,
            text=message,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["body"],
            justify="left",
            wraplength=400,
            anchor="nw",
        ).pack(fill="both", expand=True)

        ActionButton(self.footer, "Cancel", command=self.destroy, variant="secondary").pack(
            side="right", padx=(8, 0)
        )
        ActionButton(
            self.footer, confirm_label, command=self._confirm, variant="danger"
        ).pack(side="right")

    def _confirm(self) -> None:
        self.confirmed = True
        if self._on_confirm:
            self._on_confirm()
        self.destroy()
