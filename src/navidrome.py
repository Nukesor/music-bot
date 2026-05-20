import hashlib
import logging
import secrets
from dataclasses import dataclass

import httpx

from src.config import NavidromeConfig

logger = logging.getLogger(__name__)

API_VERSION = "1.16.1"
CLIENT_NAME = "telegram-music-bot"


@dataclass
class Song:
    id: str
    title: str
    artist: str
    album: str
    duration: int
    cover_art: str | None
    suffix: str
    bit_rate: int
    size: int


class NavidromeClient:
    def __init__(self, config: NavidromeConfig) -> None:
        self._url = config.url
        self._user = config.user
        self._password = config.password
        self._max_bitrate = config.max_bitrate
        self._http = httpx.AsyncClient(timeout=60.0)

    def _auth_params(self) -> dict[str, str]:
        salt = secrets.token_hex(12)
        token = hashlib.md5((self._password + salt).encode()).hexdigest()
        return {
            "u": self._user,
            "t": token,
            "s": salt,
            "v": API_VERSION,
            "c": CLIENT_NAME,
            "f": "json",
        }

    async def search(self, query: str, count: int = 20) -> list[Song]:
        params = {
            **self._auth_params(),
            "query": query,
            "songCount": str(count),
            "artistCount": "0",
            "albumCount": "0",
        }
        resp = await self._http.get(f"{self._url}/rest/search3.view", params=params)
        resp.raise_for_status()
        data = resp.json()

        result = data.get("subsonic-response", {})
        if result.get("status") != "ok":
            return []

        songs_raw = result.get("searchResult3", {}).get("song", [])
        return [
            Song(
                id=s["id"],
                title=s.get("title", "Unknown"),
                artist=s.get("artist", "Unknown"),
                album=s.get("album", ""),
                duration=s.get("duration", 0),
                cover_art=s.get("coverArt"),
                suffix=s.get("suffix", ""),
                bit_rate=s.get("bitRate", 0),
                size=s.get("size", 0),
            )
            for s in songs_raw
        ]

    async def download_song(self, song_id: str) -> bytes:
        params = {
            **self._auth_params(),
            "id": song_id,
            "format": "mp3",
            "maxBitRate": str(self._max_bitrate),
        }
        async with self._http.stream(
            "GET", f"{self._url}/rest/stream.view", params=params, timeout=300.0
        ) as resp:
            resp.raise_for_status()
            if resp.headers.get("content-type", "").startswith("text/"):
                body = (await resp.aread()).decode(errors="replace")
                raise RuntimeError(f"Stream error for {song_id}: {body[:200]}")
            chunks = []
            async for chunk in resp.aiter_bytes():
                chunks.append(chunk)
            return b"".join(chunks)

    async def download_cover_art(
        self, cover_art_id: str, size: int = 300
    ) -> bytes | None:
        params = {**self._auth_params(), "id": cover_art_id, "size": str(size)}
        try:
            resp = await self._http.get(
                f"{self._url}/rest/getCoverArt.view", params=params
            )
            resp.raise_for_status()
            if resp.headers.get("content-type", "").startswith("image/"):
                return resp.content
        except Exception:
            logger.warning("Failed to fetch cover art for %s", cover_art_id)
        return None

    def cover_art_url(self, cover_art_id: str, size: int = 300) -> str:
        params = {**self._auth_params(), "id": cover_art_id, "size": str(size)}
        req = self._http.build_request(
            "GET", f"{self._url}/rest/getCoverArt.view", params=params
        )
        return str(req.url)

    async def close(self) -> None:
        await self._http.aclose()
