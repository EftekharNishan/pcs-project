"""
Library item OOP hierarchy demonstrating all four pillars of OOP:

1. Abstraction: ``LibraryItem(ABC)`` defines the common contract via abstract
   methods (``get_item_type``, ``get_loan_duration``, ``calculate_fine``,
   ``to_dict``).
2. Encapsulation: Inventory counts, identifiers, and metadata are stored in
   protected attributes exposed via read-only properties and validated mutator
   methods (``checkout_copy``, ``return_copy``) that guarantee invariants
   (e.g., ``0 <= available_copies <= total_copies``).
3. Inheritance: ``Book``, ``Magazine``, and ``AnthologySeries`` extend
   ``LibraryItem`` with specialized domain attributes.
4. Polymorphism: Each subclass overrides fine calculation rules, loan
   durations, detail summaries, and serialization under a uniform interface.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LibraryItem(ABC):
    """Abstract base class for every catalogable item in LibCore."""

    def __init__(
        self,
        item_id: str,
        title: str,
        author: str,
        year: int,
        total_copies: int = 1,
        available_copies: int | None = None,
        borrow_count: int = 0,
    ) -> None:
        item_id_clean = str(item_id).strip()
        title_clean = str(title).strip()
        author_clean = str(author).strip()

        if not item_id_clean:
            raise ValueError("Item ID cannot be empty.")
        if not title_clean:
            raise ValueError("Item title cannot be empty.")
        if not author_clean:
            raise ValueError("Item author cannot be empty.")
        if int(year) < 1000 or int(year) > 2100:
            raise ValueError("Publication year must be between 1000 and 2100.")
        if int(total_copies) < 1:
            raise ValueError("Total copies must be at least 1.")

        total = int(total_copies)
        avail = total if available_copies is None else int(available_copies)
        if avail < 0 or avail > total:
            raise ValueError(
                f"Available copies ({avail}) must be between 0 and total copies ({total})."
            )
        if int(borrow_count) < 0:
            raise ValueError("Borrow count cannot be negative.")

        self._item_id: str = item_id_clean
        self._title: str = title_clean
        self._author: str = author_clean
        self._year: int = int(year)
        self._total_copies: int = total
        self._available_copies: int = avail
        self._borrow_count: int = int(borrow_count)

    # -- Encapsulated read-only properties ----------------------------------

    @property
    def item_id(self) -> str:
        return self._item_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def author(self) -> str:
        return self._author

    @property
    def year(self) -> int:
        return self._year

    @property
    def total_copies(self) -> int:
        return self._total_copies

    @property
    def available_copies(self) -> int:
        return self._available_copies

    @property
    def borrow_count(self) -> int:
        return self._borrow_count

    @property
    def is_available(self) -> bool:
        return self._available_copies > 0

    # -- Validated inventory mutators ---------------------------------------

    def checkout_copy(self) -> bool:
        """Decrement available stock and increment borrow count if in stock."""
        if self._available_copies <= 0:
            return False
        self._available_copies -= 1
        self._borrow_count += 1
        return True

    def return_copy(self) -> bool:
        """Increment available stock without ever exceeding total copies."""
        if self._available_copies >= self._total_copies:
            return False
        self._available_copies += 1
        return True

    def add_copies(self, count: int) -> None:
        """Increase both total and available copies by a positive count."""
        if int(count) < 1:
            raise ValueError("Additional copy count must be at least 1.")
        self._total_copies += int(count)
        self._available_copies += int(count)

    # -- Abstract polymorphic interface -------------------------------------

    @abstractmethod
    def get_item_type(self) -> str:
        """Return human-readable item category."""

    @abstractmethod
    def get_loan_duration(self) -> int:
        """Return standard loan duration in days."""

    @abstractmethod
    def calculate_fine(self, days_held: int) -> float:
        """Compute overdue fine in USD given total days the item was held."""

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Serialize item state into a JSON-compatible dictionary."""

    def get_fine_policy_description(self) -> str:
        """Return a concise description of the item's loan and fine rule."""
        return f"{self.get_loan_duration()} days standard loan"

    def get_detail_summary(self) -> str:
        """Return subtype-specific metadata summary for UI display."""
        return f"{self.author} ({self.year})"

    def _base_dict(self) -> dict[str, Any]:
        return {
            "type": self.get_item_type(),
            "item_id": self._item_id,
            "title": self._title,
            "author": self._author,
            "year": self._year,
            "total_copies": self._total_copies,
            "available_copies": self._available_copies,
            "borrow_count": self._borrow_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LibraryItem:
        """Polymorphic factory reconstructing the proper LibraryItem subclass."""
        item_type = str(data.get("type", "")).strip()
        if item_type == "Book":
            return Book.from_dict(data)
        if item_type == "Magazine":
            return Magazine.from_dict(data)
        if item_type == "AnthologySeries":
            return AnthologySeries.from_dict(data)
        raise ValueError(f"Unsupported LibraryItem type: {item_type!r}")

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(item_id={self._item_id!r}, "
            f"title={self._title!r}, available={self._available_copies}/{self._total_copies})"
        )


class Book(LibraryItem):
    """Standard monograph/textbook: 14-day loan, $0.50 per overdue day."""

    LOAN_DAYS: int = 14
    DAILY_FINE_RATE: float = 0.50

    def __init__(
        self,
        item_id: str,
        title: str,
        author: str,
        year: int,
        total_copies: int = 1,
        available_copies: int | None = None,
        borrow_count: int = 0,
        isbn: str = "",
        genre: str = "General",
        pages: int = 200,
    ) -> None:
        super().__init__(
            item_id=item_id,
            title=title,
            author=author,
            year=year,
            total_copies=total_copies,
            available_copies=available_copies,
            borrow_count=borrow_count,
        )
        if int(pages) < 1:
            raise ValueError("Page count must be at least 1.")
        self._isbn: str = str(isbn).strip() or "N/A"
        self._genre: str = str(genre).strip() or "General"
        self._pages: int = int(pages)

    @property
    def isbn(self) -> str:
        return self._isbn

    @property
    def genre(self) -> str:
        return self._genre

    @property
    def pages(self) -> int:
        return self._pages

    def get_item_type(self) -> str:
        return "Book"

    def get_loan_duration(self) -> int:
        return self.LOAN_DAYS

    def calculate_fine(self, days_held: int) -> float:
        if int(days_held) < 0:
            raise ValueError("Days held cannot be negative.")
        overdue_days = max(0, int(days_held) - self.LOAN_DAYS)
        return round(overdue_days * self.DAILY_FINE_RATE, 2)

    def get_fine_policy_description(self) -> str:
        return f"{self.LOAN_DAYS}-day loan | ${self.DAILY_FINE_RATE:.2f}/day overdue"

    def get_detail_summary(self) -> str:
        return f"ISBN {self._isbn} | {self._genre} | {self._pages} pages"

    def to_dict(self) -> dict[str, Any]:
        payload = self._base_dict()
        payload.update(
            {
                "isbn": self._isbn,
                "genre": self._genre,
                "pages": self._pages,
            }
        )
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Book:
        return cls(
            item_id=data["item_id"],
            title=data["title"],
            author=data["author"],
            year=int(data["year"]),
            total_copies=int(data.get("total_copies", 1)),
            available_copies=int(data.get("available_copies", data.get("total_copies", 1))),
            borrow_count=int(data.get("borrow_count", 0)),
            isbn=str(data.get("isbn", "N/A")),
            genre=str(data.get("genre", "General")),
            pages=int(data.get("pages", 200)),
        )


class Magazine(LibraryItem):
    """Periodical issue: 7-day loan, $0.25/day capped at cover_price ($10.00 default)."""

    LOAN_DAYS: int = 7
    DAILY_FINE_RATE: float = 0.25

    def __init__(
        self,
        item_id: str,
        title: str,
        author: str,
        year: int,
        total_copies: int = 1,
        available_copies: int | None = None,
        borrow_count: int = 0,
        issue_number: str = "Issue 1",
        publisher: str = "Independent",
        cover_price: float = 10.00,
    ) -> None:
        super().__init__(
            item_id=item_id,
            title=title,
            author=author,
            year=year,
            total_copies=total_copies,
            available_copies=available_copies,
            borrow_count=borrow_count,
        )
        if float(cover_price) <= 0:
            raise ValueError("Cover price must be positive.")
        self._issue_number: str = str(issue_number).strip() or "Issue 1"
        self._publisher: str = str(publisher).strip() or "Independent"
        self._cover_price: float = round(float(cover_price), 2)

    @property
    def issue_number(self) -> str:
        return self._issue_number

    @property
    def publisher(self) -> str:
        return self._publisher

    @property
    def cover_price(self) -> float:
        return self._cover_price

    def get_item_type(self) -> str:
        return "Magazine"

    def get_loan_duration(self) -> int:
        return self.LOAN_DAYS

    def calculate_fine(self, days_held: int) -> float:
        if int(days_held) < 0:
            raise ValueError("Days held cannot be negative.")
        overdue_days = max(0, int(days_held) - self.LOAN_DAYS)
        raw_fine = overdue_days * self.DAILY_FINE_RATE
        return round(min(raw_fine, self._cover_price), 2)

    def get_fine_policy_description(self) -> str:
        return (
            f"{self.LOAN_DAYS}-day loan | ${self.DAILY_FINE_RATE:.2f}/day overdue "
            f"(max ${self._cover_price:.2f})"
        )

    def get_detail_summary(self) -> str:
        return f"{self._issue_number} | {self._publisher} | Cover ${self._cover_price:.2f}"

    def to_dict(self) -> dict[str, Any]:
        payload = self._base_dict()
        payload.update(
            {
                "issue_number": self._issue_number,
                "publisher": self._publisher,
                "cover_price": self._cover_price,
            }
        )
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Magazine:
        return cls(
            item_id=data["item_id"],
            title=data["title"],
            author=data["author"],
            year=int(data["year"]),
            total_copies=int(data.get("total_copies", 1)),
            available_copies=int(data.get("available_copies", data.get("total_copies", 1))),
            borrow_count=int(data.get("borrow_count", 0)),
            issue_number=str(data.get("issue_number", "Issue 1")),
            publisher=str(data.get("publisher", "Independent")),
            cover_price=float(data.get("cover_price", 10.00)),
        )


class AnthologySeries(LibraryItem):
    """
    Composite multi-volume collection: 21-day loan, $1.00 per overdue day.

    Contains ``volumes: list[LibraryItem]``, allowing nested ``Book`` items and
    sub-``AnthologySeries`` collections so recursive tree traversal can inspect
    availability, total volume count, and aggregate page count across arbitrary
    nesting depths.
    """

    LOAN_DAYS: int = 21
    DAILY_FINE_RATE: float = 1.00

    def __init__(
        self,
        item_id: str,
        title: str,
        author: str,
        year: int,
        total_copies: int = 1,
        available_copies: int | None = None,
        borrow_count: int = 0,
        volumes: list[LibraryItem] | None = None,
    ) -> None:
        super().__init__(
            item_id=item_id,
            title=title,
            author=author,
            year=year,
            total_copies=total_copies,
            available_copies=available_copies,
            borrow_count=borrow_count,
        )
        self._volumes: list[LibraryItem] = []
        if volumes:
            for vol in volumes:
                self.add_volume(vol)

    @property
    def volumes(self) -> list[LibraryItem]:
        """Return a shallow copy of child volumes to protect internal state."""
        return list(self._volumes)

    def add_volume(self, volume: LibraryItem) -> None:
        """Append a validated LibraryItem volume (Book, Magazine, or sub-series)."""
        if not isinstance(volume, LibraryItem):
            raise TypeError("Volume must be a LibraryItem instance.")
        if volume is self or volume.item_id == self._item_id:
            raise ValueError("An AnthologySeries cannot contain itself.")
        self._volumes.append(volume)

    def get_item_type(self) -> str:
        return "AnthologySeries"

    def get_loan_duration(self) -> int:
        return self.LOAN_DAYS

    def calculate_fine(self, days_held: int) -> float:
        if int(days_held) < 0:
            raise ValueError("Days held cannot be negative.")
        overdue_days = max(0, int(days_held) - self.LOAN_DAYS)
        return round(overdue_days * self.DAILY_FINE_RATE, 2)

    def get_fine_policy_description(self) -> str:
        return f"{self.LOAN_DAYS}-day loan | ${self.DAILY_FINE_RATE:.2f}/day overdue"

    def get_detail_summary(self) -> str:
        count = len(self._volumes)
        label = "volume" if count == 1 else "volumes"
        return f"{count} included {label} | Multi-volume set"

    def to_dict(self) -> dict[str, Any]:
        payload = self._base_dict()
        payload["volumes"] = [vol.to_dict() for vol in self._volumes]
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AnthologySeries:
        child_volumes = [
            LibraryItem.from_dict(v) for v in data.get("volumes", [])
        ]
        return cls(
            item_id=data["item_id"],
            title=data["title"],
            author=data["author"],
            year=int(data["year"]),
            total_copies=int(data.get("total_copies", 1)),
            available_copies=int(data.get("available_copies", data.get("total_copies", 1))),
            borrow_count=int(data.get("borrow_count", 0)),
            volumes=child_volumes,
        )
