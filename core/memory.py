
import sqlite3
import json
from pathlib import Path
from datetime import datetime


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "neuron.db"


class MemoryEngine:

    def __init__(self):
        self.initialize()

    def connect(self):
        connection = sqlite3.connect(
            DB_PATH,
            timeout=10
        )

        connection.row_factory = sqlite3.Row

        return connection

    def initialize(self):

        with self.connect() as db:

            db.execute("PRAGMA journal_mode=WAL")

            db.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata TEXT DEFAULT '{}',
                    importance REAL DEFAULT 0.5
                )
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_memory_category
                ON memories(category)
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_memory_timestamp
                ON memories(timestamp)
            """)

    def remember(
        self,
        category,
        content,
        metadata=None,
        importance=0.5
    ):

        with self.connect() as db:

            cursor = db.execute("""
                INSERT INTO memories
                (
                    timestamp,
                    category,
                    content,
                    metadata,
                    importance
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                datetime.now().astimezone().isoformat(),
                category,
                content,
                json.dumps(metadata or {}),
                max(0.0, min(1.0, importance))
            ))

            return cursor.lastrowid

    def recall(self, category=None, limit=10):

        limit = max(1, min(int(limit), 100))

        with self.connect() as db:

            if category:

                rows = db.execute("""
                    SELECT * FROM memories
                    WHERE category = ?
                    ORDER BY id DESC
                    LIMIT ?
                """, (category, limit)).fetchall()

            else:

                rows = db.execute("""
                    SELECT * FROM memories
                    ORDER BY id DESC
                    LIMIT ?
                """, (limit,)).fetchall()

            return [dict(row) for row in rows]

    def search(self, query, limit=10):

        with self.connect() as db:

            rows = db.execute("""
                SELECT * FROM memories
                WHERE content LIKE ?
                ORDER BY importance DESC, id DESC
                LIMIT ?
            """, (
                f"%{query}%",
                max(1, min(int(limit), 100))
            )).fetchall()

            return [dict(row) for row in rows]

    def statistics(self):

        with self.connect() as db:

            rows = db.execute("""
                SELECT category, COUNT(*) AS total
                FROM memories
                GROUP BY category
            """).fetchall()

            categories = {
                row["category"]: row["total"]
                for row in rows
            }

            return {
                "total_memories": sum(categories.values()),
                "categories": categories
            }


memory = MemoryEngine()


if __name__ == "__main__":

    print("MEMORY ENGINE ONLINE")
    print("Database:", DB_PATH)

    print(
        json.dumps(
            memory.statistics(),
            indent=2
        )
    )
