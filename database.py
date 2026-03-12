"""
SQLite database layer for Vinted Watcher Server.
Thread-safe, lightweight, no ORM overhead.
"""

import sqlite3
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str = "data/vinted_watcher.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_db(self):
        schema_path = Path(__file__).parent / "schema.sql"
        if schema_path.exists():
            with open(schema_path, 'r') as f:
                schema = f.read()
            conn = self._get_conn()
            conn.executescript(schema)
            conn.close()
            logger.info("Database initialized")

    # ── Users ──

    def ensure_user(self, chat_id: int, username: str = "", first_name: str = ""):
        conn = self._get_conn()
        conn.execute(
            "INSERT OR IGNORE INTO users (chat_id, username, first_name) VALUES (?, ?, ?)",
            (chat_id, username, first_name)
        )
        conn.commit()
        conn.close()

    def get_active_users(self) -> List[Dict]:
        conn = self._get_conn()
        rows = conn.execute("SELECT * FROM users WHERE is_active = 1").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_user_count(self) -> int:
        conn = self._get_conn()
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        conn.close()
        return count

    # ── Watches ──

    def add_watch(self, chat_id: int, name: str, search_text: str,
                  max_price: float, catalog_ids: list = None,
                  brand_ids: list = None, vinted_url: str = "") -> int:
        conn = self._get_conn()
        cursor = conn.execute(
            """INSERT INTO watches (chat_id, name, search_text, max_price,
               catalog_ids, brand_ids, vinted_url)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (chat_id, name, search_text, max_price,
             json.dumps(catalog_ids or []),
             json.dumps(brand_ids or []),
             vinted_url)
        )
        watch_id = cursor.lastrowid
        conn.commit()
        conn.close()
        logger.info(f"Watch #{watch_id} added for chat {chat_id}: {name}")
        return watch_id

    def get_user_watches(self, chat_id: int) -> List[Dict]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM watches WHERE chat_id = ? AND is_active = 1 ORDER BY id",
            (chat_id,)
        ).fetchall()
        conn.close()
        result = []
        for r in rows:
            d = dict(r)
            d['catalog_ids'] = json.loads(d.get('catalog_ids', '[]'))
            d['brand_ids'] = json.loads(d.get('brand_ids', '[]'))
            d['size_ids'] = json.loads(d.get('size_ids', '[]'))
            d['color_ids'] = json.loads(d.get('color_ids', '[]'))
            d['status_ids'] = json.loads(d.get('status_ids', '[]'))
            result.append(d)
        return result

    def get_all_active_watches(self) -> List[Dict]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM watches WHERE is_active = 1 ORDER BY chat_id, id"
        ).fetchall()
        conn.close()
        result = []
        for r in rows:
            d = dict(r)
            d['catalog_ids'] = json.loads(d.get('catalog_ids', '[]'))
            d['brand_ids'] = json.loads(d.get('brand_ids', '[]'))
            d['size_ids'] = json.loads(d.get('size_ids', '[]'))
            d['color_ids'] = json.loads(d.get('color_ids', '[]'))
            d['status_ids'] = json.loads(d.get('status_ids', '[]'))
            result.append(d)
        return result

    def remove_watch(self, chat_id: int, watch_id: int) -> bool:
        conn = self._get_conn()
        cursor = conn.execute(
            "UPDATE watches SET is_active = 0 WHERE id = ? AND chat_id = ?",
            (watch_id, chat_id)
        )
        conn.commit()
        affected = cursor.rowcount
        conn.close()
        return affected > 0

    def get_watch_count(self, chat_id: int) -> int:
        conn = self._get_conn()
        count = conn.execute(
            "SELECT COUNT(*) FROM watches WHERE chat_id = ? AND is_active = 1",
            (chat_id,)
        ).fetchone()[0]
        conn.close()
        return count

    # ── Seen items ──

    def is_seen(self, chat_id: int, item_id: str) -> bool:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT 1 FROM seen_items WHERE chat_id = ? AND item_id = ?",
            (chat_id, item_id)
        ).fetchone()
        conn.close()
        return row is not None

    def mark_seen(self, chat_id: int, watch_id: int, item_id: str,
                  title: str = "", price: float = 0, url: str = ""):
        conn = self._get_conn()
        conn.execute(
            """INSERT OR IGNORE INTO seen_items
               (chat_id, watch_id, item_id, title, price, url)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (chat_id, watch_id, item_id, title, price, url)
        )
        conn.commit()
        conn.close()

    def get_seen_count(self, chat_id: int) -> int:
        conn = self._get_conn()
        count = conn.execute(
            "SELECT COUNT(*) FROM seen_items WHERE chat_id = ?",
            (chat_id,)
        ).fetchone()[0]
        conn.close()
        return count

    # ── Blacklist ──

    def get_blacklist(self, chat_id: int = None) -> List[str]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT word FROM blacklist WHERE chat_id IS NULL OR chat_id = ?",
            (chat_id,)
        ).fetchall()
        conn.close()
        return [r['word'] for r in rows]

    # ── Stats ──

    def get_stats(self) -> Dict:
        conn = self._get_conn()
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        watches = conn.execute("SELECT COUNT(*) FROM watches WHERE is_active = 1").fetchone()[0]
        seen = conn.execute("SELECT COUNT(*) FROM seen_items").fetchone()[0]
        conn.close()
        return {"users": users, "watches": watches, "seen_items": seen}
