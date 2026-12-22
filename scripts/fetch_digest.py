# -*- coding: utf-8 -*-
"""
每日国外热帖抓取脚本（在 GitHub Actions 的海外服务器上运行）。

抓取来源（优先用官方 JSON API，无需登录）：
  - Reddit  r/{chemistry, science, interesting...}  top/day.json（按当日热度）
  - Hacker News  Algolia API（当日热门故事）
  - Lobsters  lobste.rs 首页当日热帖
  - YouTube  频道 RSS（取当日新视频）
输出：site/YYYY-MM-DD.json 与 site/index.html（本地预览用）。

真正的“翻成中文”由工作流里的翻译步骤完成（可选）。本脚本只负责抓数据。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

REDDIT_SUBS = ["chemistry", "science", "interestingasfuck", "todayilearned", "AskReddit", "funny"]
# Reddit 对某些 IP/UA 会 403，下面几套请求头轮着试
REDDIT_UA_VARIANTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
]

# YouTube 频道 RSS（channel_id 可用频道页源码里的 channelId 替换）
YT_CHANNELS = {
    "MIT OpenCourseWare": "UCEBb1b_L6zDS3xTUrIALZOw",
    "3Blue1Brown": "UCYO_jab_esuFRV4b17AJtAw",
    "Kurzgesagt": "UCsXVk37bltHxD1rDPwtNM8Q",
    "TED": "UCAuUUnT6oDeKwE6v1NGQxug",
    "Veritasium": "UCHnyfMqiRRG1u-2MsSQLbXA",
}


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def get(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    last = None
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last  # type: ignore[misc]


def get_json(url: str) -> dict:
    return json.loads(get(url).decode("utf-8"))


def fetch_reddit(day: str) -> list[dict]:
    out = []
    for sub in REDDIT_SUBS:
        # Reddit API 返回 {"data":{"children":[...]}}
        u = f"https://www.reddit.com/r/{sub}/top.json?t=day&limit=8"
        j = None
        for _ua in REDDIT_UA_VARIANTS:
            try:
                req = urllib.request.Request(u, headers={"User-Agent": _ua, "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=25) as r:
                    j = json.loads(r.read().decode("utf-8"))
                break
            except Exception as e:  # noqa: BLE001
                print(f"[WARN] reddit {sub} ({_ua[:35]}): {e}", file=sys.stderr)
        if not j:
            # 最后兜底：r.jina.ai 代理读取
            try:
                req = urllib.request.Request("https://r.jina.ai/https://www.reddit.com/r/" + sub + "/top.json?t=day&limit=8", headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=45) as r:
                    j = json.loads(r.read().decode("utf-8"))
            except Exception as e:  # noqa: BLE001
                print(f"[WARN] reddit {sub} via jina: {e}", file=sys.stderr)
                continue
        for c in j.get("data", {}).get("children", []):
            d = c.get("data", {})
            if d.get("stickied") or d.get("over_18"):
                continue
            out.append({
                "platform": "Reddit",
                "sub": sub,
                "title": d.get("title", ""),
                "score": d.get("score", 0),
                "comments": d.get("num_comments", 0),
                "url": "https://www.reddit.com" + (d.get("permalink") or ""),
                "text": (d.get("selftext") or "")[:600],
                "image": (d.get("thumbnail") if str(d.get("thumbnail", "")).startswith("http") else ""),
                "created": dt.datetime.fromtimestamp(d.get("created_utc", 0), dt.timezone.utc).isoformat(),
            })
    return out


def fetch_hn(day: str) -> list[dict]:
    out = []
    try:
        j = get_json("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=15")
        for h in j.get("hits", []):
            out.append({
                "platform": "Hacker News",
                "title": h.get("title", ""),
                "score": h.get("points", 0),
                "comments": h.get("num_comments", 0),
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                "hn_url": f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                "text": "",
                "image": "",
                "created": h.get("created_at", ""),
            })
    except Exception as e:  # noqa: BLE001
        print(f"[WARN] hn: {e}", file=sys.stderr)
    return out


def fetch_lobsters(day: str) -> list[dict]:
    out = []
    try:
        html = get("https://lobste.rs/").decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001
        print(f"[WARN] lobsters: {e}", file=sys.stderr)
        return out
    for b in re.split(r'(?=<li id="story_)', html)[1:]:
        tm = re.search(r'datetime="([^"]+)"', b)
        if not tm or not tm.group(1).startswith(day):
            continue
        m = re.search(r'class="u-url"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not m:
            continue
        title = re.sub(r"<.*?>", "", m.group(2)).strip()
        sc = re.search(r'class="upvoter"[^>]*>(\d+)<', b)
        cm = re.search(r"(\d+) comments", b)
        out.append({
            "platform": "Lobsters",
            "title": title,
            "score": int(sc.group(1)) if sc else 0,
            "comments": int(cm.group(1)) if cm else 0,
            "url": "https://lobste.rs" + m.group(1) if m.group(1).startswith("/") else m.group(1),
            "text": "",
            "image": "",
            "created": tm.group(1),
        })
    return out


def fetch_youtube(day: str) -> list[dict]:
    """用 YouTube RSS + 频道页抓取当天视频。频道主页抓不到时回退 RSS。"""
    out = []
    seen = set()
    for name, cid in YT_CHANNELS.items():
        entries = []
        print(f"[DBG] yt start {name}", file=sys.stderr)
        # 1) RSS
        try:
            xml = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}").decode("utf-8", "ignore")
            for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
                pub = re.search(r"<published>(.*?)</published>", e)
                vid = re.search(r"<yt:videoId>(.*?)</yt:videoId>", e)
                title = re.search(r"<title>(.*?)</title>", e)
                entries.append((pub.group(1) if pub else "", vid.group(1) if vid else "", title.group(1) if title else ""))
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] youtube rss {name}: {e}", file=sys.stderr)
        print(f"[DBG] yt rss {name} entries={len(entries)}", file=sys.stderr)
        # 2) channel videos page (fallback & supplement)
        try:
            html = get(f"https://www.youtube.com/channel/{cid}/videos?hl=en").decode("utf-8", "ignore")
            for m in re.finditer(r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})".*?"publishedTimeText":\{"simpleText":"([^"]+)"\}.*?"title":\{"runs":\[\{"text":"([^"]+)"', html):
                vid, ago, title = m.group(1), m.group(2), m.group(3)
                if 'hour' in ago or 'minute' in ago or 'day' in ago:
                    entries.append((day, vid, title))
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] youtube page {name}: {e}", file=sys.stderr)
        print(f"[DBG] yt after page {name} entries={len(entries)}", file=sys.stderr)
        for _p, _v, _t in entries[:3]:
            print(f"[DBG] yt top {name} pub={_p!r} title={_t[:50]!r}", file=sys.stderr)
        for pub, vid, title in entries:
            if not vid or vid in seen:
                continue
            if not (pub.startswith(day) or pub == day):
                continue
            print(f"[DBG] yt keep {name} {pub} {vid}", file=sys.stderr)
            seen.add(vid)
            out.append({
                "platform": "YouTube",
                "title": f"{name}：{title}",
                "score": 0,
                "comments": 0,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "text": "",
                "image": "",
                "created": pub,
            })
    return out


def build_day(day: str) -> list[dict]:
    posts = []
    posts += fetch_reddit(day)
    posts += fetch_hn(day)
    posts += fetch_lobsters(day)
    posts += fetch_youtube(day)
    return posts


def main() -> int:
    day = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date().isoformat()
    SITE.mkdir(parents=True, exist_ok=True)
    posts = build_day(day)
    out = SITE / f"{day}.json"
    out.write_text(json.dumps({"date": day, "generated": now().isoformat(), "posts": posts}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] {day}: {len(posts)} posts -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
