"""
PrimeBroker Discord Bot
A Discord bot for finding profitable Warframe Prime set flips using warframe.market API
"""

import os
import logging
import discord
from discord import app_commands
from dotenv import load_dotenv
from market_api import WarframeMarketAPI
from profit_calculator import ProfitCalculator

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Bot configuration
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')

if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN not found in environment variables. Please create a .env file.")

# Initialize Discord client with intents
intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

# Initialize market API and profit calculator
market_api = WarframeMarketAPI()
profit_calc = ProfitCalculator(market_api)


@client.event
async def on_ready():
    """Event handler for when the bot is ready"""
    await tree.sync()
    logger.info(f'Bot is ready! Logged in as {client.user.name} (ID: {client.user.id})')
    logger.info(f'Connected to {len(client.guilds)} guild(s)')
    print(f'Bot is ready! Logged in as {client.user.name} (ID: {client.user.id})')
    print(f'Connected to {len(client.guilds)} guild(s)')
    print('------')


@tree.command(name="ping", description="Check if the bot is responsive")
async def ping(interaction: discord.Interaction):
    """Simple ping command to check bot responsiveness"""
    latency = round(client.latency * 1000)
    await interaction.response.send_message(
        f'🏓 Pong! Latency: {latency}ms',
        ephemeral=True
    )


@tree.command(name="primeflips", description="Find profitable Prime set flips")
async def primeflips(interaction: discord.Interaction):
    """
    Command to find profitable Prime set flips
    This is a stub implementation that will be expanded later
    """
    await interaction.response.defer(thinking=True)
    
    # Stub implementation - to be completed
    embed = discord.Embed(
        title="🔍 Prime Flip Analysis",
        description="Analyzing warframe.market for profitable Prime set flips...",
        color=discord.Color.blue()
    )
    
    embed.add_field(
        name="Status",
        value="⚠️ This feature is currently under development.",
        inline=False
    )
    
    embed.add_field(
        name="Coming Soon",
        value="• Prime set vs parts price comparison\n• Profit margin calculations\n• Top flip recommendations",
        inline=False
    )
    
    embed.set_footer(text="Data from warframe.market")
    
    await interaction.followup.send(embed=embed)


def main():
    """Main function to run the bot"""
    if not DISCORD_TOKEN:
        logger.error("DISCORD_TOKEN not found. Please check your .env file.")
        print("Error: DISCORD_TOKEN not found. Please check your .env file.")
        return
    
    logger.info("Starting PrimeBroker bot...")
    print("Starting PrimeBroker bot...")
    client.run(DISCORD_TOKEN)


if __name__ == "__main__":
    main()