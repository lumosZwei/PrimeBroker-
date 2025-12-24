# PrimeBroker

PrimeBroker is a lightweight Discord bot written in Python that helps Warframe players discover profitable Platinum flips using live data from warframe.market. The bot is designed to run 24/7 on a Raspberry Pi and focuses on Prime Warframe sets and their individual parts.

## Features

- 🏓 **Ping Command**: Check bot responsiveness and latency
- 💰 **Prime Flips**: Compare Prime set prices with individual part prices to find profitable flips
- 🎯 **Ingame-Only Part Costs**: Parts (Teilekosten) use only sellers who are currently ingame on warframe.market
- 🔌 **Modular Design**: Separate modules for market API calls and profit calculations
- 🍇 **Raspberry Pi Optimized**: Lightweight and efficient for 24/7 operation

## Prerequisites

- Python 3.8 or higher
- Discord Bot Token ([Get one here](https://discord.com/developers/applications))
- Internet connection for warframe.market API access

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/lumosZwei/PrimeBroker-.git
cd PrimeBroker-
```

### 2. Set Up Python Virtual Environment (Recommended)

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the example environment file and add your Discord bot token:

```bash
cp .env.example .env
```

Edit `.env` and replace `your_discord_bot_token_here` with your actual Discord bot token.

### 5. Invite Bot to Your Server

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications)
2. Select your application
3. Go to OAuth2 → URL Generator
4. Select scopes: `bot`, `applications.commands`
5. Select bot permissions: `Send Messages`, `Use Slash Commands`
6. Copy and visit the generated URL to invite the bot

## Usage

### Running the Bot

```bash
python bot.py
```

The bot will start and sync slash commands with Discord. You should see:
```
Starting PrimeBroker bot...
Bot is ready! Logged in as YourBotName (ID: ...)
Connected to X guild(s)
------
```

### Privileged Gateway Intents

If you see `discord.errors.PrivilegedIntentsRequired`, your bot is requesting privileged intents that aren’t enabled in the Developer Portal.

- For slash-commands only, you do NOT need `Message Content` intent. The project disables it in `bot.py` to avoid the error.
- If you want to enable it (e.g., for reading regular messages), go to your app’s page → Bot → Privileged Gateway Intents → enable **MESSAGE CONTENT INTENT**, then restart the bot.

> Note: Presence/Members intents are also privileged; only enable what you need.

### Available Commands

- `/ping` - Check if the bot is responsive and view latency
- `/primeflips` - Find profitable Prime Warframe set flips (warframe.market v2)
- `/weaponflips` - Find profitable Prime weapon set flips (Primary/Secondary/Melee; warframe.market v2)

### Restrict Bot to a Specific Channel

If you want the bot to only respond in one channel (e.g., `warframe-market💸`), set one of these environment variables:

- `ALLOWED_CHANNEL_ID`: The numeric channel ID (preferred). Example: `123456789012345678`
- `ALLOWED_CHANNEL_NAME`: The channel name (fallback). Example: `warframe-market💸`

How to get a channel ID:

1. In Discord, enable Developer Mode (User Settings → Advanced → Developer Mode).
2. Right-click the target channel → Copy Channel ID.
3. Put the value into `.env` as `ALLOWED_CHANNEL_ID`.

Behavior:

- In other channels, the bot will send an ephemeral message only visible to the user, asking to use the allowed channel.
- In the allowed channel, commands run normally and post results there.

## Project Structure

```
PrimeBroker-/
├── bot.py                  # Main bot file with Discord commands
├── market_api.py           # Warframe.market API client
├── profit_calculator.py    # Profit calculation logic
├── requirements.txt        # Python dependencies
├── .env.example           # Environment variables template
├── .gitignore            # Git ignore rules
└── README.md             # This file
```

## Module Documentation

### bot.py
Main Discord bot application with slash commands:
- Handles Discord client initialization
- Defines `/ping` and `/primeflips` commands
- Integrates market API and profit calculator

### market_api.py
Warframe Market API client module:
- `WarframeMarketAPI`: Main API client class
- `get_item_orders()`: Fetch buy/sell orders for items
- `get_all_items()`: Retrieve list of all tradeable items
- `get_lowest_sell_price(orders, allowed_statuses=None)`: Extract lowest sell price (optionally filtered by user status like `{"ingame"}`)
- `get_highest_sell_price(orders, allowed_statuses=None)`: Extract highest sell price (optionally filtered)
- `get_highest_buy_price(orders, allowed_statuses=None)`: Extract highest buy price (optionally filtered)

### profit_calculator.py
Profit calculation module:
- `ProfitCalculator`: Main calculator class
- `calculate_set_flip_profit()`: Calculate profit for a specific Prime set
- `find_best_flips()`: Find top profitable flips from a list
- `format_profit_result()`: Format profit data for display

#### Notes on Online/Ingame Filtering
- For part costs (Teilekosten), only sell orders from users with status `ingame` are considered. This better reflects realistic, quickly actionable purchase opportunities.
- Set sell price currently uses the overall highest sell offer (unfiltered). If you want this filtered to `ingame` as well, it can be added easily.

## Development Roadmap

- [x] Basic bot structure with slash commands
- [x] Warframe.market API integration
- [x] Profit calculation module
- [ ] Complete `/primeflips` implementation
- [ ] Add Prime set database/configuration
- [ ] Implement caching for API responses
- [ ] Add filtering options (min profit, specific frames)
- [ ] Error handling and logging improvements

## Running on Raspberry Pi

### System Requirements
- Raspberry Pi 3B+ or newer
- Raspberry Pi OS (32-bit or 64-bit)
- At least 512MB free RAM

### Setup Tips
1. Use `tmux` or `screen` to keep the bot running after SSH disconnect
2. Create a systemd service for auto-start on boot
3. Monitor resource usage with `htop`

### Example systemd Service

Create `/etc/systemd/system/primebroker.service`:

```ini
[Unit]
Description=PrimeBroker Discord Bot
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/PrimeBroker-
Environment="PATH=/home/pi/PrimeBroker-/venv/bin"
ExecStart=/home/pi/PrimeBroker-/venv/bin/python bot.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable primebroker
sudo systemctl start primebroker
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is open source and available under the MIT License.

## Acknowledgments

- Data provided by [warframe.market](https://warframe.market/)
- Built with [discord.py](https://github.com/Rapptz/discord.py)
