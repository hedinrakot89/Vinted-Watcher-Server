"""
Vinted API scraper — shared instance for all users.
Uses vinted_scraper v3 library.
"""

import logging
from typing import List, Dict, Optional
from vinted_scraper import VintedScraper

logger = logging.getLogger(__name__)


class VintedAPI:
    """Thin wrapper around vinted_scraper for our needs."""

    def __init__(self, base_url: str = "https://www.vinted.co.uk"):
        self.base_url = base_url
        self._scraper = None

    def _ensure(self):
        if self._scraper is None:
            self._scraper = VintedScraper(self.base_url)
            logger.info("VintedScraper initialized")

    def search(self, params: dict) -> List[Dict]:
        """Search and return normalized item dicts."""
        self._ensure()

        query = {}
        for key in ('search_text', 'brand_ids', 'catalog_ids',
                     'price_from', 'price_to', 'order',
                     'size_ids', 'color_ids', 'status_ids'):
            val = params.get(key)
            if val:
                query[key] = val

        if 'order' not in query:
            query['order'] = 'newest_first'

        try:
            items = self._scraper.search(query)
        except Exception as e:
            logger.error(f"Search error: {e}")
            # Reset scraper on error (cookie might be stale)
            self._scraper = None
            return []

        if not items:
            return []

        ads = []
        for item in items:
            ad = self._parse(item)
            if ad:
                ads.append(ad)
        return ads

    def _parse(self, item) -> Optional[Dict]:
        try:
            item_id = str(getattr(item, "id", "") or "")
            title = getattr(item, "title", "") or ""
            if not item_id or not title:
                return None

            # Price
            price = 0.0
            price_val = getattr(item, "price", None)
            if isinstance(price_val, (int, float)):
                price = float(price_val)
            elif isinstance(price_val, str):
                clean = "".join(c for c in price_val if c.isdigit() or c == ".")
                price = float(clean) if clean else 0.0

            # URL
            url = getattr(item, "url", "") or ""
            if not url and item_id:
                url = f"{self.base_url}/items/{item_id}"

            # Photo
            photo_url = ""
            photo = getattr(item, "photo", None)
            if photo:
                if isinstance(photo, dict):
                    photo_url = photo.get("url", "")
                elif hasattr(photo, "url"):
                    photo_url = photo.url
            if not photo_url:
                photos = getattr(item, "photos", None)
                if photos and isinstance(photos, list) and photos:
                    first = photos[0]
                    if isinstance(first, dict):
                        photo_url = first.get("url", "")
                    elif hasattr(first, "url"):
                        photo_url = first.url

            # Brand
            brand = ""
            bt = getattr(item, "brand_title", None)
            if bt and isinstance(bt, str):
                brand = bt
            else:
                bo = getattr(item, "brand", None)
                if bo:
                    if isinstance(bo, str):
                        brand = bo
                    elif hasattr(bo, "title"):
                        brand = bo.title or ""

            size = getattr(item, "size_title", "") or ""

            return {
                "id": item_id,
                "title": title.strip(),
                "price": price,
                "url": url,
                "photo_url": photo_url,
                "brand": brand,
                "size": size,
            }
        except Exception as e:
            logger.debug(f"Parse error: {e}")
            return None
