"""
Custom sorting, searching, and domain recursion algorithms for LibCore.

All core algorithms are implemented from scratch without calling Python's
built-in ``.sort()``, ``sorted()``, ``bisect``, or ``.index()`` on catalog
collections. Every algorithm tracks operation metrics where applicable so
time complexity (O(n log n), O(log n), O(V)) can be demonstrated live.
"""

from __future__ import annotations

from typing import Any

from models.library_item import AnthologySeries, Book, LibraryItem
from models.member import LoanRecord, Member


VALID_SORT_KEYS = {"title", "year", "popularity"}


def _extract_sort_key(item: LibraryItem, sort_by: str) -> tuple[Any, ...]:
    """
    Build a deterministic comparison key tuple for a LibraryItem.

    Secondary tie-breaking by lowercase title and item_id guarantees
    consistent ordering across repeated runs.
    """
    title_key = item.title.lower()
    if sort_by == "title":
        return (title_key, item.item_id.lower())
    if sort_by == "year":
        return (item.year, title_key, item.item_id.lower())
    if sort_by == "popularity":
        return (item.borrow_count, title_key, item.item_id.lower())
    raise ValueError(
        f"Invalid sort_by key {sort_by!r}. Expected one of {VALID_SORT_KEYS}."
    )


def merge_sort_items(
    items: list[LibraryItem],
    sort_by: str = "title",
    descending: bool = False,
) -> tuple[list[LibraryItem], int]:
    """
    Recursive divide-and-conquer Merge Sort implemented from scratch.

    Time Complexity: O(n log n) in best, average, and worst cases.
    Space Complexity: O(n) for auxiliary merge buffers.

    Returns:
        (sorted_items, comparison_count)
    """
    if sort_by not in VALID_SORT_KEYS:
        raise ValueError(
            f"Unsupported sort_by={sort_by!r}. Must be one of {VALID_SORT_KEYS}."
        )

    comparisons = 0

    def _merge(left: list[LibraryItem], right: list[LibraryItem]) -> list[LibraryItem]:
        nonlocal comparisons
        merged: list[LibraryItem] = []
        i = 0
        j = 0
        len_left = len(left)
        len_right = len(right)

        while i < len_left and j < len_right:
            comparisons += 1
            left_key = _extract_sort_key(left[i], sort_by)
            right_key = _extract_sort_key(right[j], sort_by)

            if descending:
                take_left = left_key >= right_key
            else:
                take_left = left_key <= right_key

            if take_left:
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                j += 1

        while i < len_left:
            merged.append(left[i])
            i += 1
        while j < len_right:
            merged.append(right[j])
            j += 1

        return merged

    def _divide_and_sort(segment: list[LibraryItem]) -> list[LibraryItem]:
        n = len(segment)
        if n <= 1:
            return list(segment)
        mid = n // 2
        left_sorted = _divide_and_sort(segment[:mid])
        right_sorted = _divide_and_sort(segment[mid:])
        return _merge(left_sorted, right_sorted)

    result = _divide_and_sort(list(items))
    return result, comparisons


def binary_search_by_title(
    items: list[LibraryItem],
    query: str,
) -> tuple[list[LibraryItem], int]:
    """
    Custom Binary Search over title-sorted LibraryItems.

    First ensures items are sorted by title using our custom ``merge_sort_items``
    (never Python's built-in sort), then performs O(log n) binary search for
    case-insensitive exact or prefix matches. When a match is located at ``mid``,
    the algorithm expands left and right across adjacent indices to return every
    matching item in lexicographical order.

    Returns:
        (matched_items, binary_search_comparison_count)
    """
    normalized_query = str(query).strip().lower()
    if not normalized_query or not items:
        return [], 0

    sorted_items, _ = merge_sort_items(items, sort_by="title", descending=False)

    low = 0
    high = len(sorted_items) - 1
    comparisons = 0
    hit_index = -1

    while low <= high:
        mid = (low + high) // 2
        mid_title = sorted_items[mid].title.lower()
        comparisons += 1

        if mid_title == normalized_query or mid_title.startswith(normalized_query):
            hit_index = mid
            break

        if mid_title < normalized_query:
            low = mid + 1
        else:
            high = mid - 1

    if hit_index == -1:
        return [], comparisons

    # Expand left to find the first matching item in the contiguous prefix range.
    left_bound = hit_index
    while left_bound > 0:
        comparisons += 1
        if sorted_items[left_bound - 1].title.lower().startswith(normalized_query):
            left_bound -= 1
        else:
            break

    # Expand right to find the last matching item in the contiguous prefix range.
    right_bound = hit_index
    last_idx = len(sorted_items) - 1
    while right_bound < last_idx:
        comparisons += 1
        if sorted_items[right_bound + 1].title.lower().startswith(normalized_query):
            right_bound += 1
        else:
            break

    return sorted_items[left_bound : right_bound + 1], comparisons


def inspect_series_availability(node: LibraryItem, depth: int = 0) -> dict[str, Any]:
    """
    Recursively traverse an ``AnthologySeries`` tree (which may contain ``Book``
    items, ``Magazine`` items, or nested sub-``AnthologySeries`` nodes).

    Computes:
    - ``all_available`` (bool): True iff the node and every nested volume have
      at least one available copy.
    - ``total_volumes`` (int): Total leaf volumes contained in the subtree.
    - ``available_volumes`` (int): Leaf volumes with ``available_copies > 0``.
    - ``total_pages`` (int): Cumulative page count across all ``Book`` leaves.
    - ``missing_items`` (list[str]): Human-readable list of unavailable titles.
    - ``tree_lines`` (list[str]): Depth-indented outline for clean UI display.
    """
    indent = "    " * depth
    branch = "+-- " if depth > 0 else ""

    # Base case: leaf LibraryItem (Book or Magazine)
    if not isinstance(node, AnthologySeries):
        is_avail = node.available_copies > 0
        pages = node.pages if isinstance(node, Book) else 0
        status_tag = "AVAILABLE" if is_avail else "CHECKED OUT"
        pages_label = f", {pages} pages" if pages > 0 else ""
        line = (
            f"{indent}{branch}[{status_tag}] {node.title} ({node.item_id}) "
            f"({node.available_copies}/{node.total_copies} available{pages_label})"
        )
        return {
            "all_available": is_avail,
            "total_volumes": 1,
            "available_volumes": 1 if is_avail else 0,
            "total_pages": pages,
            "missing_items": [] if is_avail else [f"{node.title} ({node.item_id})"],
            "tree_lines": [line],
        }

    # Recursive case: AnthologySeries containing child volumes / sub-series
    children = node.volumes
    node_in_stock = node.available_copies > 0
    all_available = node_in_stock
    total_volumes = 0
    available_volumes = 0
    total_pages = 0
    missing_items: list[str] = []
    child_lines: list[str] = []

    if not node_in_stock:
        missing_items.append(f"{node.title} ({node.item_id}) [Complete Set]")

    for child in children:
        sub_result = inspect_series_availability(child, depth=depth + 1)
        all_available = all_available and sub_result["all_available"]
        total_volumes += sub_result["total_volumes"]
        available_volumes += sub_result["available_volumes"]
        total_pages += sub_result["total_pages"]
        missing_items.extend(sub_result["missing_items"])
        child_lines.extend(sub_result["tree_lines"])

    series_status = "COMPLETE" if all_available else "PARTIAL"
    header_line = (
        f"{indent}{branch}[SET: {series_status}] {node.title} ({node.item_id}) "
        f"({node.available_copies}/{node.total_copies} sets, "
        f"{available_volumes}/{total_volumes} volumes available, {total_pages:,} pages)"
    )

    return {
        "all_available": all_available,
        "total_volumes": total_volumes,
        "available_volumes": available_volumes,
        "total_pages": total_pages,
        "missing_items": missing_items,
        "tree_lines": [header_line] + child_lines,
    }


# Convenience alias for recursive series availability inspection.
inspect_series_tree = inspect_series_availability


def calculate_nested_fines(node: Any) -> float:
    """
    Recursively traverse a nested loan-history structure to compute total
    unpaid overdue fines.

    Supported recursive node types:
    - ``Member``: descends into ``node.grouped_history``
    - ``dict``: descends into each value (e.g., ``{year: {month: [LoanRecord]}}``)
      or evaluates a serialized LoanRecord dict directly
    - ``list`` / ``tuple``: descends into each element
    - ``LoanRecord``: base case returning ``fine_amount`` if unpaid else ``0.0``
    """
    if node is None:
        return 0.0

    if isinstance(node, Member):
        return calculate_nested_fines(node.grouped_history)

    if isinstance(node, LoanRecord):
        return 0.0 if node.fine_paid else round(float(node.fine_amount), 2)

    if isinstance(node, dict):
        # Base case for serialized LoanRecord dict representation
        if "fine_amount" in node and "fine_paid" in node:
            return 0.0 if bool(node["fine_paid"]) else round(float(node["fine_amount"]), 2)
        total = 0.0
        for child in node.values():
            total += calculate_nested_fines(child)
        return round(total, 2)

    if isinstance(node, (list, tuple)):
        total = 0.0
        for child in node:
            total += calculate_nested_fines(child)
        return round(total, 2)

    return 0.0
