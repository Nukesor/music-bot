import asyncio

import typer

from src.cache import AudioCache
from src.config import load_config
from src.navidrome import NavidromeClient

app = typer.Typer(help="Music bot debug & testing CLI")


def _run(coro):
    return asyncio.run(coro)


@app.command()
def check_config():
    """Validate and display the current configuration (passwords masked)."""
    config = load_config()
    typer.echo(f"Telegram bot token: {config.telegram.bot_token[:8]}...")
    typer.echo(f"Cache chat ID:      {config.telegram.cache_chat_id}")
    typer.echo(f"Navidrome URL:      {config.navidrome.url}")
    typer.echo(f"Navidrome user:     {config.navidrome.user}")
    typer.echo(f"Navidrome password: {'*' * len(config.navidrome.password)}")
    typer.echo(f"Max bitrate:        {config.navidrome.max_bitrate} kbps")


@app.command()
def search(query: str, count: int = 5):
    """Search Navidrome for tracks."""
    config = load_config()
    client = NavidromeClient(config.navidrome)

    async def _search():
        try:
            songs = await client.search(query, count=count)
            if not songs:
                typer.echo("No results found.")
                return
            for i, s in enumerate(songs, 1):
                duration = f"{s.duration // 60}:{s.duration % 60:02d}" if s.duration else "?"
                typer.echo(
                    f"  {i}. {s.artist} - {s.title}\n"
                    f"     Album: {s.album} | Duration: {duration} | "
                    f"Format: {s.suffix} {s.bit_rate}kbps | ID: {s.id}"
                )
        finally:
            await client.close()

    _run(_search())


@app.command()
def download(song_id: str, output: str = "out.mp3"):
    """Download a song from Navidrome as MP3 and save to a file."""
    config = load_config()
    client = NavidromeClient(config.navidrome)

    async def _download():
        try:
            typer.echo(f"Downloading {song_id}...")
            data = await client.download_song(song_id)
            with open(output, "wb") as f:
                f.write(data)
            typer.echo(f"Saved {len(data)} bytes to {output}")
            if data[:3] == b"ID3" or data[:2] == b"\xff\xfb":
                typer.echo("Validated: MP3 header detected")
            else:
                typer.echo(f"Warning: unexpected header bytes: {data[:4].hex()}")
        finally:
            await client.close()

    _run(_download())


@app.command()
def cache_stats():
    """Show cache database statistics."""
    cache = AudioCache()

    async def _stats():
        from sqlalchemy import select, func
        from src.cache import AudioCacheRow

        await cache.init()
        try:
            async with cache._session() as session:
                result = await session.execute(select(func.count()).select_from(AudioCacheRow))
                count = result.scalar()
            typer.echo(f"Cached tracks: {count}")

            async with cache._session() as session:
                result = await session.execute(
                    select(AudioCacheRow)
                    .order_by(AudioCacheRow.cached_at.desc())
                    .limit(10)
                )
                rows = result.scalars().all()
            if rows:
                typer.echo("\nRecent entries:")
                for row in rows:
                    typer.echo(f"  {row.artist} - {row.title} (id={row.song_id}, cached={row.cached_at})")
        finally:
            await cache.close()

    _run(_stats())


@app.command()
def ping():
    """Ping the Navidrome server with an empty search to verify connectivity and auth."""
    config = load_config()
    client = NavidromeClient(config.navidrome)

    async def _ping():
        try:
            songs = await client.search("test", count=1)
            typer.echo(f"OK — server responded, got {len(songs)} result(s)")
        except Exception as e:
            typer.echo(f"FAILED — {e}", err=True)
            raise typer.Exit(1)
        finally:
            await client.close()

    _run(_ping())


@app.command()
def upload(query: str, count: int = 5):
    """Search for a track, pick one interactively, download and upload it to the Telegram cache channel."""
    config = load_config()
    client = NavidromeClient(config.navidrome)
    cache = AudioCache()

    async def _upload():
        import io

        from telegram import Bot

        await cache.init()
        try:
            songs = await client.search(query, count=count)
            if not songs:
                typer.echo("No results found.")
                return

            for i, s in enumerate(songs, 1):
                duration = f"{s.duration // 60}:{s.duration % 60:02d}" if s.duration else "?"
                typer.echo(f"  {i}. {s.artist} - {s.title}  [{s.album}] ({duration})")

            raw = typer.prompt("Pick a track number (0 to cancel)")
            choice = int(raw)
            if choice < 1 or choice > len(songs):
                typer.echo("Cancelled.")
                return

            song = songs[choice - 1]

            existing = await cache.get(song.id)
            if existing:
                typer.echo(f"Already cached with file_id: {existing}")
                return

            typer.echo(f"Downloading {song.artist} - {song.title}...")
            data = await client.download_song(song.id)
            typer.echo(f"Downloaded {len(data)} bytes")

            thumbnail = None
            if song.cover_art:
                typer.echo("Fetching cover art...")
                cover_data = await client.download_cover_art(song.cover_art)
                if cover_data:
                    thumbnail = io.BytesIO(cover_data)

            typer.echo("Uploading to Telegram cache channel...")
            bot = Bot(token=config.telegram.bot_token)
            async with bot:
                msg = await bot.send_audio(
                    chat_id=config.telegram.cache_chat_id,
                    audio=io.BytesIO(data),
                    filename=f"{song.artist} - {song.title}.mp3",
                    title=song.title,
                    performer=song.artist,
                    duration=song.duration or None,
                    thumbnail=thumbnail,
                )
            file_id = msg.audio.file_id
            typer.echo(f"Uploaded — file_id: {file_id}")

            await cache.put(
                song_id=song.id,
                file_id=file_id,
                title=song.title,
                artist=song.artist,
                duration=song.duration,
            )
            typer.echo("Cached successfully.")
        finally:
            await cache.close()
            await client.close()

    _run(_upload())


if __name__ == "__main__":
    app()
