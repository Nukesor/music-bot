# Run the bot
run:
    uv run main.py

setup:
    uv sync

# Validate and display config (passwords masked)
check-config:
    uv run cli.py check-config

# Ping Navidrome to verify connectivity and auth
ping:
    uv run cli.py ping

# Search Navidrome for tracks
search query count="10":
    uv run cli.py search "{{query}}" --count {{count}}

# Download a song by ID to a local file
download song-id output="out.mp3":
    uv run cli.py download "{{song-id}}" --output "{{output}}"

# Search, pick a track interactively, upload to Telegram cache channel
upload query count="10":
    uv run cli.py upload "{{query}}" --count {{count}}

# Show cache database statistics
cache-stats:
    uv run cli.py cache-stats

lint:
    uv run ruff check ./src --output-format=full
    uv run ruff format ./src --diff
    taplo format --check

format:
    uv run ruff check --fix ./src
    uv run ruff format ./src
    taplo format
