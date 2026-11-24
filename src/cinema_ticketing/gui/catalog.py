from collections.abc import Callable
from itertools import count
from typing import TypeVar

Item = TypeVar("Item")
PAGE_SIZE = 500


def list_catalog(fetch_page: Callable[..., list[Item]]) -> list[Item]:
    """Ambil seluruh opsi melalui API daftar yang berpaginasi."""
    items: list[Item] = []
    for offset in count(0, PAGE_SIZE):
        page = fetch_page(limit=PAGE_SIZE, offset=offset)
        items.extend(page)
        if len(page) < PAGE_SIZE:
            return items
