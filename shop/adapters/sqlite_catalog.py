"""SQLite implementation of the Catalog interface."""

import sqlite3
from contextlib import closing
from typing import Optional


class SqliteCatalog:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _connect(self):
        return closing(sqlite3.connect(self.db_path))

    def search_products(
        self, query: str, max_price: Optional[float], is_organic: Optional[bool]
    ) -> list[dict]:
        sql = "SELECT id, name, category, price, description, is_organic FROM products WHERE 1=1"
        params: list = []

        if query:
            sql += " AND (name LIKE ? OR description LIKE ? OR category LIKE ?)"
            params.extend([f"%{query}%"] * 3)
        if max_price is not None:
            sql += " AND price <= ?"
            params.append(max_price)
        if is_organic is not None:
            sql += " AND is_organic = ?"
            params.append(1 if is_organic else 0)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [
            {
                "id": row[0],
                "name": row[1],
                "category": row[2],
                "price": row[3],
                "description": row[4],
                "is_organic": bool(row[5]),
            }
            for row in rows
        ]

    def get_ratings(self, product_ids: list[int]) -> list[dict]:
        if not product_ids:
            return []
        placeholders = ",".join("?" * len(product_ids))
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT product_id, AVG(rating), COUNT(*) FROM reviews "
                f"WHERE product_id IN ({placeholders}) GROUP BY product_id",
                product_ids,
            ).fetchall()
        found = {pid: (round(avg, 2), count) for pid, avg, count in rows}
        return [
            {
                "product_id": pid,
                "average_rating": found.get(pid, (0.0, 0))[0],
                "review_count": found.get(pid, (0.0, 0))[1],
            }
            for pid in product_ids
        ]

    def place_order(self, product_id: int) -> Optional[dict]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT name, price FROM products WHERE id = ?", (product_id,)
            ).fetchone()
            if row is None:
                return None
            name, price = row
            cursor = conn.execute(
                "INSERT INTO orders (product_id, product_name, price) VALUES (?, ?, ?)",
                (product_id, name, price),
            )
            conn.commit()
        return {"order_id": cursor.lastrowid, "name": name, "price": price}
