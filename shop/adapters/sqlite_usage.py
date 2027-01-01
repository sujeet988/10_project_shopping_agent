"""SQLite implementation of the UsageStore interface."""

import sqlite3
from contextlib import closing


class SqliteUsageStore:
    def __init__(self, db_path: str):
        self.db_path = db_path
        with closing(sqlite3.connect(db_path)) as conn, conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS token_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL,
                    step TEXT NOT NULL,
                    model TEXT NOT NULL,
                    input_tokens INTEGER NOT NULL,
                    output_tokens INTEGER NOT NULL,
                    latency_ms INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                )
            """)

    def save(self, request_id: str, records: list[dict]) -> None:
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.executemany(
                "INSERT INTO token_usage (request_id, step, model, input_tokens, output_tokens, latency_ms) "
                "VALUES (:request_id, :step, :model, :input_tokens, :output_tokens, :latency_ms)",
                [{**record, "request_id": request_id} for record in records],
            )

    def summary(self) -> list[dict]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT step, model, COUNT(*) AS llm_calls, SUM(input_tokens) AS input_tokens, "
                "SUM(output_tokens) AS output_tokens, ROUND(AVG(latency_ms)) AS avg_latency_ms "
                "FROM token_usage GROUP BY step, model ORDER BY step, model"
            ).fetchall()
        return [dict(row) for row in rows]
