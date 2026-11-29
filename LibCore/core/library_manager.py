"""
Central coordinator for LibCore operations, data structures, and persistence.

Data Structures Used (and Design Rationale):
- ``catalog: dict[str, LibraryItem]``: Hash table providing O(1) average-case
  lookups, insertions, and updates by ``item_id``.
- ``members: dict[str, Member]``: Hash table providing O(1) patron retrieval
  by ``member_id``.
- ``waitlists: dict[str, deque[str]]``: Maps each out-of-stock ``item_id`` to a
  double-ended queue (``collections.deque``) for O(1) FIFO enqueue (``append``)
  and O(1) fair promotion on return (``popleft``).
- ``activity_log: list[dict]``: Ordered append-only list preserving exact
  chronological transaction history for auditing and display.
"""

from __future__ import annotations

import json
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any

from core.algorithms import (
    binary_search_by_title,
    calculate_nested_fines,
    inspect_series_availability,
    merge_sort_items,
)
from models.library_item import AnthologySeries, LibraryItem
from models.member import LoanRecord, Member
from utils.path_helper import get_data_file_path
from utils.seed_data import create_seed_data


class LibraryManager:
    """Manages catalog items, members, FIFO waitlists, activity logs, and JSON storage."""

    def __init__(self, data_path: Path | str | None = None) -> None:
        self.data_path: Path = (
            Path(data_path) if data_path is not None else get_data_file_path()
        )
        self.catalog: dict[str, LibraryItem] = {}
        self.members: dict[str, Member] = {}
        self.waitlists: dict[str, deque[str]] = {}
        self.activity_log: list[dict[str, Any]] = []
        self.last_saved_at: str | None = None
        self.recovered_from_corrupt: bool = False

        self.load_or_seed()

    # -- Logging helper -----------------------------------------------------

    def _log_event(
        self,
        action: str,
        member_id: str = "-",
        item_id: str = "-",
        details: str = "",
    ) -> None:
        self.activity_log.append(
            {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "action": action,
                "member_id": member_id,
                "item_id": item_id,
                "details": details,
            }
        )

    # -- Persistence (JSON load / save / recovery) --------------------------

    def load_or_seed(self) -> bool:
        """
        Load state from ``library_data.json``.

        If the file does not exist or contains malformed/corrupt JSON, safely
        re-seeds the database and persists a fresh valid file.

        Returns True if loaded cleanly from disk, False if re-seeded.
        """
        self.recovered_from_corrupt = False

        if not self.data_path.exists():
            self._apply_seed(reason="First-run initialization")
            return False

        try:
            raw_text = self.data_path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
            if not isinstance(payload, dict):
                raise ValueError("Root JSON payload must be an object.")
            if "catalog" not in payload or "members" not in payload:
                raise ValueError("Missing required 'catalog' or 'members' sections.")

            loaded_catalog: dict[str, LibraryItem] = {}
            for item_dict in payload.get("catalog", []):
                item = LibraryItem.from_dict(item_dict)
                loaded_catalog[item.item_id] = item

            loaded_members: dict[str, Member] = {}
            for member_dict in payload.get("members", []):
                member = Member.from_dict(member_dict)
                loaded_members[member.member_id] = member

            loaded_waitlists: dict[str, deque[str]] = {}
            for item_id, queue_list in payload.get("waitlists", {}).items():
                if item_id in loaded_catalog and isinstance(queue_list, list):
                    valid_ids = [mid for mid in queue_list if mid in loaded_members]
                    if valid_ids:
                        loaded_waitlists[item_id] = deque(valid_ids)

            loaded_log = payload.get("activity_log", [])
            if not isinstance(loaded_log, list):
                loaded_log = []

            self.catalog = loaded_catalog
            self.members = loaded_members
            self.waitlists = loaded_waitlists
            self.activity_log = loaded_log
            self.last_saved_at = payload.get("saved_at") or datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            return True
        except Exception as exc:
            self.recovered_from_corrupt = True
            self._apply_seed(reason=f"Recovered from corrupt JSON ({type(exc).__name__})")
            return False

    def _apply_seed(self, reason: str = "Seed reset") -> None:
        seed = create_seed_data()
        self.catalog = seed["catalog"]
        self.members = seed["members"]
        self.waitlists = seed["waitlists"]
        self.activity_log = seed["activity_log"]
        self._log_event(action="SYSTEM", details=reason)
        self.save()

    def reset_to_seed(self) -> None:
        """Reset all library data to default sample records and save to disk."""
        self.recovered_from_corrupt = False
        self._apply_seed(reason="Library catalog restored to sample data.")

    def save(self) -> None:
        """Atomically persist full library state to ``library_data.json``."""
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        payload = {
            "version": "1.0",
            "saved_at": now_str,
            "catalog": [item.to_dict() for item in self.catalog.values()],
            "members": [member.to_dict() for member in self.members.values()],
            "waitlists": {
                item_id: list(queue)
                for item_id, queue in self.waitlists.items()
                if len(queue) > 0
            },
            "activity_log": self.activity_log,
        }
        tmp_path = self.data_path.with_suffix(".json.tmp")
        tmp_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp_path.replace(self.data_path)
        self.last_saved_at = now_str

    # -- Catalog & Member registration --------------------------------------

    def generate_next_item_id(self, item_type: str) -> str:
        prefix_map = {"Book": "BK", "Magazine": "MG", "AnthologySeries": "AS"}
        prefix = prefix_map.get(item_type, "IT")
        highest = 100
        for existing_id in self.catalog:
            if existing_id.startswith(f"{prefix}-"):
                suffix = existing_id.split("-", 1)[1]
                if suffix.isdigit():
                    highest = max(highest, int(suffix))
        return f"{prefix}-{highest + 1}"

    def generate_next_member_id(self) -> str:
        highest = 0
        for existing_id in self.members:
            if existing_id.startswith("MEM-"):
                suffix = existing_id.split("-", 1)[1]
                if suffix.isdigit():
                    highest = max(highest, int(suffix))
        return f"MEM-{highest + 1:03d}"

    def add_item(self, item: LibraryItem) -> dict[str, Any]:
        if item.item_id in self.catalog:
            return {
                "status": "error",
                "message": f"Item ID '{item.item_id}' already exists in catalog.",
            }
        self.catalog[item.item_id] = item
        self._log_event(
            action="ITEM_ADD",
            item_id=item.item_id,
            details=(
                f"Added {item.get_item_type()} '{item.title}' by {item.author} "
                f"({item.total_copies} copies)."
            ),
        )
        self.save()
        return {
            "status": "ok",
            "message": f"Added {item.get_item_type()} '{item.title}' ({item.item_id}).",
            "item": item,
        }

    def add_member(self, member: Member) -> dict[str, Any]:
        if member.member_id in self.members:
            return {
                "status": "error",
                "message": f"Member ID '{member.member_id}' already exists.",
            }
        self.members[member.member_id] = member
        self._log_event(
            action="MEMBER_ADD",
            member_id=member.member_id,
            details=f"Registered member '{member.name}' (limit {member.max_loans}).",
        )
        self.save()
        return {
            "status": "ok",
            "message": f"Registered member {member.name} ({member.member_id}).",
            "member": member,
        }

    def toggle_member_active(self, member_id: str) -> dict[str, Any]:
        member = self.members.get(member_id)
        if not member:
            return {"status": "error", "message": f"Member '{member_id}' not found."}
        new_state = not member.is_active
        member.set_active(new_state)
        state_label = "Active" if new_state else "Inactive"
        self._log_event(
            action="MEMBER_STATUS",
            member_id=member_id,
            details=f"{member.name} status changed to {state_label}.",
        )
        self.save()
        return {
            "status": "ok",
            "is_active": new_state,
            "message": f"{member.name} ({member_id}) is now {state_label}.",
        }

    # -- Borrowing, FIFO Waitlist & Return workflows ------------------------

    def checkout_item(self, member_id: str, item_id: str) -> dict[str, Any]:
        """
        Check out an item or enqueue the patron on the item's FIFO waitlist.

        Guards:
        - Validates member & item existence.
        - Enforces active status, borrow limit, and no duplicate active loan.
        - When out of stock, prevents duplicate waitlist entries and appends to
          ``waitlists[item_id]`` (``collections.deque``).
        """
        member = self.members.get(member_id)
        if not member:
            return {"status": "error", "message": f"Member '{member_id}' not found."}

        item = self.catalog.get(item_id)
        if not item:
            return {"status": "error", "message": f"Item '{item_id}' not found."}

        allowed, reason = member.can_borrow(item_id)
        if not allowed:
            return {"status": "error", "message": reason}

        if item.available_copies > 0:
            item.checkout_copy()
            member.add_loan(item_id)

            # Remove from waitlist if they were waiting for this item.
            queue = self.waitlists.get(item_id)
            if queue and member_id in queue:
                queue.remove(member_id)
                if not queue:
                    del self.waitlists[item_id]

            self._log_event(
                action="CHECKOUT",
                member_id=member_id,
                item_id=item_id,
                details=(
                    f"{member.name} borrowed '{item.title}' "
                    f"({item.get_loan_duration()}-day loan; "
                    f"{item.available_copies}/{item.total_copies} left)."
                ),
            )
            self.save()
            return {
                "status": "checked_out",
                "member_id": member_id,
                "item_id": item_id,
                "loan_duration": item.get_loan_duration(),
                "message": (
                    f"Checked out '{item.title}' to {member.name} "
                    f"({item.get_loan_duration()}-day loan)."
                ),
            }

        # Out of stock -> FIFO Waitlist via collections.deque
        if item_id not in self.waitlists:
            self.waitlists[item_id] = deque()

        queue = self.waitlists[item_id]
        if member_id in queue:
            pos = list(queue).index(member_id) + 1
            return {
                "status": "error",
                "message": (
                    f"{member.name} is already on the waitlist for '{item.title}' "
                    f"(position #{pos})."
                ),
            }

        queue.append(member_id)
        position = len(queue)
        self._log_event(
            action="WAITLIST_ADD",
            member_id=member_id,
            item_id=item_id,
            details=f"{member.name} joined the waitlist at position #{position} for '{item.title}'.",
        )
        self.save()
        return {
            "status": "waitlisted",
            "member_id": member_id,
            "item_id": item_id,
            "position": position,
            "message": (
                f"'{item.title}' is currently checked out. {member.name} was added to the waitlist "
                f"at position #{position}."
            ),
        }

    def return_item(
        self,
        member_id: str,
        item_id: str,
        days_held: int,
        mark_fine_paid: bool = False,
        year: str | None = None,
        month: str | None = None,
    ) -> dict[str, Any]:
        """
        Return an actively borrowed item, calculate polymorphic overdue fine,
        record nested loan history, and promote the next FIFO waitlisted patron.
        """
        member = self.members.get(member_id)
        if not member:
            return {"status": "error", "message": f"Member '{member_id}' not found."}

        item = self.catalog.get(item_id)
        if not item:
            return {"status": "error", "message": f"Item '{item_id}' not found."}

        if item_id not in member.active_loan_ids:
            return {
                "status": "error",
                "message": f"{member.name} does not have an active loan for '{item.title}'.",
            }

        try:
            days = int(days_held)
            if days < 0:
                raise ValueError
        except (TypeError, ValueError):
            return {
                "status": "error",
                "message": "Days held must be a non-negative integer.",
            }

        fine = item.calculate_fine(days)
        is_paid = bool(mark_fine_paid) or fine == 0.0

        record = LoanRecord(
            item_id=item.item_id,
            item_title=item.title,
            item_type=item.get_item_type(),
            days_held=days,
            fine_amount=fine,
            fine_paid=is_paid,
        )
        member.record_loan_history(record, year=year, month=month)
        member.remove_loan(item_id)
        item.return_copy()

        fine_note = (
            f"Fine ${fine:.2f} ({'paid' if is_paid else 'unpaid'})"
            if fine > 0
            else "Returned on time ($0.00 fine)"
        )
        self._log_event(
            action="RETURN",
            member_id=member_id,
            item_id=item_id,
            details=f"{member.name} returned '{item.title}' after {days} days. {fine_note}.",
        )

        # FIFO Waitlist promotion via deque.popleft()
        promoted_member_id: str | None = None
        promoted_member_name: str | None = None
        queue = self.waitlists.get(item_id)
        if queue and len(queue) > 0:
            promoted_member_id = queue.popleft()
            if len(queue) == 0:
                del self.waitlists[item_id]
            promoted_member = self.members.get(promoted_member_id)
            promoted_member_name = (
                promoted_member.name if promoted_member else promoted_member_id
            )
            self._log_event(
                action="WAITLIST_PROMOTE",
                member_id=promoted_member_id,
                item_id=item_id,
                details=(
                    f"Reserved returned copy of '{item.title}' for next waitlisted "
                    f"patron: {promoted_member_name} ({promoted_member_id})."
                ),
            )

        self.save()

        summary_msg = f"Returned '{item.title}' from {member.name}. {fine_note}."
        if promoted_member_id:
            summary_msg += (
                f" Waitlist alert: reserved for {promoted_member_name} ({promoted_member_id})."
            )

        return {
            "status": "returned",
            "member_id": member_id,
            "item_id": item_id,
            "days_held": days,
            "fine": fine,
            "fine_paid": is_paid,
            "promoted_member_id": promoted_member_id,
            "promoted_member_name": promoted_member_name,
            "message": summary_msg,
        }

    def pay_member_fines(self, member_id: str) -> dict[str, Any]:
        member = self.members.get(member_id)
        if not member:
            return {"status": "error", "message": f"Member '{member_id}' not found."}

        amount_due = calculate_nested_fines(member.grouped_history)
        if amount_due <= 0.0:
            return {
                "status": "info",
                "amount_paid": 0.0,
                "message": f"{member.name} has no unpaid fines.",
            }

        settled_count = member.mark_all_fines_paid()
        self._log_event(
            action="FINE_PAID",
            member_id=member_id,
            details=f"Settled ${amount_due:.2f} across {settled_count} overdue loan record(s).",
        )
        self.save()
        return {
            "status": "ok",
            "amount_paid": amount_due,
            "settled_count": settled_count,
            "message": f"Marked ${amount_due:.2f} paid for {member.name} ({settled_count} record(s)).",
        }

    # -- Algorithm & Recursion facade methods -------------------------------

    def get_sorted_catalog(
        self,
        sort_by: str = "title",
        descending: bool = False,
        item_type: str = "All",
    ) -> tuple[list[LibraryItem], int]:
        """Filter catalog by item type and sort with custom Merge Sort."""
        items = list(self.catalog.values())
        if item_type != "All":
            items = [it for it in items if it.get_item_type() == item_type]
        return merge_sort_items(items, sort_by=sort_by, descending=descending)

    def search_catalog_by_title(
        self,
        query: str,
        item_type: str = "All",
    ) -> tuple[list[LibraryItem], int]:
        """Search catalog titles using custom Binary Search (exact & prefix)."""
        items = list(self.catalog.values())
        if item_type != "All":
            items = [it for it in items if it.get_item_type() == item_type]
        return binary_search_by_title(items, query)

    def inspect_series(self, item_id: str) -> dict[str, Any]:
        """Recursively inspect an AnthologySeries (or single LibraryItem)."""
        item = self.catalog.get(item_id)
        if not item:
            raise KeyError(f"Item '{item_id}' not found.")
        return inspect_series_availability(item, depth=0)

    def get_member_unpaid_fines(self, member_id: str) -> float:
        """Recursively compute total unpaid fines for a member."""
        member = self.members.get(member_id)
        if not member:
            return 0.0
        return calculate_nested_fines(member.grouped_history)

    def get_total_unpaid_fines(self) -> float:
        """Recursively compute total unpaid fines across all members."""
        total = 0.0
        for member in self.members.values():
            total += calculate_nested_fines(member.grouped_history)
        return round(total, 2)

    def get_active_loans_snapshot(self) -> list[dict[str, Any]]:
        """Return a flat list of all currently active loans for UI tables."""
        rows: list[dict[str, Any]] = []
        for member in self.members.values():
            for item_id in member.active_loan_ids:
                item = self.catalog.get(item_id)
                if item:
                    rows.append(
                        {
                            "member_id": member.member_id,
                            "member_name": member.name,
                            "item_id": item.item_id,
                            "item_title": item.title,
                            "item_type": item.get_item_type(),
                            "loan_duration": item.get_loan_duration(),
                            "fine_policy": item.get_fine_policy_description(),
                        }
                    )
        return rows

    def get_dashboard_stats(self) -> dict[str, Any]:
        items = list(self.catalog.values())
        total_copies = sum(it.total_copies for it in items)
        available_copies = sum(it.available_copies for it in items)
        out_of_stock = sum(1 for it in items if it.available_copies == 0)
        anthologies = sum(1 for it in items if isinstance(it, AnthologySeries))
        active_loans = sum(len(m.active_loan_ids) for m in self.members.values())
        waitlisted_entries = sum(len(q) for q in self.waitlists.values())
        return {
            "total_items": len(items),
            "total_copies": total_copies,
            "available_copies": available_copies,
            "out_of_stock": out_of_stock,
            "anthologies": anthologies,
            "total_members": len(self.members),
            "active_loans": active_loans,
            "waitlisted_entries": waitlisted_entries,
            "unpaid_fines": self.get_total_unpaid_fines(),
        }
