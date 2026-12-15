# KoA devlog feed

Fortnite Communities has no RSS feed, so this repo makes one for the Knights of Arturia announcements channel.

- Every hour, GitHub runs `build_feed.py`, reads the channel page and writes `docs/koa-devlog.xml`.
- GitHub Pages serves that file, and Bot of Legend (MEE6) checks it and posts new devlogs to #koa-devlog on the Mikey of Legend Discord.
- To force a check, open the Actions tab, pick "Build KoA devlog feed" and click "Run workflow".
- If it ever stops, look at the latest run in the Actions tab. The usual cause is Epic changing their page.
