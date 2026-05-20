# Navidrome Music Bot

A Telegram bot, that allows inline-querying your navidrome instance for songs.
Songs are then live-transcoded, uploaded in a group for caching and returned in the inline query search.

This approach is a bit flawed, as inline queries might time out, if the download + transcode + upload takes too long, in which case you have to re-fire the inline query.

So: Running the bot on the same machine as your navidrome + having a beefy CPU and fast uplink is recommended.

It works good enough though and is better than sending Youtube links :D

It also has a simple security mechanism and only allows inline queries for a trusted set of users.

## Disclaimer

Code is in parts vibed, as I just couldn't be bothered :)
It's a convenience tool that I wrote for myself. No issues or PRs are accepted, but it's here in case anyone wants to use it or looks for inspiration.
