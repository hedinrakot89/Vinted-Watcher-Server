-- Vinted Watcher Server — SQLite Schema

-- Users table: one row per Telegram user
CREATE TABLE IF NOT EXISTS users (
    chat_id     INTEGER PRIMARY KEY,
    username    TEXT,
    first_name  TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    is_active   INTEGER DEFAULT 1
);

-- Watches: each user can have multiple watches
CREATE TABLE IF NOT EXISTS watches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL,
    name        TEXT NOT NULL,
    search_text TEXT NOT NULL,
    max_price   REAL NOT NULL DEFAULT 999,
    catalog_ids TEXT DEFAULT '[]',         -- JSON array
    brand_ids   TEXT DEFAULT '[]',         -- JSON array
    size_ids    TEXT DEFAULT '[]',         -- JSON array
    color_ids   TEXT DEFAULT '[]',         -- JSON array
    status_ids  TEXT DEFAULT '[]',         -- JSON array
    vinted_url  TEXT DEFAULT '',
    is_active   INTEGER DEFAULT 1,
    created_at  TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (chat_id) REFERENCES users(chat_id)
);

-- Seen listings: track which items each user has seen
CREATE TABLE IF NOT EXISTS seen_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL,
    watch_id    INTEGER NOT NULL,
    item_id     TEXT NOT NULL,
    title       TEXT,
    price       REAL,
    url         TEXT,
    seen_at     TEXT DEFAULT (datetime('now')),
    UNIQUE(chat_id, item_id),
    FOREIGN KEY (chat_id) REFERENCES users(chat_id),
    FOREIGN KEY (watch_id) REFERENCES watches(id)
);

-- Blacklist: global + per-user blacklist words
CREATE TABLE IF NOT EXISTS blacklist (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER,                  -- NULL = global
    word        TEXT NOT NULL,
    UNIQUE(chat_id, word)
);

-- Insert default global blacklist
INSERT OR IGNORE INTO blacklist (chat_id, word) VALUES
    (NULL, 'broken'), (NULL, 'damaged'), (NULL, 'stained'),
    (NULL, 'faulty'), (NULL, 'ripped'), (NULL, 'torn'),
    (NULL, 'defect'), (NULL, 'replica'), (NULL, 'fake'), (NULL, 'inspired');
