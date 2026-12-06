import sqlite3
import json
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta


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

            db.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    importance REAL DEFAULT 0.5,
                    embedding BLOB
                )
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_conv_session
                ON conversations(session_id)
            """)

            db.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_conv_timestamp
                ON conversations(timestamp)
            """)

    def _get_embedder(self):
        # Reuse the already-loaded MiniLM model from SemanticRouter (0 MB extra RAM)
        from core.router import router
        router.initialize()
        return router.semantic.model

    def _encode(self, text):
        model = self._get_embedder()
        vec = model.encode(
            [text],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )[0].astype(np.float32)
        return vec

    @staticmethod
    def score_importance(text, role="user"):
        q = text.lower().strip()
        score = 0.45

        high_signal_markers = (
            "remember", "my name", "i am ", "i'm ", "i prefer",
            "i like", "i hate", "my project", "neuron", "evolution",
            "goal", "deadline", "important", "always", "never",
            "working on", "favorite", "allergic", "vegetarian"
        )
        if any(m in q for m in high_signal_markers):
            score += 0.35

        if len(q.split()) >= 10:
            score += 0.10

        if role == "assistant" and len(q.split()) >= 12:
            score += 0.05

        return round(max(0.1, min(1.0, score)), 2)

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

    def remember_fact(self, fact, source="conversation", importance=0.85):
        fact = fact.strip()
        if not fact:
            return None

        with self.connect() as db:
            existing = db.execute("""
                SELECT id FROM memories
                WHERE category = 'user_fact' AND LOWER(content) = LOWER(?)
            """, (fact,)).fetchone()

            if existing:
                return existing["id"]

        return self.remember(
            category="user_fact",
            content=fact,
            metadata={"source": source},
            importance=importance
        )

    def recall_facts(self, limit=10):
        return self.recall(category="user_fact", limit=limit)

    def store_turn(
        self,
        session_id,
        role,
        content,
        importance=None,
        embed=True
    ):
        content = (content or "").strip()
        if not content:
            return None

        if importance is None:
            importance = self.score_importance(content, role=role)

        blob = None
        if embed:
            try:
                blob = self._encode(content).tobytes()
            except Exception as e:
                print("MEMORY EMBED WARNING:", repr(e), flush=True)

        with self.connect() as db:
            cursor = db.execute("""
                INSERT INTO conversations
                (session_id, timestamp, role, content, importance, embedding)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                session_id or "default",
                datetime.now().astimezone().isoformat(),
                role,
                content,
                max(0.0, min(1.0, float(importance))),
                blob
            ))
            return cursor.lastrowid

    def recent_turns(self, session_id=None, limit=8):
        limit = max(1, min(int(limit), 50))
        with self.connect() as db:
            if session_id:
                rows = db.execute("""
                    SELECT id, session_id, timestamp, role, content, importance
                    FROM conversations
                    WHERE session_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                """, (session_id, limit)).fetchall()
            else:
                rows = db.execute("""
                    SELECT id, session_id, timestamp, role, content, importance
                    FROM conversations
                    ORDER BY id DESC
                    LIMIT ?
                """, (limit,)).fetchall()

        return [dict(r) for r in reversed(rows)]

    def semantic_search_conversations(
        self,
        query,
        limit=4,
        min_similarity=0.42,
        exclude_session_id=None,
        candidate_pool=250
    ):
        query = (query or "").strip()
        if not query:
            return []

        with self.connect() as db:
            if exclude_session_id:
                rows = db.execute("""
                    SELECT id, session_id, timestamp, role, content, importance, embedding
                    FROM conversations
                    WHERE embedding IS NOT NULL AND session_id != ?
                    ORDER BY id DESC
                    LIMIT ?
                """, (exclude_session_id, candidate_pool)).fetchall()
            else:
                rows = db.execute("""
                    SELECT id, session_id, timestamp, role, content, importance, embedding
                    FROM conversations
                    WHERE embedding IS NOT NULL
                    ORDER BY id DESC
                    LIMIT ?
                """, (candidate_pool,)).fetchall()

        if not rows:
            return []

        query_vec = self._encode(query)
        scored = []

        for row in rows:
            vec = np.frombuffer(row["embedding"], dtype=np.float32)
            if vec.shape != query_vec.shape:
                continue

            sim = float(np.dot(query_vec, vec))
            if sim < min_similarity:
                continue

            # Blend semantic similarity (80%) with importance score (20%)
            combined = 0.80 * sim + 0.20 * float(row["importance"])
            scored.append({
                "id": row["id"],
                "session_id": row["session_id"],
                "timestamp": row["timestamp"],
                "role": row["role"],
                "content": row["content"],
                "importance": row["importance"],
                "similarity": round(sim, 4),
                "score": round(combined, 4)
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:max(1, int(limit))]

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

    def prune_conversations(self, keep_days=30, min_importance_to_keep=0.75):
        cutoff = (
            datetime.now().astimezone() - timedelta(days=int(keep_days))
        ).isoformat()

        with self.connect() as db:
            cursor = db.execute("""
                DELETE FROM conversations
                WHERE timestamp < ? AND importance < ?
            """, (cutoff, float(min_importance_to_keep)))
            return cursor.rowcount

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

            conv_count = db.execute(
                "SELECT COUNT(*) AS total FROM conversations"
            ).fetchone()["total"]

            return {
                "total_memories": sum(categories.values()),
                "categories": categories,
                "total_conversation_turns": conv_count
            }


memory = MemoryEngine()


if __name__ == "__main__":
    print("MEMORY ENGINE ONLINE")
    print("Database:", DB_PATH)
    print(json.dumps(memory.statistics(), indent=2))
