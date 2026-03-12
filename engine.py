"""
Watch Engine — background scanner that checks all watches and sends notifications.
Runs as an asyncio task alongside the Telegram bot.
"""

import asyncio
import random
import logging
from typing import Dict, List

from config import MIN_INTERVAL, MAX_INTERVAL, CURRENCY, VINTED_BASE_URL
from database import Database
from scraper import VintedAPI

logger = logging.getLogger(__name__)


class WatchEngine:
    """Scans Vinted for all active watches and sends Telegram notifications."""

    def __init__(self, bot, db: Database):
        self.bot = bot  # telegram.Bot instance
        self.db = db
        self.scraper = VintedAPI(VINTED_BASE_URL)
        self._running = False

    async def start(self):
        """Start the background scanning loop."""
        self._running = True
        logger.info("Watch engine started")

        cycle = 0
        while self._running:
            cycle += 1
            try:
                await self._scan_cycle(cycle)
            except Exception as e:
                logger.error(f"Engine cycle error: {e}", exc_info=True)

            pause = self._natural_pause(MIN_INTERVAL, MAX_INTERVAL)
            logger.info(f"Engine pause: {pause}s ({pause // 60}m {pause % 60}s)")
            await asyncio.sleep(pause)

    def stop(self):
        self._running = False
        logger.info("Watch engine stopped")

    async def _scan_cycle(self, cycle: int):
        """One full scan cycle — check all active watches."""
        watches = self.db.get_all_active_watches()
        if not watches:
            return

        logger.info(f"Cycle #{cycle}: scanning {len(watches)} watches")

        # Group by search to avoid duplicate API calls
        search_groups: Dict[str, List[dict]] = {}
        for w in watches:
            key = f"{w['search_text']}|{w.get('max_price', 999)}"
            if key not in search_groups:
                search_groups[key] = []
            search_groups[key].append(w)

        for key, group_watches in search_groups.items():
            first = group_watches[0]

            params = {
                "search_text": first["search_text"],
                "price_to": first.get("max_price", 0),
                "catalog_ids": first.get("catalog_ids", []),
                "brand_ids": first.get("brand_ids", []),
            }

            # Run search in executor (vinted_scraper is synchronous)
            try:
                items = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: self.scraper.search(params)
                )
            except Exception as e:
                logger.error(f"Search error for '{first['search_text']}': {e}")
                continue

            if not items:
                continue

            logger.info(f"Found {len(items)} items for '{first['search_text']}'")

            # Process each watch in this group
            for watch in group_watches:
                await self._process_watch(watch, items)

            # Small pause between different search groups
            await asyncio.sleep(random.uniform(2, 5))

    async def _process_watch(self, watch: dict, items: list):
        """Process items for a single watch — filter and notify."""
        chat_id = watch["chat_id"]
        watch_id = watch["id"]
        max_price = watch.get("max_price", 999)
        search_text = watch.get("search_text", "").lower()
        blacklist = self.db.get_blacklist(chat_id)

        brand_keyword = search_text.split()[0] if search_text else ""
        deals_found = 0

        for item in items:
            item_id = item.get("id", "")
            if not item_id:
                continue

            # Already seen?
            if self.db.is_seen(chat_id, item_id):
                continue

            title = item.get("title", "")
            title_lower = title.lower()
            price = item.get("price", 0)

            # Blacklist check
            if any(bw in title_lower for bw in blacklist):
                self.db.mark_seen(chat_id, watch_id, item_id, title, price)
                continue

            # Brand + price check
            is_deal = False
            if brand_keyword and brand_keyword in title_lower:
                if price <= max_price:
                    is_deal = True
            elif not brand_keyword and price <= max_price:
                is_deal = True

            if is_deal:
                deals_found += 1
                await self._send_notification(chat_id, watch, item)

            self.db.mark_seen(chat_id, watch_id, item_id, title, price,
                              item.get("url", ""))

        if deals_found:
            logger.info(
                f"Watch #{watch_id} ({watch['name']}): "
                f"{deals_found} deals sent to {chat_id}"
            )

    async def _send_notification(self, chat_id: int, watch: dict, item: dict):
        """Send a deal notification to the user."""
        title = item.get("title", "Unknown")
        price = item.get("price", 0)
        max_price = watch.get("max_price", 0)
        url = item.get("url", "")
        brand = item.get("brand", "")
        photo_url = item.get("photo_url", "")
        savings = max_price - price

        text = (
            f"🔥 <b>Deal Found!</b>\n\n"
            f"📌 {title}\n"
        )
        if brand:
            text += f"🏷 {brand}\n"
        text += (
            f"💰 <b>{CURRENCY}{price:.2f}</b>"
            f" (max {CURRENCY}{max_price:.0f}"
        )
        if savings > 0:
            text += f", save {CURRENCY}{savings:.2f}"
        text += ")\n"
        if item.get("size"):
            text += f"📏 {item['size']}\n"
        text += f"\n🔗 <a href=\"{url}\">View on Vinted</a>"

        try:
            if photo_url:
                await self.bot.send_photo(
                    chat_id=chat_id,
                    photo=photo_url,
                    caption=text,
                    parse_mode="HTML",
                )
            else:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    parse_mode="HTML",
                    disable_web_page_preview=False,
                )
        except Exception as e:
            logger.error(f"Failed to send to {chat_id}: {e}")

    @staticmethod
    def _natural_pause(min_sec: int, max_sec: int) -> int:
        roll = random.random()
        if roll < 0.15:
            return random.randint(min_sec, min_sec + (max_sec - min_sec) // 3)
        elif roll < 0.85:
            mid = (min_sec + max_sec) / 2
            std = (max_sec - min_sec) / 4
            p = int(random.gauss(mid, std))
            return max(min_sec, min(max_sec, p))
        else:
            return random.randint(max_sec, max_sec * 2)
