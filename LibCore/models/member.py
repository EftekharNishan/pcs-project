"""
Member and LoanRecord domain models.

Demonstrates strict encapsulation of borrower state, borrow-limit guards,
duplicate-loan prevention, and a hierarchical ``{year: {month: [LoanRecord]}}``
dictionary designed for recursive overdue-fine aggregation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any


class LoanRecord:
    """Immutable-style historical record of a completed item return."""

    def __init__(
        self,
        item_id: str,
        item_title: str,
        item_type: str,
        days_held: int,
        fine_amount: float,
        fine_paid: bool = False,
        returned_at: str | None = None,
    ) -> None:
        if int(days_held) < 0:
            raise ValueError("Days held cannot be negative.")
        if float(fine_amount) < 0:
            raise ValueError("Fine amount cannot be negative.")

        self._item_id: str = str(item_id).strip()
        self._item_title: str = str(item_title).strip()
        self._item_type: str = str(item_type).strip()
        self._days_held: int = int(days_held)
        self._fine_amount: float = round(float(fine_amount), 2)
        self._fine_paid: bool = bool(fine_paid) or self._fine_amount == 0.0
        self._returned_at: str = (
            str(returned_at).strip()
            if returned_at
            else datetime.now().strftime("%Y-%m-%d %H:%M")
        )

    @property
    def item_id(self) -> str:
        return self._item_id

    @property
    def item_title(self) -> str:
        return self._item_title

    @property
    def item_type(self) -> str:
        return self._item_type

    @property
    def days_held(self) -> int:
        return self._days_held

    @property
    def fine_amount(self) -> float:
        return self._fine_amount

    @property
    def fine_paid(self) -> bool:
        return self._fine_paid

    @property
    def returned_at(self) -> str:
        return self._returned_at

    def mark_paid(self) -> None:
        """Settle the fine on this loan record."""
        self._fine_paid = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self._item_id,
            "item_title": self._item_title,
            "item_type": self._item_type,
            "days_held": self._days_held,
            "fine_amount": self._fine_amount,
            "fine_paid": self._fine_paid,
            "returned_at": self._returned_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LoanRecord:
        return cls(
            item_id=data["item_id"],
            item_title=data["item_title"],
            item_type=data.get("item_type", "Book"),
            days_held=int(data.get("days_held", 0)),
            fine_amount=float(data.get("fine_amount", 0.0)),
            fine_paid=bool(data.get("fine_paid", False)),
            returned_at=data.get("returned_at"),
        )

    def __repr__(self) -> str:
        status = "PAID" if self._fine_paid else "UNPAID"
        return (
            f"LoanRecord(item_id={self._item_id!r}, days={self._days_held}, "
            f"fine=${self._fine_amount:.2f} [{status}])"
        )


class Member:
    """
    Registered library patron with encapsulated borrowing limits and nested
    loan history grouped as ``{year: {month: [LoanRecord, ...]}}``.
    """

    def __init__(
        self,
        member_id: str,
        name: str,
        email_or_phone: str,
        max_loans: int = 3,
        is_active: bool = True,
        active_loan_ids: list[str] | None = None,
        grouped_history: dict[str, dict[str, list[LoanRecord]]] | None = None,
    ) -> None:
        mid = str(member_id).strip()
        mname = str(name).strip()
        contact = str(email_or_phone).strip()

        if not mid:
            raise ValueError("Member ID cannot be empty.")
        if not mname:
            raise ValueError("Member name cannot be empty.")
        if not contact:
            raise ValueError("Contact email or phone cannot be empty.")
        if int(max_loans) < 1:
            raise ValueError("Max loans must be at least 1.")

        self._member_id: str = mid
        self._name: str = mname
        self._email_or_phone: str = contact
        self._max_loans: int = int(max_loans)
        self._is_active: bool = bool(is_active)
        self._active_loan_ids: list[str] = []
        if active_loan_ids:
            for item_id in active_loan_ids:
                cleaned = str(item_id).strip()
                if cleaned and cleaned not in self._active_loan_ids:
                    self._active_loan_ids.append(cleaned)

        self._grouped_history: dict[str, dict[str, list[LoanRecord]]] = {}
        if grouped_history:
            for year, months in grouped_history.items():
                year_str = str(year)
                self._grouped_history[year_str] = {}
                for month, records in months.items():
                    month_str = str(month)
                    self._grouped_history[year_str][month_str] = [
                        rec if isinstance(rec, LoanRecord) else LoanRecord.from_dict(rec)
                        for rec in records
                    ]

    # -- Properties ---------------------------------------------------------

    @property
    def member_id(self) -> str:
        return self._member_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def email_or_phone(self) -> str:
        return self._email_or_phone

    @property
    def max_loans(self) -> int:
        return self._max_loans

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def active_loan_ids(self) -> list[str]:
        return list(self._active_loan_ids)

    @property
    def grouped_history(self) -> dict[str, dict[str, list[LoanRecord]]]:
        return self._grouped_history

    # -- Validated mutators & borrowing guards ------------------------------

    def set_active(self, active: bool) -> None:
        self._is_active = bool(active)

    def can_borrow(self, item_id: str | None = None) -> tuple[bool, str]:
        """
        Validate whether this member may borrow a new item.

        Returns ``(allowed, reason_message)``.
        """
        if not self._is_active:
            return False, f"Member {self._name} ({self._member_id}) is currently inactive."
        if len(self._active_loan_ids) >= self._max_loans:
            return (
                False,
                f"Member {self._name} has reached the borrow limit "
                f"({len(self._active_loan_ids)}/{self._max_loans}).",
            )
        if item_id is not None and item_id in self._active_loan_ids:
            return (
                False,
                f"Member {self._name} already has an active loan for item {item_id}.",
            )
        return True, "Eligible to borrow."

    def add_loan(self, item_id: str) -> None:
        """Record an active loan after enforcing all borrowing guards."""
        allowed, reason = self.can_borrow(item_id)
        if not allowed:
            raise ValueError(reason)
        self._active_loan_ids.append(item_id)

    def remove_loan(self, item_id: str) -> bool:
        """Remove an item ID from active loans if currently held."""
        if item_id not in self._active_loan_ids:
            return False
        self._active_loan_ids.remove(item_id)
        return True

    def record_loan_history(
        self,
        record: LoanRecord,
        year: str | None = None,
        month: str | None = None,
    ) -> None:
        """Insert a completed LoanRecord into ``grouped_history[year][month]``."""
        now = datetime.now()
        year_key = str(year) if year else now.strftime("%Y")
        month_key = str(month) if month else now.strftime("%m")
        if year_key not in self._grouped_history:
            self._grouped_history[year_key] = {}
        if month_key not in self._grouped_history[year_key]:
            self._grouped_history[year_key][month_key] = []
        self._grouped_history[year_key][month_key].append(record)

    def mark_all_fines_paid(self) -> int:
        """Mark every unpaid LoanRecord in history as paid; return count settled."""
        settled = 0
        for months in self._grouped_history.values():
            for records in months.values():
                for rec in records:
                    if not rec.fine_paid and rec.fine_amount > 0:
                        rec.mark_paid()
                        settled += 1
        return settled

    def to_dict(self) -> dict[str, Any]:
        serialized_history: dict[str, dict[str, list[dict[str, Any]]]] = {}
        for year, months in self._grouped_history.items():
            serialized_history[year] = {}
            for month, records in months.items():
                serialized_history[year][month] = [r.to_dict() for r in records]

        return {
            "member_id": self._member_id,
            "name": self._name,
            "email_or_phone": self._email_or_phone,
            "max_loans": self._max_loans,
            "is_active": self._is_active,
            "active_loan_ids": list(self._active_loan_ids),
            "grouped_history": serialized_history,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Member:
        return cls(
            member_id=data["member_id"],
            name=data["name"],
            email_or_phone=data["email_or_phone"],
            max_loans=int(data.get("max_loans", 3)),
            is_active=bool(data.get("is_active", True)),
            active_loan_ids=list(data.get("active_loan_ids", [])),
            grouped_history=data.get("grouped_history", {}),
        )

    def __repr__(self) -> str:
        return (
            f"Member(member_id={self._member_id!r}, name={self._name!r}, "
            f"loans={len(self._active_loan_ids)}/{self._max_loans})"
        )
