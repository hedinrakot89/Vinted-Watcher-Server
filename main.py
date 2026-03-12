"""
Vinted Watcher Server — main entry point.
Runs the Telegram bot and watch engine concurrently.
"""

import asyncio
import logging
import sys

from config import BOT_TOKEN, ADMIN_CHAT_ID
from database import Database
from bot import create_bot_app
from engine import WatchEngine


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
        ]
    )
    # Quiet down noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


async def main():
    setup_logging()
    logger = logging.getLogger(__name__)

    if not BOT_TOKEN:
        logger.error("BOT_TOKEN not set! Set it as an environment variable.")
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("Vinted Watcher Server starting...")
    logger.info("=" * 60)

    db = Database()

    # Create Telegram bot
    app = create_bot_app()

    # Initialize the application (connects to Telegram)
    await app.initialize()
    await app.start()

    # Start polling for Telegram updates
    await app.updater.start_polling(drop_pending_updates=True)

    logger.info("Telegram bot started")

    # Start the watch engine
    engine = WatchEngine(bot=app.bot, db=db)

    # Notify admin
    if ADMIN_CHAT_ID:
        try:
            stats = db.get_stats()
            await app.bot.send_message(
                ADMIN_CHAT_ID,
                f"🟢 Vinted Watcher Server started!\n\n"
                f"Users: {stats['users']}\n"
                f"Active watches: {stats['watches']}\n"
                f"Items tracked: {stats['seen_items']}"
            )
        except Exception:
            pass

    logger.info("Watch engine starting...")

    try:
        await engine.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down...")
    finally:
        engine.stop()
        await app.updater.stop()
        await app.stop()
        await app.shutdown()
        logger.info("Server stopped.")


if __name__ == "__main__":
    asyncio.run(main())
