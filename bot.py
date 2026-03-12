"""
Telegram Bot — command handlers for Vinted Watcher Server.
Multi-user: each person controls their own watches via chat commands.
"""

import logging
import re
from urllib.parse import urlparse, parse_qs
from telegram import Update, BotCommand
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters
)

from config import (
    BOT_TOKEN, VINTED_BASE_URL, CURRENCY,
    MAX_WATCHES_PER_USER, MAX_PRICE_DEFAULT, ADMIN_CHAT_ID
)
from database import Database

logger = logging.getLogger(__name__)
db = Database()

# Conversation states
WAITING_PRICE = 1


# ── Helpers ──

def parse_vinted_url(url: str) -> dict:
    """Extract search parameters from a Vinted URL."""
    parsed = urlparse(url)
    params = parse_qs(parsed.query)

    search_text = params.get("search_text", [""])[0]
    catalog_ids = [int(x) for x in params.get("catalog[]", [])]
    brand_ids = [int(x) for x in params.get("brand_ids[]", [])]
    order = params.get("order", ["newest_first"])[0]

    # Try to extract price
    price_to = None
    if "price_to" in params:
        try:
            price_to = float(params["price_to"][0])
        except (ValueError, IndexError):
            pass

    return {
        "search_text": search_text,
        "catalog_ids": catalog_ids,
        "brand_ids": brand_ids,
        "order": order,
        "price_to": price_to,
        "url": url,
    }


def format_watch_list(watches: list) -> str:
    """Format user's watches as a readable list."""
    if not watches:
        return "You have no active watches.\n\nUse /watch to add one!"

    lines = ["Your active watches:\n"]
    for i, w in enumerate(watches, 1):
        lines.append(
            f"{i}. {w['name']}\n"
            f"   Search: {w['search_text']}\n"
            f"   Max price: {CURRENCY}{w['max_price']:.0f}\n"
            f"   ID: #{w['id']}"
        )
    lines.append(f"\nTo remove: /remove <ID number>")
    return "\n".join(lines)


# ── Command Handlers ──

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start — welcome new users."""
    user = update.effective_user
    chat_id = update.effective_chat.id

    db.ensure_user(chat_id, user.username or "", user.first_name or "")

    await update.message.reply_text(
        f"Welcome to Vinted Watcher, {user.first_name}!\n\n"
        f"I monitor vinted.co.uk and notify you when good deals appear.\n\n"
        f"How to use:\n"
        f"1. /watch <search> <max price> — add a watch\n"
        f"   Example: /watch prada women 65\n\n"
        f"2. Or paste a Vinted search URL and I'll set it up\n\n"
        f"3. /list — see your active watches\n"
        f"4. /remove <id> — remove a watch\n"
        f"5. /help — all commands\n\n"
        f"Let's go! Add your first watch."
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help."""
    await update.message.reply_text(
        "Vinted Watcher Commands:\n\n"
        "/watch <search> <max_price>\n"
        "  Add a new watch\n"
        "  Example: /watch prada women 65\n"
        "  Example: /watch gucci bag 40\n\n"
        "/url\n"
        "  Paste a Vinted search URL to create a watch\n\n"
        "/list\n"
        "  Show your active watches\n\n"
        "/remove <id>\n"
        "  Remove a watch by its ID\n\n"
        "/pause <id>\n"
        "  Pause a watch (keep it, stop notifications)\n\n"
        "/stats\n"
        "  Show your statistics\n\n"
        "Or just paste a Vinted URL and I'll handle it!"
    )


async def cmd_watch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /watch <search_text> <max_price>."""
    chat_id = update.effective_chat.id
    user = update.effective_user
    db.ensure_user(chat_id, user.username or "", user.first_name or "")

    # Check limit
    count = db.get_watch_count(chat_id)
    if count >= MAX_WATCHES_PER_USER:
        await update.message.reply_text(
            f"You've reached the limit of {MAX_WATCHES_PER_USER} watches.\n"
            f"Remove one with /remove <id> first."
        )
        return

    args = context.args
    if not args or len(args) < 2:
        await update.message.reply_text(
            "Usage: /watch <search text> <max price>\n\n"
            "Examples:\n"
            "  /watch prada women 65\n"
            "  /watch gucci bag 40\n"
            "  /watch nike air max 30\n\n"
            "The last number is always the max price in GBP."
        )
        return

    # Last arg is price, rest is search text
    try:
        max_price = float(args[-1])
        search_text = " ".join(args[:-1])
    except ValueError:
        # Maybe no price given, use default
        search_text = " ".join(args)
        max_price = MAX_PRICE_DEFAULT

    if not search_text:
        await update.message.reply_text("Please provide a search text.")
        return

    name = search_text.title()

    watch_id = db.add_watch(
        chat_id=chat_id,
        name=name,
        search_text=search_text,
        max_price=max_price,
    )

    await update.message.reply_text(
        f"Watch added! #{watch_id}\n\n"
        f"Search: {search_text}\n"
        f"Max price: {CURRENCY}{max_price:.0f}\n\n"
        f"I'll notify you when deals appear.\n"
        f"Use /list to see all your watches."
    )


async def cmd_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /list — show user's watches."""
    chat_id = update.effective_chat.id
    watches = db.get_user_watches(chat_id)
    await update.message.reply_text(format_watch_list(watches))


async def cmd_remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /remove <watch_id>."""
    chat_id = update.effective_chat.id
    args = context.args

    if not args:
        watches = db.get_user_watches(chat_id)
        if not watches:
            await update.message.reply_text("You have no watches to remove.")
            return
        text = format_watch_list(watches)
        text += "\n\nSend /remove <ID> to remove one."
        await update.message.reply_text(text)
        return

    try:
        watch_id = int(args[0].lstrip('#'))
    except ValueError:
        await update.message.reply_text("Please provide a valid watch ID number.")
        return

    if db.remove_watch(chat_id, watch_id):
        await update.message.reply_text(f"Watch #{watch_id} removed.")
    else:
        await update.message.reply_text(
            f"Watch #{watch_id} not found. Use /list to see your watches."
        )


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stats."""
    chat_id = update.effective_chat.id
    watches = db.get_user_watches(chat_id)
    seen = db.get_seen_count(chat_id)

    await update.message.reply_text(
        f"Your stats:\n"
        f"  Active watches: {len(watches)}\n"
        f"  Items seen: {seen}\n"
    )


async def cmd_admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /adminstats — admin only."""
    chat_id = update.effective_chat.id
    if ADMIN_CHAT_ID and chat_id != ADMIN_CHAT_ID:
        return

    stats = db.get_stats()
    await update.message.reply_text(
        f"Server stats:\n"
        f"  Total users: {stats['users']}\n"
        f"  Active watches: {stats['watches']}\n"
        f"  Items tracked: {stats['seen_items']}\n"
    )


async def handle_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pasted Vinted URLs."""
    text = update.message.text.strip()
    chat_id = update.effective_chat.id
    user = update.effective_user
    db.ensure_user(chat_id, user.username or "", user.first_name or "")

    # Check if it's a Vinted URL
    if "vinted." not in text.lower():
        return  # Not a Vinted URL, ignore

    # Check limit
    count = db.get_watch_count(chat_id)
    if count >= MAX_WATCHES_PER_USER:
        await update.message.reply_text(
            f"You've reached the limit of {MAX_WATCHES_PER_USER} watches.\n"
            f"Remove one with /remove <id> first."
        )
        return

    try:
        parsed = parse_vinted_url(text)
    except Exception as e:
        await update.message.reply_text(
            "Couldn't parse that URL. Try /watch <search> <price> instead."
        )
        return

    search_text = parsed["search_text"]
    if not search_text:
        await update.message.reply_text(
            "Couldn't find a search term in that URL.\n"
            "Try /watch <search> <price> instead."
        )
        return

    max_price = parsed.get("price_to") or MAX_PRICE_DEFAULT
    name = search_text.replace("+", " ").replace("%20", " ").title()

    # Store the URL context for price confirmation
    context.user_data['pending_watch'] = {
        'name': name,
        'search_text': search_text,
        'max_price': max_price,
        'catalog_ids': parsed.get('catalog_ids', []),
        'brand_ids': parsed.get('brand_ids', []),
        'vinted_url': text,
    }

    if parsed.get("price_to"):
        # URL had a price, confirm it
        watch_id = db.add_watch(
            chat_id=chat_id,
            name=name,
            search_text=search_text,
            max_price=max_price,
            catalog_ids=parsed.get('catalog_ids', []),
            brand_ids=parsed.get('brand_ids', []),
            vinted_url=text,
        )
        await update.message.reply_text(
            f"Watch added from URL! #{watch_id}\n\n"
            f"Search: {search_text}\n"
            f"Max price: {CURRENCY}{max_price:.0f}\n\n"
            f"Notifications coming soon!"
        )
    else:
        # No price in URL, ask
        await update.message.reply_text(
            f"Got it! Search: {name}\n\n"
            f"What's the maximum price in GBP?\n"
            f"(just send a number, e.g. 65)"
        )
        return WAITING_PRICE


async def handle_price_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle price reply after URL paste."""
    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    pending = context.user_data.get('pending_watch')
    if not pending:
        return ConversationHandler.END

    try:
        max_price = float(text.replace('£', '').replace(',', '').strip())
    except ValueError:
        await update.message.reply_text("Please send a number (e.g. 65)")
        return WAITING_PRICE

    watch_id = db.add_watch(
        chat_id=chat_id,
        name=pending['name'],
        search_text=pending['search_text'],
        max_price=max_price,
        catalog_ids=pending.get('catalog_ids', []),
        brand_ids=pending.get('brand_ids', []),
        vinted_url=pending.get('vinted_url', ''),
    )

    del context.user_data['pending_watch']

    await update.message.reply_text(
        f"Watch added! #{watch_id}\n\n"
        f"Search: {pending['search_text']}\n"
        f"Max price: {CURRENCY}{max_price:.0f}\n\n"
        f"Notifications coming soon!"
    )
    return ConversationHandler.END


async def post_init(application: Application):
    """Set bot commands menu after startup."""
    commands = [
        BotCommand("start", "Welcome & instructions"),
        BotCommand("watch", "Add a watch: /watch <search> <max_price>"),
        BotCommand("list", "Show your active watches"),
        BotCommand("remove", "Remove a watch: /remove <id>"),
        BotCommand("stats", "Your statistics"),
        BotCommand("help", "All commands"),
    ]
    await application.bot.set_my_commands(commands)
    logger.info("Bot commands menu set")


def create_bot_app() -> Application:
    """Create and configure the Telegram bot application."""
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    # Command handlers
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("watch", cmd_watch))
    app.add_handler(CommandHandler("list", cmd_list))
    app.add_handler(CommandHandler("remove", cmd_remove))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("adminstats", cmd_admin_stats))

    # URL handler — catches Vinted URLs pasted into chat
    app.add_handler(MessageHandler(
        filters.TEXT & filters.Regex(r'https?://.*vinted\.'),
        handle_url
    ))

    logger.info("Telegram bot configured")
    return app
