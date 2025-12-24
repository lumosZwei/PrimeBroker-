"""
PrimeBroker Discord Bot
A Discord bot for finding profitable Warframe Prime set flips using warframe.market API
"""

import os
import asyncio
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
ALLOWED_CHANNEL_ID = os.getenv('ALLOWED_CHANNEL_ID')  # optional: numeric ID as string
ALLOWED_CHANNEL_NAME = os.getenv('ALLOWED_CHANNEL_NAME')  # optional: channel name

if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN not found in environment variables. Please create a .env file.")

# Initialize Discord client with intents
intents = discord.Intents.default()
"""
For slash-commands only, the Message Content intent is not required.
Keeping it disabled avoids the PrivilegedIntentsRequired error unless you
explicitly enable the intent in the Discord Developer Portal.
"""
intents.message_content = False
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

# Initialize market API and profit calculator
market_api = WarframeMarketAPI()
profit_calc = ProfitCalculator(market_api)


async def _build_part_slugs_with_qty(set_slug: str) -> list:
    """Return part slugs expanded by required quantity using v2 blueprint/set endpoints."""
    part_slugs = []

    # Try v2 blueprint endpoint first (has accurate quantities)
    blueprint = await market_api.get_item_blueprint(set_slug)
    if blueprint:
        logger.info(f"Processing {set_slug} via blueprint")
        
        # Try multiple possible field names for components list
        components = (
            blueprint.get('components')
            or blueprint.get('parts')
            or blueprint.get('componentsList')
            or blueprint.get('components_list')
            or []
        )
        
        for comp in components:
            # Component can have 'item', 'urlName', etc.
            slug = (
                comp.get('item')
                or comp.get('urlName')
                or comp.get('url_name')
                or comp.get('slug')
            )
            if not slug or slug == set_slug:
                continue
            
            # Try multiple possible field names for quantity
            qty = (
                comp.get('quantity')
                or comp.get('count')
                or comp.get('quantity_for_set')
                or comp.get('quantityForSet')
                or 1
            )
            try:
                qty = int(qty)
            except Exception:
                qty = 1
            
            # Debug: log quantities >1 to verify API data
            if qty > 1:
                logger.info(f"Blueprint {set_slug}: {slug} x{qty}")
            
            part_slugs.extend([slug] * max(1, qty))

    # Fallback: v2 set endpoint if blueprint not available
    if not part_slugs:
        set_items = await market_api.get_item_set(set_slug)
        if set_items:
            logger.info(f"Processing {set_slug} via set endpoint")
            for entry in set_items:
                slug = entry.get('urlName') or entry.get('slug') or entry.get('url_name')
                if not slug or slug == set_slug:
                    continue
                qty = (
                    entry.get('quantityInSet')
                    or entry.get('quantityForSet')
                    or entry.get('quantity_for_set')
                    or entry.get('quantity')
                    or 1
                )
                try:
                    qty = int(qty)
                except Exception:
                    qty = 1
                
                if qty > 1:
                    logger.info(f"Set {set_slug}: {slug} x{qty}")
                
                part_slugs.extend([slug] * max(1, qty))

    # Final fallback: derive common blueprint/body parts if API returns nothing
    if not part_slugs:
        logger.warning(f"No parts found via API for {set_slug}, using generic fallback")
        base = set_slug.replace('_set', '')
        part_slugs = [
            f"{base}_blueprint",
            f"{base}_neuroptics",
            f"{base}_chassis",
            f"{base}_systems",
            f"{base}_barrel",
            f"{base}_receiver",
            f"{base}_stock",
            f"{base}_blade",
            f"{base}_handle",
        ]
        seen = set()
        part_slugs = [p for p in part_slugs if not (p in seen or seen.add(p))]

    return part_slugs


def _is_allowed_channel(interaction: discord.Interaction) -> bool:
    """Return True if the interaction is in the allowed channel (or no restriction set)."""
    try:
        if ALLOWED_CHANNEL_ID:
            # Compare as integers to avoid type mismatch
            return int(interaction.channel_id) == int(ALLOWED_CHANNEL_ID)
        if ALLOWED_CHANNEL_NAME:
            ch = interaction.channel
            return hasattr(ch, 'name') and ch.name == ALLOWED_CHANNEL_NAME
        return True
    except Exception:
        return False

def _allowed_channel_hint() -> str:
    """Human-friendly hint of the configured channel for error messages."""
    if ALLOWED_CHANNEL_ID:
        return f"Bitte nutze den Kanal <#{ALLOWED_CHANNEL_ID}>."
    if ALLOWED_CHANNEL_NAME:
        return f"Bitte nutze den Kanal #{ALLOWED_CHANNEL_NAME}."
    return "Bitte nutze den vorgesehenen Kanal."


@client.event
async def on_ready():
    """Event handler for when the bot is ready"""
    # Sync globally and per guild to ensure new commands (e.g., /weaponflips) appear quickly
    try:
        global_sync = await tree.sync()
        logger.info(f"Global sync ok, {len(global_sync)} commands")
    except Exception as exc:
        logger.warning(f"Global sync failed: {exc}")

    for guild in client.guilds:
        try:
            # Ensure globals are available instantly in this guild
            tree.copy_global_to(guild=guild)
            guild_sync = await tree.sync(guild=guild)
            logger.info(f"Synced commands for guild {guild.name} ({guild.id}), {len(guild_sync)} commands")
        except Exception as exc:
            logger.warning(f"Failed to sync commands for guild {guild.name} ({guild.id}): {exc}")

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
    Compare all Prime Warframe sets and return the best flip
    """
    # Restrict to allowed channel; reply ephemeral elsewhere
    if not _is_allowed_channel(interaction):
        await interaction.response.send_message(
            f"❌ Dieser Befehl ist nur im Warframe-Market Kanal erlaubt. {_allowed_channel_hint()}",
            ephemeral=True
        )
        return
    await interaction.response.defer(thinking=True)
    
    # Fetch all items from warframe.market v2
    items = await market_api.get_all_items()
    using_fallback = False
    if not items:
        # Fallback: curated list of Prime Warframe sets (tradeable)
        using_fallback = True
        warframe_prime_sets = [
            'ash_prime_set', 'atlas_prime_set', 'banshee_prime_set', 'chroma_prime_set',
            'ember_prime_set', 'equinox_prime_set', 'frost_prime_set', 'gara_prime_set',
            'garuda_prime_set', 'harrow_prime_set', 'hydroid_prime_set', 'inaros_prime_set',
            'ivara_prime_set', 'khora_prime_set', 'limbo_prime_set', 'loki_prime_set',
            'mag_prime_set', 'mesa_prime_set', 'mirage_prime_set', 'nekros_prime_set',
            'nezha_prime_set', 'nidus_prime_set', 'nova_prime_set', 'nyx_prime_set',
            'oberon_prime_set', 'octavia_prime_set', 'revenant_prime_set', 'rhino_prime_set',
            'saryn_prime_set', 'trinity_prime_set', 'valkyr_prime_set', 'volt_prime_set',
            'wisp_prime_set', 'wukong_prime_set', 'zephyr_prime_set'
        ]
    else:
        # Filter to Prime Warframe sets (use slug/urlName, tags if present)
        warframe_prime_sets = []
        for it in items:
            slug = it.get('urlName') or it.get('slug') or it.get('url_name', '')
            tags = it.get('tags') or []
            if slug.endswith('_prime_set'):
                if isinstance(tags, list):
                    if 'warframe' in tags:
                        warframe_prime_sets.append(slug)
                else:
                    warframe_prime_sets.append(slug)

    # warframe_prime_sets already determined from items or fallback above

    if not warframe_prime_sets:
        await interaction.followup.send("❌ Keine Prime Warframe Sets gefunden.")
        return

    # Limit set count to avoid long waits when API blocks
    warframe_prime_sets = warframe_prime_sets[:15]

    # Build prime sets with parts from v2 set endpoint; fallback to derived names
    prime_sets = []
    for set_slug in warframe_prime_sets:
        part_slugs = await _build_part_slugs_with_qty(set_slug)
        prime_sets.append({
            'set_name': set_slug,
            'part_names': part_slugs,
        })

    # Early block detection: try first set orders quickly
    if prime_sets:
        probe = await market_api.get_item_orders(prime_sets[0]['set_name'])
        if market_api.last_status_orders == 403:
            await interaction.followup.send(
                "❌ warframe.market blockiert die Anfragen (HTTP 403). "
                "Versuche anderen User-Agent/IP oder warte etwas (v2 API)."
            )
            return

    # Calculate best flips (top 1, but compute more to be robust)
    try:
        results = await profit_calc.find_best_flips(prime_sets, top_n=5)
    except Exception as e:
        logger.exception(f"Error calculating flips: {e}")
        print(f"ERROR in primeflips: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ Fehler bei der Gewinnberechnung.")
        return

    if not results:
        if market_api.last_status_orders == 403 or market_api.last_status_items == 403:
            await interaction.followup.send(
                "❌ warframe.market blockiert die Anfragen (HTTP 403). "
                "Versuche einen anderen User-Agent (WFM_USER_AGENT in .env), VPN/andere IP oder warte ein paar Minuten."
            )
        else:
            await interaction.followup.send("ℹ️ Keine profitablen Flips gefunden.")
        return

    best = results[0]

    # Build response embed
    pretty_set_name = best['set_name'].replace('_', ' ').title()
    embed = discord.Embed(
        title="🔍 Beste Prime Warframe Set Flip",
        description=(
            "Top-Ergebnis basierend auf warframe.market"
            + (" • Fallback-Liste verwendet" if using_fallback else "")
        ),
        color=discord.Color.green()
    )
    embed.add_field(name="Set", value=pretty_set_name, inline=False)
    embed.add_field(name="Setpreis", value=f"{best['set_sell_price']}p")
    embed.add_field(name="Teilekosten", value=f"{best['parts_buy_cost']}p")
    embed.add_field(name="Gewinn", value=f"{best['profit']:+d}p ({best['profit_percentage']:+.1f}%)")

    parts_lines = "\n".join([
        (
            f"• {p['name'].replace('_', ' ').title()}"
            + (f" x{p.get('quantity', 1)}" if p.get('quantity', 1) > 1 else "")
            + f": {p['price']}p"
        )
        for p in best['part_details']
    ])
    embed.add_field(name="Teilepreise", value=parts_lines, inline=False)
    embed.set_footer(text="Daten: warframe.market • Plattform: PC")

    await interaction.followup.send(embed=embed)


@tree.command(name="weaponflips", description="Finde profitable Prime Waffen Set Flips")
async def weaponflips(interaction: discord.Interaction):
    """
    Vergleicht Prime Waffen Sets (Primary/Secondary/Melee) und gibt den besten Flip zurück.
    """
    # Restrict to allowed channel; reply ephemeral elsewhere
    if not _is_allowed_channel(interaction):
        await interaction.response.send_message(
            f"❌ Dieser Befehl ist nur im Warframe-Market Kanal erlaubt. {_allowed_channel_hint()}",
            ephemeral=True
        )
        return
    await interaction.response.defer(thinking=True)

    items = await market_api.get_all_items()
    using_fallback = False
    if not items:
        using_fallback = True
        weapon_prime_sets = [
            'akbolto_prime_set', 'akjagara_prime_set', 'aklex_prime_set', 'akstiletto_prime_set',
            'akvasto_prime_set', 'akzani_prime_set', 'ballistica_prime_set', 'boar_prime_set',
            'boltor_prime_set', 'braton_prime_set', 'burston_prime_set', 'cernos_prime_set',
            'dakra_prime_set', 'dual_cleavers_prime_set', 'euphona_prime_set', 'fang_prime_set',
            'galatine_prime_set', 'gram_prime_set', 'hikou_prime_set', 'kavasa_prime_set',
            'latron_prime_set', 'lex_prime_set', 'nami_skyla_prime_set', 'nikana_prime_set',
            'orthos_prime_set', 'pandero_prime_set', 'paris_prime_set', 'primed_chamber',
            'reaper_prime_set', 'rubico_prime_set', 'scindo_prime_set', 'sicarus_prime_set',
            'soma_prime_set', 'spira_prime_set', 'stradavar_prime_set', 'sybaris_prime_set',
            'tigris_prime_set', 'tipedo_prime_set', 'vectis_prime_set', 'vasto_prime_set',
            'volt_prime_set', 'zhuge_prime_set', 'zylok_prime_set'
        ]
    else:
        weapon_prime_sets = []
        for it in items:
            slug = it.get('urlName') or it.get('slug') or it.get('url_name', '')
            tags = it.get('tags') or []
            if not slug.endswith('_prime_set'):
                continue
            if isinstance(tags, list) and 'warframe' in tags:
                continue
            if isinstance(tags, list) and any(t in tags for t in ['primary', 'secondary', 'melee', 'archgun', 'archweapon']):
                weapon_prime_sets.append(slug)

    if not weapon_prime_sets:
        await interaction.followup.send("❌ Keine Prime Waffen Sets gefunden.")
        return

    weapon_prime_sets = weapon_prime_sets[:15]

    prime_sets = []
    for set_slug in weapon_prime_sets:
        part_slugs = await _build_part_slugs_with_qty(set_slug)
        prime_sets.append({
            'set_name': set_slug,
            'part_names': part_slugs,
        })

    if prime_sets:
        probe = await market_api.get_item_orders(prime_sets[0]['set_name'])
        if market_api.last_status_orders == 403:
            await interaction.followup.send(
                "❌ warframe.market blockiert die Anfragen (HTTP 403). "
                "Versuche anderen User-Agent/IP oder warte etwas (v2 API)."
            )
            return

    try:
        results = await profit_calc.find_best_flips(prime_sets, top_n=5)
    except Exception as e:
        logger.exception(f"Error calculating weapon flips: {e}")
        print(f"ERROR in weaponflips: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ Fehler bei der Gewinnberechnung.")
        return

    if not results:
        if market_api.last_status_orders == 403 or market_api.last_status_items == 403:
            await interaction.followup.send(
                "❌ warframe.market blockiert die Anfragen (HTTP 403). "
                "Versuche einen anderen User-Agent (WFM_USER_AGENT in .env), VPN/andere IP oder warte ein paar Minuten."
            )
        else:
            await interaction.followup.send("ℹ️ Keine profitablen Flips gefunden.")
        return

    best = results[0]

    pretty_set_name = best['set_name'].replace('_', ' ').title()
    embed = discord.Embed(
        title="🔍 Beste Prime Waffen Set Flip",
        description=(
            "Top-Ergebnis basierend auf warframe.market"
            + (" • Fallback-Liste verwendet" if using_fallback else "")
        ),
        color=discord.Color.gold()
    )
    embed.add_field(name="Set", value=pretty_set_name, inline=False)
    embed.add_field(name="Setpreis", value=f"{best['set_sell_price']}p")
    embed.add_field(name="Teilekosten", value=f"{best['parts_buy_cost']}p")
    embed.add_field(name="Gewinn", value=f"{best['profit']:+d}p ({best['profit_percentage']:+.1f}%)")

    parts_lines = "\n".join([
        (
            f"• {p['name'].replace('_', ' ').title()}"
            + (f" x{p.get('quantity', 1)}" if p.get('quantity', 1) > 1 else "")
            + f": {p['price']}p"
        )
        for p in best['part_details']
    ])
    embed.add_field(name="Teilepreise", value=parts_lines, inline=False)
    embed.set_footer(text="Daten: warframe.market • Plattform: PC")

    await interaction.followup.send(embed=embed)


def main():
    """Main function to run the bot"""
    if not DISCORD_TOKEN:
        logger.error("DISCORD_TOKEN not found. Please check your .env file.")
        print("Error: DISCORD_TOKEN not found. Please check your .env file.")
        return
    
    logger.info("Starting PrimeBroker bot...")
    print("Starting PrimeBroker bot...")
    async def _run():
        try:
            await client.start(DISCORD_TOKEN)
        finally:
            if market_api._session and not market_api._session.closed:
                await market_api._session.close()

    try:
        asyncio.run(_run())
    except KeyboardInterrupt:
        logger.info("PrimeBroker stopped via keyboard interrupt")


if __name__ == "__main__":
    main()