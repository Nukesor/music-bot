import logging

from telegram.ext import ApplicationBuilder, ChosenInlineResultHandler, InlineQueryHandler

from src.cache import AudioCache
from src.config import load_config
from src.handlers import build_handlers
from src.navidrome import NavidromeClient

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


def main() -> None:
    config = load_config()

    navidrome = NavidromeClient(config.navidrome)
    cache = AudioCache()

    app = ApplicationBuilder().token(config.telegram.bot_token).build()

    app.bot_data["cache_chat_id"] = config.telegram.cache_chat_id

    inline_query_handler, chosen_result_handler = build_handlers(
        navidrome, cache, config.telegram.allowed_user_ids
    )
    app.add_handler(InlineQueryHandler(inline_query_handler))
    app.add_handler(ChosenInlineResultHandler(chosen_result_handler))

    async def post_init(application) -> None:
        await cache.init()
        logger.info("Bot started — cache initialized")

    async def post_shutdown(application) -> None:
        await cache.close()
        await navidrome.close()
        logger.info("Bot shut down — resources cleaned up")

    app.post_init = post_init
    app.post_shutdown = post_shutdown

    logger.info("Starting bot...")
    app.run_polling()


if __name__ == "__main__":
    main()
