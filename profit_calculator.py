"""
Profit Calculator Module
Handles profit calculations for Prime set flips
"""

from typing import List, Dict, Optional
from market_api import WarframeMarketAPI


class ProfitCalculator:
    """
    Calculate profit margins for Prime set flips
    
    Compares the price of a complete Prime set with the sum of individual part prices
    to identify profitable flipping opportunities.
    """
    
    def __init__(self, market_api: WarframeMarketAPI):
        """
        Initialize the profit calculator
        
        Args:
            market_api: Instance of WarframeMarketAPI for fetching prices
        """
        self.market_api = market_api
    
    async def calculate_set_flip_profit(self, set_name: str, part_names: List[str]) -> Optional[Dict]:
        """
        Calculate profit for flipping a Prime set
        
        Strategy: Buy individual parts, sell as complete set
        
        Args:
            set_name: URL name of the complete set (e.g., "ember_prime_set")
            part_names: List of URL names for individual parts
        
        Returns:
            Dictionary with profit analysis or None if calculation failed
        """
        # Get set price: use the highest sell offer (as requested);
        # fallback to highest buy or lowest sell if needed.
        set_orders = await self.market_api.get_item_orders(set_name)
        if not set_orders:
            return None
        
        set_sell_price = self.market_api.get_highest_sell_price(set_orders)
        if set_sell_price is None:
            set_sell_price = self.market_api.get_highest_buy_price(set_orders)
        if set_sell_price is None:
            set_sell_price = self.market_api.get_lowest_sell_price(set_orders)
        if set_sell_price is None:
            return None
        
        # Get individual part prices, respecting required quantities
        parts_buy_cost = 0
        part_details = []

        # Count how many of each part is needed (e.g., Dual Kamas needs 2 blades, 2 handles)
        counts: Dict[str, int] = {}
        for pname in part_names:
            counts[pname] = counts.get(pname, 0) + 1

        for part_name, qty in counts.items():
            part_orders = await self.market_api.get_item_orders(part_name)
            if not part_orders:
                return None

            # Only use sellers currently online ingame
            unit_price = self.market_api.get_lowest_sell_price(part_orders, allowed_statuses={"ingame"})
            if unit_price is None:
                return None

            total_price = unit_price * qty
            parts_buy_cost += total_price
            part_details.append({
                'name': part_name,
                'quantity': qty,
                'unit_price': unit_price,
                'price': total_price
            })
        
        # Calculate profit
        profit = set_sell_price - parts_buy_cost
        profit_percentage = (profit / parts_buy_cost * 100) if parts_buy_cost > 0 else 0
        
        return {
            'set_name': set_name,
            'set_sell_price': set_sell_price,
            'parts_buy_cost': parts_buy_cost,
            'profit': profit,
            'profit_percentage': profit_percentage,
            'part_details': part_details,
            'is_profitable': profit > 0
        }
    
    async def find_best_flips(self, prime_sets: List[Dict], top_n: int = 10) -> List[Dict]:
        """
        Find the best Prime set flips from a list of sets
        
        Args:
            prime_sets: List of dicts with 'set_name' and 'part_names' keys
            top_n: Number of top flips to return
        
        Returns:
            List of profitable flips sorted by profit margin
        """
        flip_results = []
        
        for prime_set in prime_sets:
            result = await self.calculate_set_flip_profit(
                prime_set['set_name'],
                prime_set['part_names']
            )
            
            if result and result['is_profitable']:
                flip_results.append(result)
        
        # Sort by profit percentage (best margins first)
        flip_results.sort(key=lambda x: x['profit_percentage'], reverse=True)
        
        return flip_results[:top_n]
    
    def format_profit_result(self, result: Dict) -> str:
        """
        Format a profit calculation result into a readable string
        
        Args:
            result: Result dictionary from calculate_set_flip_profit()
        
        Returns:
            Formatted string with profit details
        """
        if not result:
            return "No data available"
        
        profit_indicator = "✅" if result['is_profitable'] else "❌"
        
        output = f"{profit_indicator} **{result['set_name']}**\n"
        output += f"Set Sell Price: {result['set_sell_price']}p\n"
        output += f"Parts Buy Cost: {result['parts_buy_cost']}p\n"
        output += f"Profit: {result['profit']:+d}p ({result['profit_percentage']:+.1f}%)\n"
        
        return output