# Vinted Watcher Server

Multi-user Telegram bot that monitors [vinted.co.uk](https://www.vinted.co.uk) for deals and sends notifications.

## Features

- **Multi-user** — share the bot link, anyone can use it
- **Multiple watches per user** — track different searches simultaneously
- **Telegram commands** — `/watch`, `/list`, `/remove`, `/stats`
- **URL support** — paste a Vinted search URL to create a watch
- **Smart filtering** — blacklist words, brand matching, price limits
- **Photo notifications** — deal alerts include item photos
- **Natural timing** — Gaussian jitter to avoid detection
- **SQLite storage** — lightweight, no external database needed
- **Docker deployment** — one command to deploy

## Quick Start

### 1. Get a Telegram Bot Token

Message [@BotFather](https://t.me/BotFather) on Telegram:
- Send `/newbot`
- Choose a name and username
- Copy the token

### 2. Deploy with Docker

```bash
git clone https://github.com/hedinrakot89/Vinted-Watcher-Server.git
cd Vinted-Watcher-Server
cp .env.example .env
# Edit .env and set your BOT_TOKEN
docker compose up -d
```

### 3. Use the Bot

Open your bot in Telegram and send:
- `/start` — get started
- `/watch prada women 65` — watch Prada Women items under £65
- `/list` — see your watches
- `/remove 1` — remove watch #1

Or paste a Vinted search URL directly into the chat.

## Deploy to VPS (Hetzner/DigitalOcean)

```bash
# On a fresh Ubuntu server:
apt update && apt install -y docker.io docker-compose-v2
git clone https://github.com/hedinrakot89/Vinted-Watcher-Server.git
cd Vinted-Watcher-Server
cp .env.example .env
nano .env  # set BOT_TOKEN
docker compose up -d

# Check logs:
docker compose logs -f
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `BOT_TOKEN` | Yes | — | Telegram bot token |
| `ADMIN_CHAT_ID` | No | 0 | Admin's Telegram chat_id |
| `VINTED_BASE_URL` | No | https://www.vinted.co.uk | Vinted country URL |
| `CURRENCY` | No | £ | Currency symbol |
| `MIN_INTERVAL` | No | 90 | Min scan interval (sec) |
| `MAX_INTERVAL` | No | 180 | Max scan interval (sec) |
| `MAX_WATCHES_PER_USER` | No | 10 | Watch limit per user |

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message & instructions |
| `/watch <search> <price>` | Add a new watch |
| `/list` | Show your active watches |
| `/remove <id>` | Remove a watch |
| `/stats` | Your statistics |
| `/help` | All commands |

## License

MIT
