"""Turns the Knights of Arturia announcements channel on Fortnite Communities
into an RSS feed at docs/koa-devlog.xml, so Bot of Legend (MEE6) can post new
devlogs to Discord. Runs every hour from .github/workflows/feed.yml."""
import http.cookiejar
import json
import re
import urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

CHANNEL_URL = "https://communities.epicgames.com/channel/hFBo/announcements"
SITE = "https://communities.epicgames.com"
OUT = Path("docs/koa-devlog.xml")
CHECKED = Path("docs/last-checked.txt")


def fetch(url):
    # Epic sets a cookie on the first visit and redirects, so keep cookies.
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    opener.addheaders = [
        ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
        ("Accept", "text/html,application/xhtml+xml"),
        ("Accept-Language", "en-US,en;q=0.9"),
    ]
    with opener.open(url, timeout=30) as r:
        return r.read().decode("utf-8")


def decode_stream(html):
    """The page keeps its data in a React Router 'turbo-stream' blob."""
    chunks = re.findall(r'streamController\.enqueue\(("(?:[^"\\]|\\.)*")\)', html)
    if not chunks:
        raise SystemExit("Could not find the page data. Epic may have changed the page.")
    text = "".join(json.loads(c) for c in chunks)
    first = next(line for line in text.split("\n") if line.strip())
    values = json.loads(first)
    memo = {}

    def hydrate(i):
        if not isinstance(i, int):
            return i
        if i < 0:
            return None
        if i in memo:
            return memo[i]
        v = values[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and len(v[0]) == 1:
                out = {"__tag": v[0], "v": v[1:]}
                memo[i] = out
                return out
            out = []
            memo[i] = out
            out.extend(hydrate(x) for x in v)
            return out
        if isinstance(v, dict):
            out = {}
            memo[i] = out
            for k, idx in v.items():
                key = values[int(k[1:])] if k.startswith("_") else k
                out[key] = hydrate(idx)
            return out
        memo[i] = v
        return v

    return hydrate(0)


def find_posts(root):
    posts, seen, stack = {}, set(), [root]
    while stack:
        o = stack.pop()
        if id(o) in seen or not isinstance(o, (dict, list)):
            continue
        seen.add(id(o))
        if isinstance(o, dict):
            if o.get("hashId") and o.get("title") and o.get("slug") and not o.get("deleted"):
                posts[o["hashId"]] = o
            stack.extend(o.values())
        else:
            stack.extend(o)
    return list(posts.values())


def as_date(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return datetime.now(timezone.utc)


def build():
    posts = find_posts(decode_stream(fetch(CHANNEL_URL)))
    posts.sort(key=lambda p: as_date(p.get("publishedAt") or p.get("createdAt")), reverse=True)
    items = []
    for p in posts[:20]:
        link = f"{SITE}/thread/{p['slug']}/{p['hashId']}/"
        when = as_date(p.get("publishedAt") or p.get("createdAt"))
        items.append(
            "    <item>\n"
            f"      <title>{escape(p['title'])}</title>\n"
            f"      <link>{escape(link)}</link>\n"
            f"      <guid isPermaLink=\"false\">{escape(p['hashId'])}</guid>\n"
            f"      <pubDate>{format_datetime(when)}</pubDate>\n"
            f"      <description>{escape(p.get('excerpt') or '')}</description>\n"
            "    </item>")
    newest = format_datetime(as_date(posts[0].get("publishedAt"))) if posts else ""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0">\n  <channel>\n'
        "    <title>Knights of Arturia Devlogs</title>\n"
        f"    <link>{CHANNEL_URL}</link>\n"
        "    <description>Devlogs for Knights of Arturia by Mikey of Legend, from Fortnite Communities.</description>\n"
        "    <language>en</language>\n"
        f"    <lastBuildDate>{newest}</lastBuildDate>\n"
        + "\n".join(items) + "\n  </channel>\n</rss>\n")
    OUT.parent.mkdir(exist_ok=True)
    old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    if xml != old:
        OUT.write_text(xml, encoding="utf-8")
        print(f"Feed updated with {len(items)} posts.")
    else:
        print(f"No new posts ({len(items)} in feed).")
    # A small weekly heartbeat, so GitHub doesn't pause the hourly job
    # during long gaps between devlogs.
    now = datetime.now(timezone.utc)
    last = CHECKED.read_text().strip() if CHECKED.exists() else ""
    if not last or now - as_date(last) > timedelta(days=7):
        CHECKED.write_text(now.isoformat(timespec="seconds") + "\n")


if __name__ == "__main__":
    build()
