"""
Realistic seed dataset for LibCore first-run and reset operations.

Provides:
- Diverse ``Book`` entries (including shared title prefixes for Binary Search
  prefix-match demonstrations and one out-of-stock title to showcase FIFO
  waitlists immediately).
- ``Magazine`` periodicals with varied cover prices to show fine capping.
- Multi-level nested ``AnthologySeries`` sets (one completely available, one
  with a nested sub-series containing an unavailable volume) to showcase
  ``inspect_series_availability`` recursion right out of the box.
- ``Member`` profiles including an active patron, a patron near their borrow
  limit, an inactive patron, and nested ``{year: {month: [LoanRecord]}}``
  history with both paid and unpaid overdue fines for ``calculate_nested_fines``.
"""

from __future__ import annotations

from collections import deque
from typing import Any

from models.library_item import AnthologySeries, Book, LibraryItem, Magazine
from models.member import LoanRecord, Member


def create_seed_data() -> dict[str, Any]:
    """Build fresh seed catalog, members, waitlists, and initial activity log."""
    catalog_items: list[LibraryItem] = [
        # Books (including shared prefixes "Clean ..." and "Introduction to ...")
        Book(
            item_id="BK-101",
            title="Clean Code",
            author="Robert C. Martin",
            year=2008,
            total_copies=3,
            available_copies=2,
            borrow_count=42,
            isbn="978-0132350884",
            genre="Software Engineering",
            pages=464,
        ),
        Book(
            item_id="BK-102",
            title="Clean Architecture",
            author="Robert C. Martin",
            year=2017,
            total_copies=2,
            available_copies=0,  # Out of stock: ideal for immediate waitlist demo
            borrow_count=37,
            isbn="978-0134494166",
            genre="Software Engineering",
            pages=432,
        ),
        Book(
            item_id="BK-103",
            title="Clean Agile: Back to Basics",
            author="Robert C. Martin",
            year=2019,
            total_copies=2,
            available_copies=2,
            borrow_count=19,
            isbn="978-0135781869",
            genre="Software Engineering",
            pages=240,
        ),
        Book(
            item_id="BK-104",
            title="Introduction to Algorithms",
            author="Thomas H. Cormen",
            year=2022,
            total_copies=4,
            available_copies=3,
            borrow_count=58,
            isbn="978-0262046305",
            genre="Computer Science",
            pages=1312,
        ),
        Book(
            item_id="BK-105",
            title="Introduction to the Theory of Computation",
            author="Michael Sipser",
            year=2012,
            total_copies=2,
            available_copies=1,
            borrow_count=29,
            isbn="978-1133187790",
            genre="Computer Science",
            pages=504,
        ),
        Book(
            item_id="BK-106",
            title="Designing Data-Intensive Applications",
            author="Martin Kleppmann",
            year=2017,
            total_copies=3,
            available_copies=2,
            borrow_count=51,
            isbn="978-1449373320",
            genre="Distributed Systems",
            pages=616,
        ),
        Book(
            item_id="BK-107",
            title="The Pragmatic Programmer",
            author="David Thomas & Andrew Hunt",
            year=2019,
            total_copies=3,
            available_copies=3,
            borrow_count=46,
            isbn="978-0135957059",
            genre="Software Engineering",
            pages=352,
        ),
        Book(
            item_id="BK-108",
            title="Fluent Python",
            author="Luciano Ramalho",
            year=2022,
            total_copies=2,
            available_copies=1,
            borrow_count=34,
            isbn="978-1492056355",
            genre="Python",
            pages=1012,
        ),
        Book(
            item_id="BK-109",
            title="Structure and Interpretation of Computer Programs",
            author="Harold Abelson & Gerald Jay Sussman",
            year=1996,
            total_copies=2,
            available_copies=2,
            borrow_count=24,
            isbn="978-0262510875",
            genre="Computer Science",
            pages=657,
        ),
        # Magazines (7-day loan, $0.25/day capped at cover_price)
        Magazine(
            item_id="MG-201",
            title="Communications of the ACM",
            author="ACM Editorial Board",
            year=2026,
            total_copies=3,
            available_copies=2,
            borrow_count=16,
            issue_number="Vol. 69, No. 10",
            publisher="ACM",
            cover_price=12.00,
        ),
        Magazine(
            item_id="MG-202",
            title="IEEE Spectrum",
            author="IEEE Editorial Team",
            year=2026,
            total_copies=2,
            available_copies=2,
            borrow_count=21,
            issue_number="Vol. 63, Issue 9",
            publisher="IEEE",
            cover_price=9.50,
        ),
        Magazine(
            item_id="MG-203",
            title="MIT Technology Review",
            author="MIT Press Editors",
            year=2025,
            total_copies=1,
            available_copies=0,  # Out of stock for waitlist demo
            borrow_count=27,
            issue_number="Nov/Dec 2025",
            publisher="MIT Technology Review",
            cover_price=10.00,
        ),
        # AnthologySeries #1: Multi-level nested series with one missing leaf volume
        AnthologySeries(
            item_id="AS-301",
            title="The Art of Computer Programming (Complete Boxed Set)",
            author="Donald E. Knuth",
            year=2011,
            total_copies=2,
            available_copies=1,
            borrow_count=18,
            volumes=[
                Book(
                    item_id="AS-301-V1",
                    title="Vol. 1: Fundamental Algorithms",
                    author="Donald E. Knuth",
                    year=1997,
                    total_copies=2,
                    available_copies=2,
                    borrow_count=14,
                    isbn="978-0201896831",
                    genre="Algorithms",
                    pages=672,
                ),
                Book(
                    item_id="AS-301-V2",
                    title="Vol. 2: Seminumerical Algorithms",
                    author="Donald E. Knuth",
                    year=1997,
                    total_copies=2,
                    available_copies=1,
                    borrow_count=11,
                    isbn="978-0201896848",
                    genre="Algorithms",
                    pages=784,
                ),
                AnthologySeries(
                    item_id="AS-301-SUB",
                    title="Sorting & Combinatorial Sub-Collection",
                    author="Donald E. Knuth",
                    year=2011,
                    total_copies=1,
                    available_copies=1,
                    borrow_count=9,
                    volumes=[
                        Book(
                            item_id="AS-301-V3",
                            title="Vol. 3: Sorting and Searching",
                            author="Donald E. Knuth",
                            year=1998,
                            total_copies=1,
                            available_copies=0,  # Unavailable leaf inside nested sub-series!
                            borrow_count=22,
                            isbn="978-0201896855",
                            genre="Algorithms",
                            pages=800,
                        ),
                        Book(
                            item_id="AS-301-V4A",
                            title="Vol. 4A: Combinatorial Algorithms, Part 1",
                            author="Donald E. Knuth",
                            year=2011,
                            total_copies=2,
                            available_copies=2,
                            borrow_count=8,
                            isbn="978-0201038040",
                            genre="Algorithms",
                            pages=912,
                        ),
                    ],
                ),
            ],
        ),
        # AnthologySeries #2: Complete multi-level anthology (100% available)
        AnthologySeries(
            item_id="AS-302",
            title="Foundations of Modern Software Systems Anthology",
            author="UCSI CS Curated Collection",
            year=2024,
            total_copies=2,
            available_copies=2,
            borrow_count=13,
            volumes=[
                Book(
                    item_id="AS-302-V1",
                    title="Operating Systems: Three Easy Pieces",
                    author="Remzi Arpaci-Dusseau",
                    year=2018,
                    total_copies=2,
                    available_copies=2,
                    borrow_count=15,
                    isbn="978-1985086593",
                    genre="Systems",
                    pages=712,
                ),
                AnthologySeries(
                    item_id="AS-302-SUB",
                    title="Compilers & Networks Companion Set",
                    author="UCSI CS Curated Collection",
                    year=2023,
                    total_copies=2,
                    available_copies=2,
                    borrow_count=7,
                    volumes=[
                        Book(
                            item_id="AS-302-V2",
                            title="Crafting Interpreters",
                            author="Robert Nystrom",
                            year=2021,
                            total_copies=2,
                            available_copies=2,
                            borrow_count=12,
                            isbn="978-0990582939",
                            genre="Compilers",
                            pages=639,
                        ),
                        Book(
                            item_id="AS-302-V3",
                            title="Computer Networking: A Top-Down Approach",
                            author="James Kurose & Keith Ross",
                            year=2021,
                            total_copies=2,
                            available_copies=2,
                            borrow_count=19,
                            isbn="978-0136681557",
                            genre="Networks",
                            pages=800,
                        ),
                    ],
                ),
            ],
        ),
    ]

    catalog: dict[str, LibraryItem] = {item.item_id: item for item in catalog_items}

    # Members with nested {year: {month: [LoanRecord]}} history
    members_list: list[Member] = [
        Member(
            member_id="MEM-001",
            name="Arafat Rahman",
            email_or_phone="arafat.rahman@ucsi.edu.bd",
            max_loans=3,
            is_active=True,
            active_loan_ids=["BK-101", "BK-102"],  # Near borrow limit (2/3)
            grouped_history={
                "2025": {
                    "11": [
                        LoanRecord(
                            item_id="BK-107",
                            item_title="The Pragmatic Programmer",
                            item_type="Book",
                            days_held=19,  # 5 overdue days * $0.50 = $2.50
                            fine_amount=2.50,
                            fine_paid=False,
                            returned_at="2025-11-18 14:20",
                        ),
                        LoanRecord(
                            item_id="MG-201",
                            item_title="Communications of the ACM",
                            item_type="Magazine",
                            days_held=10,  # 3 overdue days * $0.25 = $0.75
                            fine_amount=0.75,
                            fine_paid=True,
                            returned_at="2025-11-26 11:05",
                        ),
                    ],
                    "12": [
                        LoanRecord(
                            item_id="AS-301",
                            item_title="The Art of Computer Programming (Complete Boxed Set)",
                            item_type="AnthologySeries",
                            days_held=25,  # 4 overdue days * $1.00 = $4.00
                            fine_amount=4.00,
                            fine_paid=False,
                            returned_at="2025-12-19 16:40",
                        ),
                    ],
                },
                "2026": {
                    "09": [
                        LoanRecord(
                            item_id="BK-104",
                            item_title="Introduction to Algorithms",
                            item_type="Book",
                            days_held=17,  # 3 overdue days * $0.50 = $1.50
                            fine_amount=1.50,
                            fine_paid=False,
                            returned_at="2026-09-22 10:15",
                        ),
                    ],
                },
            },
        ),
        Member(
            member_id="MEM-002",
            name="Nusrat Jahan",
            email_or_phone="nusrat.jahan@ucsi.edu.bd",
            max_loans=3,
            is_active=True,
            active_loan_ids=["BK-102", "BK-105", "MG-203"],  # At borrow limit (3/3)
            grouped_history={
                "2026": {
                    "08": [
                        LoanRecord(
                            item_id="MG-202",
                            item_title="IEEE Spectrum",
                            item_type="Magazine",
                            days_held=13,  # 6 overdue days * $0.25 = $1.50
                            fine_amount=1.50,
                            fine_paid=False,
                            returned_at="2026-08-29 15:10",
                        ),
                    ],
                    "10": [
                        LoanRecord(
                            item_id="BK-109",
                            item_title="Structure and Interpretation of Computer Programs",
                            item_type="Book",
                            days_held=12,  # On time
                            fine_amount=0.00,
                            fine_paid=True,
                            returned_at="2026-10-14 09:30",
                        ),
                    ],
                },
            },
        ),
        Member(
            member_id="MEM-003",
            name="Tanvir Ahmed",
            email_or_phone="+880-1711-552019",
            max_loans=4,
            is_active=True,
            active_loan_ids=["BK-104", "BK-106"],
            grouped_history={
                "2026": {
                    "10": [
                        LoanRecord(
                            item_id="BK-103",
                            item_title="Clean Agile: Back to Basics",
                            item_type="Book",
                            days_held=20,  # 6 overdue days * $0.50 = $3.00
                            fine_amount=3.00,
                            fine_paid=False,
                            returned_at="2026-10-28 17:05",
                        ),
                    ],
                },
            },
        ),
        Member(
            member_id="MEM-004",
            name="Farhana Karim",
            email_or_phone="farhana.karim@ucsi.edu.bd",
            max_loans=3,
            is_active=True,
            active_loan_ids=["BK-108", "MG-201", "AS-301"],
            grouped_history={
                "2025": {
                    "10": [
                        LoanRecord(
                            item_id="BK-101",
                            item_title="Clean Code",
                            item_type="Book",
                            days_held=14,
                            fine_amount=0.00,
                            fine_paid=True,
                            returned_at="2025-10-10 13:00",
                        ),
                    ],
                },
            },
        ),
        Member(
            member_id="MEM-005",
            name="Mahmudul Hasan",
            email_or_phone="mahmudul.hasan@ucsi.edu.bd",
            max_loans=2,
            is_active=False,  # Inactive member to demonstrate guard enforcement
            active_loan_ids=[],
            grouped_history={
                "2025": {
                    "09": [
                        LoanRecord(
                            item_id="MG-203",
                            item_title="MIT Technology Review",
                            item_type="Magazine",
                            days_held=55,  # Capped at $10.00 cover price
                            fine_amount=10.00,
                            fine_paid=False,
                            returned_at="2025-09-30 12:00",
                        ),
                    ],
                },
            },
        ),
    ]

    members: dict[str, Member] = {m.member_id: m for m in members_list}

    # Pre-populated FIFO waitlists for out-of-stock items (BK-102 and MG-203)
    waitlists: dict[str, deque[str]] = {
        "BK-102": deque(["MEM-003", "MEM-004"]),
        "MG-203": deque(["MEM-001"]),
    }

    activity_log: list[dict[str, Any]] = [
        {
            "timestamp": "2026-11-20 09:15",
            "action": "SEED_INIT",
            "member_id": "-",
            "item_id": "-",
            "details": "Initialized library catalog with 14 titles, 5 members, and 2 active waitlists.",
        },
        {
            "timestamp": "2026-11-21 11:40",
            "action": "WAITLIST_ADD",
            "member_id": "MEM-003",
            "item_id": "BK-102",
            "details": "Tanvir Ahmed joined waitlist (#1) for Clean Architecture (0/2 available).",
        },
        {
            "timestamp": "2026-11-22 14:05",
            "action": "WAITLIST_ADD",
            "member_id": "MEM-004",
            "item_id": "BK-102",
            "details": "Farhana Karim joined waitlist (#2) for Clean Architecture (0/2 available).",
        },
    ]

    return {
        "catalog": catalog,
        "members": members,
        "waitlists": waitlists,
        "activity_log": activity_log,
    }
