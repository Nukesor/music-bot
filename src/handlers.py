import asyncio
import io
import logging

from telegram import Bot, InlineQueryResultCachedAudio, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from src.cache import AudioCache
from src.navidrome import NavidromeClient, Song

logger = logging.getLogger(__name__)

MIN_QUERY_LENGTH = 2
MAX_RESULTS = 5


async def _cache_song(
    bot: Bot,
    navidrome: NavidromeClient,
    cache: AudioCache,
    cache_chat_id: str | int,
    song: Song,
) -> str | None:
    """Download and cache a song.
    - downloads a song from Navidrome
    - uploads to Telegram cache group
    - caches file_id

    Returns file_id or None.
    """
    label = f"{song.artist} - {song.title}"
    try:
        audio_data = await navidrome.download_song(song.id)
        logger.info("Downloaded: %s (%.1f MB)", label, len(audio_data) / 1_000_000)
    except Exception:
        logger.exception("Failed to download %s", label)
        return None

    thumbnail = None
    if song.cover_art:
        cover_data = await navidrome.download_cover_art(song.cover_art)
        if cover_data:
            thumbnail = io.BytesIO(cover_data)

    logger.info("Uploading: %s", label)
    try:
        msg = await bot.send_audio(
            chat_id=cache_chat_id,
            audio=io.BytesIO(audio_data),
            filename=f"{song.artist} - {song.title}.mp3",
            title=song.title,
            performer=song.artist,
            duration=song.duration or None,
            thumbnail=thumbnail,
        )
    except Exception:
        logger.exception("Failed to upload %s", label)
        return None

    file_id = msg.audio.file_id
    await cache.put(
        song_id=song.id,
        file_id=file_id,
        title=song.title,
        artist=song.artist,
        duration=song.duration,
    )
    return file_id


def build_handlers(
    navidrome: NavidromeClient, cache: AudioCache, allowed_user_ids: set[int]
):
    async def inline_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.inline_query
        if not query:
            return

        if allowed_user_ids and query.from_user.id not in allowed_user_ids:
            await query.answer([], cache_time=5)
            return

        text = (query.query or "").strip()
        if len(text) < MIN_QUERY_LENGTH:
            await query.answer([], cache_time=5)
            return

        logger.info("Search: %r", text)

        try:
            songs = await navidrome.search(text, count=MAX_RESULTS)
        except Exception:
            logger.exception("Navidrome search failed")
            await query.answer([], cache_time=5)
            return

        if not songs:
            await query.answer([], cache_time=5)
            return

        # Check which songs are already cached
        cached = await cache.get_many([s.id for s in songs])
        uncached = [s for s in songs if s.id not in cached]

        # Pre-cache all uncached songs in parallel
        if uncached:
            logger.info("Pre-caching %d tracks...", len(uncached))
            cache_chat_id = context.bot_data["cache_chat_id"]
            tasks = [
                _cache_song(context.bot, navidrome, cache, cache_chat_id, song)
                for song in uncached
            ]
            results = await asyncio.gather(*tasks)
            for song, file_id in zip(uncached, results):
                if file_id:
                    cached[song.id] = file_id

        # Build results — only include songs that have a file_id
        results = []
        for song in songs:
            file_id = cached.get(song.id)
            if file_id:
                results.append(
                    InlineQueryResultCachedAudio(
                        id=song.id,
                        audio_file_id=file_id,
                    )
                )

        try:
            await query.answer(results, cache_time=300, is_personal=False)
        except BadRequest as e:
            if "too old" in str(e) or "query id is invalid" in str(e).lower():
                logger.debug("Inline query expired, ignoring: %s", e)
            else:
                raise

    async def chosen_result(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        result = update.chosen_inline_result
        if not result:
            return
        logger.info("Selected: %s", result.result_id)

    return inline_query, chosen_result
