from datetime import datetime
from pathlib import Path

from sqlalchemy import DateTime, Integer, String, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_PATH = Path.home() / ".local" / "share" / "music-bot" / "cache.db"


class Base(DeclarativeBase):
    pass


class AudioCacheRow(Base):
    __tablename__ = "audio_cache"

    song_id: Mapped[str] = mapped_column(String, primary_key=True)
    file_id: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str | None] = mapped_column(String)
    artist: Mapped[str | None] = mapped_column(String)
    duration: Mapped[int | None] = mapped_column(Integer)
    cached_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class MetadataRow(Base):
    __tablename__ = "metadata"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[str] = mapped_column(String, nullable=False)


class AudioCache:
    def __init__(self) -> None:
        self._engine = None
        self._session_factory = None

    async def init(self) -> None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._engine = create_async_engine(f"sqlite+aiosqlite:///{DB_PATH}")
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self._session_factory = sessionmaker(
            self._engine, class_=AsyncSession, expire_on_commit=False
        )

    def _session(self) -> AsyncSession:
        assert self._session_factory
        return self._session_factory()

    async def get_meta(self, key: str) -> str | None:
        async with self._session() as session:
            row = await session.get(MetadataRow, key)
            return row.value if row else None

    async def set_meta(self, key: str, value: str) -> None:
        async with self._session() as session:
            row = await session.get(MetadataRow, key)
            if row:
                row.value = value
            else:
                session.add(MetadataRow(key=key, value=value))
            await session.commit()

    async def get(self, song_id: str) -> str | None:
        async with self._session() as session:
            row = await session.get(AudioCacheRow, song_id)
            return row.file_id if row else None

    async def get_many(self, song_ids: list[str]) -> dict[str, str]:
        if not song_ids:
            return {}
        async with self._session() as session:
            result = await session.execute(
                select(AudioCacheRow.song_id, AudioCacheRow.file_id).where(
                    AudioCacheRow.song_id.in_(song_ids)
                )
            )
            return dict(result.all())

    async def put(
        self,
        song_id: str,
        file_id: str,
        title: str = "",
        artist: str = "",
        duration: int = 0,
    ) -> None:
        async with self._session() as session:
            row = await session.get(AudioCacheRow, song_id)
            if row:
                row.file_id = file_id
                row.title = title
                row.artist = artist
                row.duration = duration
            else:
                session.add(
                    AudioCacheRow(
                        song_id=song_id,
                        file_id=file_id,
                        title=title,
                        artist=artist,
                        duration=duration,
                    )
                )
            await session.commit()

    async def close(self) -> None:
        if self._engine:
            await self._engine.dispose()
