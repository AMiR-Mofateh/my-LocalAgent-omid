"""SQLite persistence: conversations, messages, memories, tasks and flashcards."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .config import DATA_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT 'New chat',
    mode TEXT NOT NULL DEFAULT 'assistant',
    model TEXT,
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    thinking TEXT,
    tool_calls TEXT,
    tool_name TEXT,
    images TEXT,
    meta TEXT,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, id);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    due TEXT,
    done INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL,
    done_at REAL
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    deck TEXT NOT NULL,
    front TEXT NOT NULL,
    back TEXT NOT NULL,
    example TEXT NOT NULL DEFAULT '',
    ease REAL NOT NULL DEFAULT 2.5,
    interval REAL NOT NULL DEFAULT 0,
    reps INTEGER NOT NULL DEFAULT 0,
    lapses INTEGER NOT NULL DEFAULT 0,
    due REAL NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cards_due ON cards(deck, due);
"""

DAY = 86400.0


class Storage:
    def __init__(self, path: Path = DATA_DIR / "agent.db"):
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.executescript(SCHEMA)
        self._db.commit()

    # ---------------------------------------------------------------- helpers
    def _exec(self, sql: str, params: tuple | list = ()) -> sqlite3.Cursor:
        with self._lock:
            cursor = self._db.execute(sql, params)
            self._db.commit()
            return cursor

    def _rows(self, sql: str, params: tuple | list = ()) -> list[dict]:
        with self._lock:
            return [dict(row) for row in self._db.execute(sql, params).fetchall()]

    # ---------------------------------------------------------- conversations
    def create_conversation(self, mode: str = "assistant", model: str | None = None, title: str = "New chat") -> dict:
        now = time.time()
        conversation_id = uuid.uuid4().hex[:12]
        self._exec(
            "INSERT INTO conversations (id, title, mode, model, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (conversation_id, title, mode, model, now, now),
        )
        return self.get_conversation(conversation_id)

    def get_conversation(self, conversation_id: str) -> dict | None:
        rows = self._rows("SELECT * FROM conversations WHERE id = ?", (conversation_id,))
        return rows[0] if rows else None

    def list_conversations(self, query: str = "") -> list[dict]:
        if query:
            like = f"%{query}%"
            return self._rows(
                """SELECT DISTINCT c.* FROM conversations c LEFT JOIN messages m ON m.conversation_id = c.id
                   WHERE c.title LIKE ? OR (m.role IN ('user', 'assistant') AND m.content LIKE ?)
                   ORDER BY c.pinned DESC, c.updated_at DESC LIMIT 200""",
                (like, like),
            )
        return self._rows("SELECT * FROM conversations ORDER BY pinned DESC, updated_at DESC LIMIT 200")

    def update_conversation(self, conversation_id: str, **changes: Any) -> None:
        allowed = {k: v for k, v in changes.items() if k in {"title", "mode", "model", "pinned"}}
        if not allowed:
            return
        assignments = ", ".join(f"{key} = ?" for key in allowed)
        self._exec(
            f"UPDATE conversations SET {assignments}, updated_at = ? WHERE id = ?",
            (*allowed.values(), time.time(), conversation_id),
        )

    def delete_conversation(self, conversation_id: str) -> None:
        self._exec("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        self._exec("DELETE FROM conversations WHERE id = ?", (conversation_id,))

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str = "",
        thinking: str | None = None,
        tool_calls: list | None = None,
        tool_name: str | None = None,
        images: list | None = None,
        meta: dict | None = None,
    ) -> int:
        now = time.time()
        cursor = self._exec(
            """INSERT INTO messages (conversation_id, role, content, thinking, tool_calls, tool_name, images, meta, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                conversation_id,
                role,
                content or "",
                thinking or None,
                json.dumps(tool_calls, ensure_ascii=False) if tool_calls else None,
                tool_name,
                json.dumps(images) if images else None,
                json.dumps(meta, ensure_ascii=False) if meta else None,
                now,
            ),
        )
        self._exec("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
        return cursor.lastrowid

    def messages(self, conversation_id: str) -> list[dict]:
        rows = self._rows("SELECT * FROM messages WHERE conversation_id = ? ORDER BY id", (conversation_id,))
        for row in rows:
            for key in ("tool_calls", "images", "meta"):
                row[key] = json.loads(row[key]) if row[key] else None
        return rows

    def delete_messages_from(self, conversation_id: str, message_id: int) -> None:
        self._exec("DELETE FROM messages WHERE conversation_id = ? AND id >= ?", (conversation_id, message_id))

    def update_message_meta(self, message_id: int, meta: dict) -> None:
        self._exec("UPDATE messages SET meta = ? WHERE id = ?", (json.dumps(meta, ensure_ascii=False), message_id))

    # --------------------------------------------------------------- memories
    def add_memory(self, content: str, category: str = "general") -> dict:
        existing = self._rows("SELECT * FROM memories WHERE lower(content) = lower(?)", (content.strip(),))
        if existing:
            return existing[0]
        cursor = self._exec(
            "INSERT INTO memories (content, category, created_at) VALUES (?, ?, ?)",
            (content.strip(), category or "general", time.time()),
        )
        return {"id": cursor.lastrowid, "content": content.strip(), "category": category}

    def list_memories(self) -> list[dict]:
        return self._rows("SELECT * FROM memories ORDER BY id DESC")

    def delete_memory(self, memory_id: int) -> bool:
        return self._exec("DELETE FROM memories WHERE id = ?", (memory_id,)).rowcount > 0

    # ------------------------------------------------------------------ tasks
    def add_task(self, title: str, due: str | None = None, notes: str = "") -> dict:
        cursor = self._exec(
            "INSERT INTO tasks (title, notes, due, created_at) VALUES (?, ?, ?, ?)",
            (title.strip(), notes or "", due or None, time.time()),
        )
        return self._rows("SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,))[0]

    def list_tasks(self, include_done: bool = False) -> list[dict]:
        where = "" if include_done else "WHERE done = 0"
        return self._rows(
            f"SELECT * FROM tasks {where} ORDER BY done, CASE WHEN due IS NULL THEN 1 ELSE 0 END, due, id"
        )

    def update_task(self, task_id: int, **changes: Any) -> dict | None:
        allowed = {k: v for k, v in changes.items() if k in {"title", "notes", "due", "done"}}
        if "done" in allowed:
            allowed["done"] = 1 if allowed["done"] else 0
            allowed["done_at"] = time.time() if allowed["done"] else None
        if allowed:
            assignments = ", ".join(f"{key} = ?" for key in allowed)
            self._exec(f"UPDATE tasks SET {assignments} WHERE id = ?", (*allowed.values(), task_id))
        rows = self._rows("SELECT * FROM tasks WHERE id = ?", (task_id,))
        return rows[0] if rows else None

    def delete_task(self, task_id: int) -> bool:
        return self._exec("DELETE FROM tasks WHERE id = ?", (task_id,)).rowcount > 0

    # ------------------------------------------------------------- flashcards
    def add_card(self, deck: str, front: str, back: str, example: str = "") -> dict | None:
        deck = deck.strip() or "General"
        duplicate = self._rows(
            "SELECT id FROM cards WHERE deck = ? AND lower(front) = lower(?)", (deck, front.strip())
        )
        if duplicate:
            return None
        now = time.time()
        cursor = self._exec(
            "INSERT INTO cards (deck, front, back, example, due, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (deck, front.strip(), back.strip(), (example or "").strip(), now, now),
        )
        return {"id": cursor.lastrowid, "deck": deck, "front": front, "back": back}

    def decks(self) -> list[dict]:
        now = time.time()
        return self._rows(
            """SELECT deck, COUNT(*) AS total, SUM(CASE WHEN due <= ? THEN 1 ELSE 0 END) AS due,
                      SUM(CASE WHEN reps = 0 THEN 1 ELSE 0 END) AS new
               FROM cards GROUP BY deck ORDER BY deck""",
            (now,),
        )

    def due_cards(self, deck: str | None = None, limit: int = 50) -> list[dict]:
        now = time.time()
        if deck:
            return self._rows(
                "SELECT * FROM cards WHERE deck = ? AND due <= ? ORDER BY due LIMIT ?", (deck, now, limit)
            )
        return self._rows("SELECT * FROM cards WHERE due <= ? ORDER BY due LIMIT ?", (now, limit))

    def cards(self, deck: str) -> list[dict]:
        return self._rows("SELECT * FROM cards WHERE deck = ? ORDER BY id", (deck,))

    def review_card(self, card_id: int, grade: int) -> dict | None:
        """SM-2 style scheduling. grade: 0=again, 1=hard, 2=good, 3=easy."""
        rows = self._rows("SELECT * FROM cards WHERE id = ?", (card_id,))
        if not rows:
            return None
        card = rows[0]
        ease, interval, reps, lapses = card["ease"], card["interval"], card["reps"], card["lapses"]
        if grade <= 0:
            lapses += 1
            reps = 0
            interval = 10 / 1440  # ten minutes
            ease = max(1.3, ease - 0.2)
        else:
            if reps == 0:
                interval = {1: 0.5, 2: 1, 3: 3}[grade]
            elif reps == 1:
                interval = {1: 2, 2: 3, 3: 6}[grade]
            else:
                factor = {1: 1.2, 2: ease, 3: ease * 1.3}[grade]
                interval = max(interval + 1, interval * factor)
            ease = max(1.3, ease + {1: -0.15, 2: 0.0, 3: 0.15}[grade])
            reps += 1
        due = time.time() + interval * DAY
        self._exec(
            "UPDATE cards SET ease = ?, interval = ?, reps = ?, lapses = ?, due = ? WHERE id = ?",
            (ease, interval, reps, lapses, due, card_id),
        )
        return {"id": card_id, "interval_days": round(interval, 3), "due": due}

    def delete_card(self, card_id: int) -> bool:
        return self._exec("DELETE FROM cards WHERE id = ?", (card_id,)).rowcount > 0

    def delete_deck(self, deck: str) -> int:
        return self._exec("DELETE FROM cards WHERE deck = ?", (deck,)).rowcount


storage = Storage()
