# -*- coding: utf-8 -*-
"""每日 YouTube 热门视频抓取器（按播放量排序）。

策略：抓取 YouTube「趋势」页（trending）和 多个主题（科技/音乐/游戏/搞笑/电影/新闻）
的热门列表，取其中近 2 天发布的视频，按播放量降序，输出 YYYY-MM-DD-trending.json。
"""
from __future__ import annotations
import datetime as dt, html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

# YouTube 趋势页的栏目（+ 兜底搜索）
TRENDING_PAGES = [
    "https://www.youtube.com/feed/trending",
    "https://www.youtube.com/feed/trending?bp=6gQJRkVleHBsb3Jl",
    # topic tabs on trending page: music / gaming / movies
    "https://www.youtube.com/feed/trending?bp=4gINGgt5dG1hX2NoYXJ0cw%3D%3D",
    "https://www.youtube.com/feed/trending?bp=4gIcGhpnYW1pbmdfY29ycHVzX21vc3RfcG9wdWxhcg%3D%3D",
]
TRENDING_QUERIES = [
    "trending now", "viral video today", "most viewed today", "popular now", "today viral",
]


def get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    last = None
    for _ in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(1.5)
    raise last


def clean(s: str) -> str:
    return html.unescape(s.replace("\\u0026", "&").replace("\\/", "/").strip())


def norm_views(s: str) -> int:
    s = (s or "").lower().replace("views", "").replace("view", "").replace("watching", "").replace(",", "").strip()
    m = re.match(r"([\d.]+)\s*([kmb])?", s)
    if not m:
        return 0
    try:
        n = float(m.group(1))
    except Exception:
        return 0
    return int(n * {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(m.group(2) or "", 1))


def parse_page(html_text: str) -> list[dict]:
    """从趋势页/搜索结果页的 JSON 片段里解析视频条目。"""
    out = []
    seen = set()
    idx = 0
    while True:
        idx = html_text.find('"videoId":"', idx)
        if idx < 0:
            break
        vid = html_text[idx + 11: idx + 22]
        idx += 10
        if len(vid) != 11 or vid in seen:
            continue
        chunk = html_text[idx: idx + 7000]
        m_title = re.search(r'"title":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk) or \
                  re.search(r'"title":\s*\{\s*"simpleText":"([^"]+)"', chunk)
        m_ch = re.search(r'"ownerText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk) or \
               re.search(r'"longBylineText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk)
        m_views = re.search(r'"viewCountText":\s*\{\s*"simpleText":"([^"]+)"', chunk) or \
                  re.search(r'"shortViewCountText":\s*\{\s*"simpleText":"([^"]+)"', chunk)
        m_ago = re.search(r'"publishedTimeText":\s*\{\s*"simpleText":"([^"]+)"', chunk)
        if not m_title:
            continue
        seen.add(vid)
        out.append({
            "video_id": vid,
            "title": clean(m_title.group(1)),
            "channel": clean(m_ch.group(1)) if m_ch else "",
            "views": clean(m_views.group(1)) if m_views else "",
            "ago": m_ago.group(1) if m_ago else "",
        })
    return out


def get_oembed(video_id: str) -> dict:
    try:
        u = "https://www.youtube.com/oembed?url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={video_id}", safe="") + "&format=json"
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=20) as r:
            j = json.loads(r.read().decode("utf-8", "ignore"))
        return {"title": html.unescape(j.get("title") or ""), "channel": html.unescape(j.get("author_name") or "")}
    except Exception:
        return {}


def get_published(video_id: str) -> str:
    try:
        h = get(f"https://www.youtube.com/watch?v={video_id}")
        m = re.search(r'"publishDate":"([^"]+)"', h) or re.search(r'"uploadDate":"([^"]+)"', h)
        return m.group(1) if m else ""
    except Exception:
        return ""


def main():
    single = False
    if len(sys.argv) > 1 and sys.argv[1] == "--single":
        single = True
        day_spec = sys.argv[2]
    elif len(sys.argv) > 1:
        day_spec = sys.argv[1]
    else:
        day_spec = dt.datetime.now(dt.timezone.utc).date().isoformat()
    cands = {}
    for u in TRENDING_PAGES:
        try:
            for e in parse_page(get(u)):
                cands.setdefault(e["video_id"], e)
        except Exception as e:
            print(f"[WARN] trending page {u}: {e}", file=sys.stderr)
    for q in TRENDING_QUERIES:
        try:
            u = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=CAI%253D"
            for e in parse_page(get(u)):
                cands.setdefault(e["video_id"], e)
        except Exception as e:
            print(f"[WARN] trending search {q}: {e}", file=sys.stderr)
    print(f"[INFO] candidates {len(cands)}", file=sys.stderr)

    today = dt.datetime.now(dt.timezone.utc).date()
    rows = []
    for vid, v in cands.items():
        ago = (v.get("ago") or "").lower()
        if ago and not any(k in ago for k in ("hour", "minute", "day", "streamed")):
            # 几天前的先留着，仍可判断；跳过过旧的
            m = re.match(r"(\d+)\s*day", ago)
            if m and int(m.group(1)) > 7:
                continue
        meta = get_oembed(vid)
        title = (meta.get("title") or v.get("title") or "").strip()
        channel = (meta.get("channel") or v.get("channel") or "").strip()
        if not title:
            continue
        low = (title + " " + channel).lower()
        # 过滤明显的短视频、合集歌单、reaction 类水视频
        BAD_TREND = ("#shorts", "#fyp", "#viral", "top hits", "top songs", "trending songs",
                     "most viewed tiktoks", "most viewed youtube shorts", "best songs", "playlist",
                     "reaction", "reacts", "tiktok compilation", "funny compilation")
        if any(b in low for b in BAD_TREND):
            continue
        pub = get_published(vid)
        vd = ""
        try:
            vd = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(dt.timezone.utc).date().isoformat() if pub else ""
        except Exception:
            vd = ""
        if not vd:
            vd = today.isoformat() if ("hour" in ago or "minute" in ago) else (today - dt.timedelta(days=1)).isoformat()
        # 只保留最近 2 天窗口：day_spec 支持 YYYY-MM-DD 或 A..B
        rng = day_spec.split("..") if ".." in day_spec else None
        try:
            if single:
                lo = hi = dt.date.fromisoformat(day_spec)
            elif rng:
                lo, hi = dt.date.fromisoformat(rng[0]), dt.date.fromisoformat(rng[1])
            else:
                lo, hi = dt.date.fromisoformat(day_spec) - dt.timedelta(days=1), dt.date.fromisoformat(day_spec)
            if not (lo <= dt.date.fromisoformat(vd) <= hi):
                continue
        except Exception:
            continue
        rows.append({
            "title": title,
            "channel": channel,
            "url": f"https://www.youtube.com/watch?v={vid}",
            "published": pub,
            "views": v.get("views") or "",
            "view_count": norm_views(v.get("views") or ""),
            "date": vd,
        })
        time.sleep(0.05)
    # 去重 + 排序
    uniq = {}
    for x in rows:
        uniq[x["url"]] = x
    rows = sorted(uniq.values(), key=lambda x: x.get("view_count", 0), reverse=True)[:40]
    by_day = {}
    for x in rows:
        by_day.setdefault(x["date"], []).append(x)
    for d, items in by_day.items():
        out = ROOT / f"{d}-trending.json"
        out.write_text(json.dumps({"date": d, "videos": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] trending {d}: {len(items)} videos -> {out}")
    if not by_day:
        print("[OK] no trending videos", file=sys.stderr)


if __name__ == "__main__":
    main()
