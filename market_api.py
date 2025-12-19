"""
Warframe Market API Module
Handles all interactions with the warframe.market API
"""

import aiohttp
import logging
from typing import List, Dict, Optional

# Set up logging
logger = logging.getLogger(__name__)


class WarframeMarketAPI:
    """
    Client for interacting with the warframe.market API
    
    API Documentation: https://docs.warframe.market/
    """
    
    BASE_URL = "https://api.warframe.market/v1"
    PLATFORM = "pc"  # Can be: pc, ps4, xbox, switch
    
    def __init__(self, platform: str = "pc"):
        """
        Initialize the Warframe Market API client
        
        Args:
            platform: Gaming platform (pc, ps4, xbox, switch)
        """
        self.platform = platform
        self.headers = {
            "User-Agent": "PrimeBroker-Bot/1.0",
            "Language": "en",
            "Platform": self.platform
        }
    
    async def get_item_orders(self, item_url_name: str) -> Optional[Dict]:
        """
        Get buy and sell orders for a specific item
        
        Args:
            item_url_name: URL-friendly name of the item (e.g., "ember_prime_set")
        
        Returns:
            Dictionary containing order information or None if failed
        """
        url = f"{self.BASE_URL}/items/{item_url_name}/orders"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self.headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get('payload', {})
                    else:
                        logger.error(f"Error fetching orders for {item_url_name}: HTTP {response.status}")
                        return None
        except Exception as e:
            logger.exception(f"Exception fetching orders for {item_url_name}: {e}")
            return None
    
    async def get_all_items(self) -> Optional[List[Dict]]:
        """
        Get list of all tradeable items from warframe.market
        
        Returns:
            List of items or None if failed
        """
        url = f"{self.BASE_URL}/items"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self.headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get('payload', {}).get('items', [])
                    else:
                        logger.error(f"Error fetching items list: HTTP {response.status}")
                        return None
        except Exception as e:
            logger.exception(f"Exception fetching items list: {e}")
            return None
    
    def get_lowest_sell_price(self, orders_data: Dict) -> Optional[int]:
        """
        Extract the lowest sell price from orders data
        
        Args:
            orders_data: Order data from get_item_orders()
        
        Returns:
            Lowest sell price in platinum or None if not found
        """
        if not orders_data or 'orders' not in orders_data:
            return None
        
        sell_orders = [
            order for order in orders_data['orders']
            if order.get('order_type') == 'sell' and order.get('user', {}).get('status') == 'ingame'
        ]
        
        if not sell_orders:
            return None
        
        return min(order['platinum'] for order in sell_orders)
    
    def get_highest_buy_price(self, orders_data: Dict) -> Optional[int]:
        """
        Extract the highest buy price from orders data
        
        Args:
            orders_data: Order data from get_item_orders()
        
        Returns:
            Highest buy price in platinum or None if not found
        """
        if not orders_data or 'orders' not in orders_data:
            return None
        
        buy_orders = [
            order for order in orders_data['orders']
            if order.get('order_type') == 'buy' and order.get('user', {}).get('status') == 'ingame'
        ]
        
        if not buy_orders:
            return None
        
        return max(order['platinum'] for order in buy_orders)