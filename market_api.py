"""
Warframe Market API Module
Handles all interactions with the warframe.market API (v2)
"""

import os
import time
import random
import asyncio
import aiohttp
import logging
from typing import List, Dict, Optional

# Set up logging
logger = logging.getLogger(__name__)


class WarframeMarketAPI:
    """
    Client for interacting with the warframe.market API v2
    
    API Documentation: https://42bytes.notion.site/WFM-Api-v2-Documentation-5d987e4aa2f74b55a80db1a09932459d
    """
    
    BASE_URL = "https://api.warframe.market/v2"
    PLATFORM = "pc"  # Can be: pc, ps4, xbox, switch, mobile
    
    def __init__(self, platform: str = "pc"):
        """
        Initialize the Warframe Market API client
        
        Args:
            platform: Gaming platform (pc, ps4, xbox, switch)
        """
        self.platform = platform
        # Optional custom UA from env
        custom_ua = os.getenv("WFM_USER_AGENT")
        ua = custom_ua if custom_ua else "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36"

        # Set headers according to warframe.market v2 expectations; try browser-like defaults
        self.headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "User-Agent": ua,
            "Language": "en",
            "Platform": self.platform,
            "Crossplay": "true",
            "Origin": "https://warframe.market",
            "Referer": "https://warframe.market/",
        }

        # Track last HTTP statuses for diagnostics
        self.last_status_items: Optional[int] = None
        self.last_status_orders: Optional[int] = None

        # Reuse a session to avoid new TLS handshakes per request
        self._session: Optional[aiohttp.ClientSession] = None

        # Simple rate limit to avoid being blocked (seconds between requests)
        self.request_delay = float(os.getenv("WFM_DELAY", "0.35"))
        self.request_delay_jitter = float(os.getenv("WFM_DELAY_JITTER", "0.1"))
        self._last_request_ts = 0.0

        # Caching to reduce repeated hits
        self.cache_items_ttl = float(os.getenv("WFM_CACHE_ITEMS_TTL", "300"))  # seconds
        self.cache_orders_ttl = float(os.getenv("WFM_CACHE_ORDERS_TTL", "180"))  # seconds
        self._cache_items: Optional[Dict] = None  # {'ts': float, 'items': List[Dict]}
        self._cache_orders: Dict[str, Dict] = {}   # item_url_name -> {'ts': float, 'payload': Dict}
        self._cache_sets: Dict[str, Dict] = {}     # set_slug -> {'ts': float, 'items': List[Dict]}
        self._cache_blueprints: Dict[str, Dict] = {}  # item_slug -> {'ts': float, 'blueprint': Dict}

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session and not self._session.closed:
            return self._session
        timeout = aiohttp.ClientTimeout(total=25)
        self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def _throttle(self):
        if self.request_delay <= 0:
            return
        now = time.monotonic()
        elapsed = now - self._last_request_ts
        delay = self.request_delay
        if self.request_delay_jitter > 0:
            delay += random.uniform(0, self.request_delay_jitter)
        if elapsed < delay:
            await asyncio.sleep(delay - elapsed)
        self._last_request_ts = time.monotonic()
    
    async def get_item_orders(self, item_slug: str) -> Optional[Dict]:
        """
        Get top buy/sell orders for a specific item (v2: /orders/item/{slug}/top)
        Returns dict with keys: 'buy', 'sell'.
        """
        # Cache check
        if self.cache_orders_ttl > 0 and item_slug in self._cache_orders:
            entry = self._cache_orders[item_slug]
            if time.monotonic() - entry['ts'] < self.cache_orders_ttl:
                return entry['payload']

        url = f"{self.BASE_URL}/orders/item/{item_slug}/top"
        try:
            session = await self._get_session()
            await self._throttle()
            async with session.get(url, headers=self.headers) as response:
                self.last_status_orders = response.status
                if response.status == 200:
                    data = await response.json()
                    payload = data.get('data', {})
                    if self.cache_orders_ttl > 0:
                        self._cache_orders[item_slug] = {'ts': time.monotonic(), 'payload': payload}
                    return payload
                else:
                    text = await response.text()
                    logger.error(f"Error fetching orders for {item_slug}: HTTP {response.status} | Body: {text[:500]}")
                    if self.cache_orders_ttl > 0 and item_slug in self._cache_orders:
                        return self._cache_orders[item_slug]['payload']
                    return None
        except Exception as e:
            logger.exception(f"Exception fetching orders for {item_slug}: {e}")
            return None
    
    async def get_all_items(self) -> Optional[List[Dict]]:
        """
        Get list of all tradable items from warframe.market (v2).
        """
        # Cache check
        if self.cache_items_ttl > 0 and self._cache_items:
            if time.monotonic() - self._cache_items['ts'] < self.cache_items_ttl:
                return self._cache_items['items']

        url = f"{self.BASE_URL}/items"
        try:
            session = await self._get_session()
            await self._throttle()
            async with session.get(url, headers=self.headers) as response:
                self.last_status_items = response.status
                if response.status == 200:
                    data = await response.json()
                    items = data.get('data', [])
                    if self.cache_items_ttl > 0:
                        self._cache_items = {'ts': time.monotonic(), 'items': items}
                    return items
                text = await response.text()
                logger.error(f"Error fetching items list: HTTP {response.status} | Body: {text[:500]}")
                return None
        except Exception as e:
            logger.exception(f"Exception fetching items list: {e}")
            return None



    async def get_item_set(self, item_slug: str) -> Optional[List[Dict]]:
        """
        Get set composition for an item (v2: /item/{slug}/set)
        Returns list of item dicts in the set.
        """
        if self.cache_items_ttl > 0 and item_slug in self._cache_sets:
            entry = self._cache_sets[item_slug]
            if time.monotonic() - entry['ts'] < self.cache_items_ttl:
                return entry['items']

        url = f"{self.BASE_URL}/item/{item_slug}/set"
        try:
            session = await self._get_session()
            await self._throttle()
            async with session.get(url, headers=self.headers) as response:
                if response.status == 200:
                    data = await response.json()
                    raw_data = data.get('data', {})
                    items = raw_data.get('items', []) if isinstance(raw_data, dict) else raw_data
                    if self.cache_items_ttl > 0:
                        self._cache_sets[item_slug] = {'ts': time.monotonic(), 'items': items}
                    return items
                text = await response.text()
                logger.error(f"Error fetching item set for {item_slug}: HTTP {response.status} | Body: {text[:500]}")
                return None
        except Exception as e:
            logger.exception(f"Exception fetching item set for {item_slug}: {e}")
            return None
    
    async def get_item_blueprint(self, item_slug: str) -> Optional[Dict]:
        """
        Get item blueprint with component quantities (v2: /items/{slug}/blueprint).
        
        Expected JSON structure per v2 API docs:
        {
            "data": {
                "blueprint": {
                    "components": [
                        {"item": "dual_kamas_prime_blade", "quantity": 2},
                        {"item": "dual_kamas_prime_handle", "quantity": 2}
                    ]
                }
            }
        }
        or
        {
            "payload": {
                "blueprint": {...}
            }
        }
        
        Returns:
            Blueprint dict with 'components' list containing quantity info, or None if not found.
        """
        if self.cache_items_ttl > 0 and item_slug in self._cache_blueprints:
            entry = self._cache_blueprints[item_slug]
            if time.monotonic() - entry['ts'] < self.cache_items_ttl:
                return entry['blueprint']

        url = f"{self.BASE_URL}/items/{item_slug}/blueprint"
        try:
            session = await self._get_session()
            await self._throttle()
            async with session.get(url, headers=self.headers) as response:
                if response.status == 200:
                    data = await response.json()
                    # Try both v2 structure (data) and v1-style (payload)
                    raw = data.get('data') or data.get('payload') or {}
                    blueprint = raw.get('blueprint') or raw
                    
                    if self.cache_items_ttl > 0:
                        self._cache_blueprints[item_slug] = {'ts': time.monotonic(), 'blueprint': blueprint}
                    return blueprint
                if response.status == 404:
                    # blueprint not available for this item
                    return None
                text = await response.text()
                logger.error(f"Error fetching blueprint for {item_slug}: HTTP {response.status} | Body: {text[:500]}")
                return None
        except Exception as e:
            logger.exception(f"Exception fetching blueprint for {item_slug}: {e}")
            return None
    
    def get_lowest_sell_price(self, orders_data: Dict, allowed_statuses: Optional[set] = None) -> Optional[int]:
        """
        Extract the lowest sell price from orders data
        
        Args:
            orders_data: Order data from get_item_orders()
            allowed_statuses: Optional set of user statuses to include (e.g., {"ingame"})
        
        Returns:
            Lowest sell price in platinum or None if not found
        """
        if not orders_data:
            return None
        sell_orders = orders_data.get('sell') or []
        
        # Filter by status if specified
        if allowed_statuses is not None:
            try:
                sell_orders = [
                    o for o in sell_orders
                    if (o.get('user') or {}).get('status') in allowed_statuses
                ]
            except Exception:
                pass
        
        if not sell_orders:
            return None
        return min(order.get('platinum') for order in sell_orders if order.get('platinum') is not None)
    
    def get_highest_sell_price(self, orders_data: Dict) -> Optional[int]:
        """
        Extract the highest sell price from orders data
        
        Args:
            orders_data: Order data from get_item_orders()
        
        Returns:
            Highest sell price in platinum or None if not found
        """
        if not orders_data:
            return None
        sell_orders = orders_data.get('sell') or []
        if not sell_orders:
            return None
        return max(order.get('platinum') for order in sell_orders if order.get('platinum') is not None)
    
    def get_highest_buy_price(self, orders_data: Dict) -> Optional[int]:
        """
        Extract the highest buy price from orders data
        
        Args:
            orders_data: Order data from get_item_orders()
        
        Returns:
            Highest buy price in platinum or None if not found
        """
        if not orders_data:
            return None
        buy_orders = orders_data.get('buy') or []
        if not buy_orders:
            return None
        return max(order.get('platinum') for order in buy_orders if order.get('platinum') is not None)