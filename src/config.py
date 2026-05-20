import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

CONFIG_PATH = Path.home() / ".config" / "music_bot.yml"

DEFAULT_CONFIG = {
    "telegram": {
        "bot_token": "",
        "cache_chat_id": "",
        "allowed_user_ids": [],
    },
    "navidrome": {
        "url": "",
        "user": "",
        "password": "",
        "max_bitrate": 320,
    },
}


@dataclass
class TelegramConfig:
    bot_token: str
    cache_chat_id: str | int
    allowed_user_ids: set[int]


@dataclass
class NavidromeConfig:
    url: str
    user: str
    password: str
    max_bitrate: int


@dataclass
class Config:
    telegram: TelegramConfig
    navidrome: NavidromeConfig


def load_config() -> Config:
    if not CONFIG_PATH.exists():
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_PATH, "w") as f:
            yaml.dump(DEFAULT_CONFIG, f, default_flow_style=False, sort_keys=False)
        print(f"Config created at {CONFIG_PATH} — fill in the values and restart.")
        sys.exit(1)

    with open(CONFIG_PATH) as f:
        raw = yaml.safe_load(f)

    tg = raw.get("telegram", {})
    nd = raw.get("navidrome", {})

    missing = []
    for key in ("bot_token", "cache_chat_id"):
        if not tg.get(key):
            missing.append(f"telegram.{key}")
    for key in ("url", "user", "password"):
        if not nd.get(key):
            missing.append(f"navidrome.{key}")

    if missing:
        print(f"Missing required config values in {CONFIG_PATH}: {', '.join(missing)}")
        sys.exit(1)

    return Config(
        telegram=TelegramConfig(
            bot_token=str(tg["bot_token"]),
            cache_chat_id=tg["cache_chat_id"],
            allowed_user_ids=set(int(uid) for uid in tg.get("allowed_user_ids", [])),
        ),
        navidrome=NavidromeConfig(
            url=str(nd["url"]).rstrip("/"),
            user=str(nd["user"]),
            password=str(nd["password"]),
            max_bitrate=int(nd.get("max_bitrate", 320)),
        ),
    )
