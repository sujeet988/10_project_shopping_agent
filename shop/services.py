"""Interfaces the agent depends on. Adapters implement them (SQLite now, Azure SQL later)."""

from typing import Optional, Protocol


class Catalog(Protocol):
    def search_products(
        self, query: str, max_price: Optional[float], is_organic: Optional[bool]
    ) -> list[dict]: ...

    def get_ratings(self, product_ids: list[int]) -> list[dict]: ...

    def place_order(self, product_id: int) -> Optional[dict]:
        """Return the new order, or None if the product does not exist."""
        ...


class UsageStore(Protocol):
    def save(self, request_id: str, records: list[dict]) -> None: ...

    def summary(self) -> list[dict]: ...
