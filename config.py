"""
Configuration for Vinted Watcher Server
All settings via environment variables for easy deployment.
"""

import os

# Telegram Bot
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

# Vinted
VINTED_BASE_URL = os.environ.get("VINTED_BASE_URL", "https://www.vinted.co.uk")
CURRENCY = os.environ.get("CURRENCY", "\u00a3")  # £

# Scan intervals (seconds)
MIN_INTERVAL = int(os.environ.get("MIN_INTERVAL", "90"))
MAX_INTERVAL = int(os.environ.get("MAX_INTERVAL", "180"))

# Limits
MAX_WATCHES_PER_USER = int(os.environ.get("MAX_WATCHES_PER_USER", "10"))
MAX_PRICE_DEFAULT = float(os.environ.get("MAX_PRICE_DEFAULT", "100"))

# Database
DB_PATH = os.environ.get("DB_PATH", "data/vinted_watcher.db")

# Admin (your Telegram chat_id — gets status reports)
ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "0"))
