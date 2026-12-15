import sqlite3
import json

from pathlib import Path
from time import time
from threading import RLock


class MemoryStore:

    def __init__(self, path=None):
        if path is None:
            path = (
                Path.home()
                / ".local/share/noodle/unified-core/memory.db"
            )

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        self.lock = RLock()
        self.db = sqlite3.connect(
            path, check_same_thread=False
        )

        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA secure_delete = ON")

        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                category TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS message_scope
                ON messages(conversation_id, id);

            CREATE INDEX IF NOT EXISTS memory_scope
                ON memories(conversation_id, id);
        """)

        columns = {
            row[1]
            for row in self.db.execute(
                "PRAGMA table_info(conversations)"
            )
        }

        if "title" not in columns:
            self.db.execute(
                "ALTER TABLE conversations ADD COLUMN title TEXT"
            )

        self.db.commit()

    def create_conversation(self, conversation_id):
        with self.lock, self.db:
            self.db.execute(
                """INSERT OR IGNORE INTO conversations (id, created_at)
                   VALUES (?, ?)""",
                (conversation_id, time())
            )

    def rename_conversation(self, conversation_id, title):
        if not isinstance(title, str):
            raise TypeError("Title must be a string")

        title = " ".join(title.split())

        if not title or len(title) > 80:
            raise ValueError("Title must contain 1-80 characters")

        with self.lock, self.db:
            result = self.db.execute(
                "UPDATE conversations SET title = ? WHERE id = ?",
                (title, conversation_id)
            )

            if result.rowcount != 1:
                raise KeyError("Unknown conversation")

    def conversation_exists(self, conversation_id):
        with self.lock:
            row = self.db.execute(
                "SELECT 1 FROM conversations WHERE id = ?",
                (conversation_id,)
            ).fetchone()

        return row is not None

    def list_conversations(self):
        with self.lock:
            rows = self.db.execute("""
                SELECT
                    c.id,
                    c.created_at,
                    COALESCE(
                        c.title,
                        (
                            SELECT m.content
                            FROM messages m
                            WHERE m.conversation_id = c.id
                            AND m.role = 'user'
                            ORDER BY m.id
                            LIMIT 1
                        ),
                        'New chat'
                    ),
                    COALESCE(
                        (
                            SELECT MAX(m.created_at)
                            FROM messages m
                            WHERE m.conversation_id = c.id
                        ),
                        c.created_at
                    ),
                    (
                        SELECT COUNT(*)
                        FROM messages m
                        WHERE m.conversation_id = c.id
                    )
                FROM conversations c
                ORDER BY 4 DESC, c.id
            """).fetchall()

        return [
            {
                "id": sid,
                "created_at": created,
                "title": " ".join(title.split())[:80] or "New chat",
                "updated_at": updated,
                "message_count": count
            }
            for sid, created, title, updated, count in rows
        ]

    def add_message(self, conversation_id, role, content):
        if role not in ("user", "assistant"):
            raise ValueError("Unsupported message role")

        with self.lock, self.db:
            self.db.execute(
                """INSERT INTO messages
                   (conversation_id, role, content, created_at)
                   VALUES (?, ?, ?, ?)""",
                (conversation_id, role, content, time())
            )

    def add_turn(self, conversation_id, prompt, answer):
        if not isinstance(prompt, str) or not isinstance(answer, str):
            raise TypeError("Turn messages must be strings")

        with self.lock, self.db:
            self.db.executemany(
                """INSERT INTO messages
                   (conversation_id, role, content, created_at)
                   VALUES (?, ?, ?, ?)""",
                [
                    (conversation_id, "user", prompt, time()),
                    (conversation_id, "assistant", answer, time())
                ]
            )

    def history(self, conversation_id, limit=20):
        if limit <= 0:
            return []

        with self.lock:
            rows = self.db.execute(
                """SELECT role, content FROM messages
                   WHERE conversation_id = ?
                   ORDER BY id DESC LIMIT ?""",
                (conversation_id, limit)
            ).fetchall()

        return [
            {"role": role, "content": content}
            for role, content in reversed(rows)
        ]

    def remember(self, conversation_id, category, content):
        with self.lock, self.db:
            self.db.execute(
                """INSERT INTO memories
                   (conversation_id, category, content, created_at)
                   VALUES (?, ?, ?, ?)""",
                (
                    conversation_id,
                    category,
                    json.dumps(content),
                    time()
                )
            )

    def recall(self, conversation_id, category=None):
        query = """
            SELECT category, content FROM memories
            WHERE conversation_id = ?
        """
        arguments = [conversation_id]

        if category is not None:
            query += " AND category = ?"
            arguments.append(category)

        query += " ORDER BY id"

        with self.lock:
            rows = self.db.execute(
                query, arguments
            ).fetchall()

        return [
            {
                "category": kind,
                "content": json.loads(content)
            }
            for kind, content in rows
        ]

    def delete_conversation(self, conversation_id):
        with self.lock, self.db:
            self.db.execute(
                "DELETE FROM conversations WHERE id = ?",
                (conversation_id,)
            )

    def close(self):
        with self.lock:
            self.db.close()
