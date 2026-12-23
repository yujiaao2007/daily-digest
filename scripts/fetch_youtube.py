# -*- coding: utf-8 -*-
"""每日 YouTube 课程 + 每日热门视频 抓取器。

输出两类数据（按 UTC 发布日期分组）：
  1) 课程：YYYY-MM-DD.json（结构不变：{"date":..,"videos":[{"course","title","url","published","date"}]}）
  2) 热门：YYYY-MM-DD-trending.json（{"date":..,"videos":[{"title","channel","url","published","views","date"}]}）
"""
from __future__ import annotations
import datetime as dt, html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

# 课程搜索词：更宽泛、覆盖各学科/学位层次/大学
SEARCH_QUERIES = [
    "lecture", "university lecture", "college lecture", "university course", "graduate course",
    "graduate seminar", "seminar", "open courseware", "MIT OpenCourseWare", "Stanford lecture",
    "Harvard lecture", "Yale lecture", "Caltech lecture", "Oxford lecture", "Cambridge lecture",
    "Berkeley lecture", "physics lecture", "chemistry lecture", "mathematics lecture", "math lecture",
    "computer science lecture", "linear algebra lecture", "calculus lecture", "statistics lecture",
    "probability lecture", "statistical mechanics lecture", "quantum mechanics lecture",
    "organic chemistry lecture", "physical chemistry lecture", "thermodynamics lecture",
    "machine learning course", "deep learning lecture", "algorithms lecture", "data structures lecture",
    "economics lecture", "biology lecture", "neuroscience lecture", "materials science lecture",
    "engineering lecture", "electrical engineering lecture", "fluid dynamics lecture",
    "professor lecture", "phd seminar", "research seminar", "guest lecture",
]

# 热门搜索词（每日热门前沿）
TRENDING_QUERIES = [
    "trending", "trending video", "trending now", "viral video", "viral", "popular video",
    "most viewed today", "breaking news video", "this week trending", "youtube trending today",
    "music video", "funny video", "viral short", "movie trailer today",
]

CHANNELS = {
    "MIT OpenCourseWare": "UCEBb1b_L6zDS3xTUrIALZOw",
}

# 判断“课程/讲座”的关键词（用于前端粗筛，最终会用 oEmbed 再校验）
GOOD_HINTS = ("lecture", "course", "seminar", "university", "college", "professor", "prof.",
              "mit", "stanford", "harvard", "yale", "princeton", "caltech", "berkeley", "oxford",
              "cambridge", "open course", "open university", "semester", "module", "tutorial",
              "class", "lesson", "workshop", "symposium", "colloquium", "keynote", "talk", "review")
BAD_HINTS = ("#shorts", "short", "vlog", "reaction", "gameplay", "prank", "training session",
             "tutorial for beginners", "song", "music", "trailer", "movie", "review", "unboxing",
             "reacts", "funny", "meme", "compilation", "tiktok")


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


def is_course(title: str, channel: str = "") -> bool:
    low = (title + " " + channel).lower()
    if any(b in low for b in BAD_HINTS):
        return False
    return any(h in low for h in GOOD_HINTS)


def parse_video_entries(html_text: str) -> list[dict]:
    """从 YouTube 搜索结果页提取 videoId / title / channel / 相对时间。"""
    out = []
    idx = 0
    while True:
        idx = html_text.find('"videoId":"', idx)
        if idx < 0:
            break
        vid = html_text[idx + 11: idx + 22]
        if len(vid) != 11:
            idx += 10
            continue
        chunk = html_text[idx: idx + 7000]
        m_title = re.search(r'"title":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk)
        m_channel = re.search(r'"ownerText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk)
        m_ago = re.search(r'"publishedTimeText":\s*\{\s*"simpleText":"([^"]+)"', chunk)
        m_views = re.search(r'"viewCountText":\s*\{\s*"simpleText":"([^"]+)"', chunk)
        idx += 10
        if not m_title:
            continue
        title = clean(m_title.group(1))
        channel = clean(m_channel.group(1)) if m_channel else ""
        out.append({
            "video_id": vid,
            "title": title,
            "channel": channel,
            "ago": m_ago.group(1) if m_ago else "",
            "views": clean(m_views.group(1)) if m_views else "",
        })
    return out


def get_video_published(video_id: str) -> str:
    try:
        html_text = get(f"https://www.youtube.com/watch?v={video_id}")
        m = re.search(r'"publishDate":"([^"]+)"', html_text) or re.search(r'"uploadDate":"([^"]+)"', html_text)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def get_oembed(video_id: str) -> dict:
    """用 YouTube oEmbed 拿真实标题/频道/作者链接，避免搜索结果解析错位。"""
    try:
        u = "https://www.youtube.com/oembed?url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={video_id}", safe="") + "&format=json"
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            j = json.loads(r.read().decode("utf-8", "ignore"))
        return {
            "title": html.unescape(j.get("title") or ""),
            "channel": html.unescape(j.get("author_name") or ""),
            "author_url": j.get("author_url") or "",
        }
    except Exception:
        return {}


def parse_views(s: str) -> str:
    return s.replace("views", "").replace("view", "").strip() or "0"


def norm_view_count(s: str) -> int:
    """把 '1.2M views' / '123K views' / '1,234 views' 归一化成整数，用于排序。"""
    s = (s or "").lower().replace("views", "").replace("view", "").strip().replace(",", "")
    m = re.match(r"([\d.]+)\s*([kmb])?", s)
    if not m:
        return 0
    try:
        n = float(m.group(1))
    except Exception:
        return 0
    unit = m.group(2) or ""
    return int(n * {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(unit, 1))


def in_window(vid_day: str, day_spec: str) -> bool:
    rng = day_spec.split("..") if ".." in day_spec else None
    try:
        vd = dt.date.fromisoformat(vid_day)
    except Exception:
        return False
    if rng:
        try:
            d0, d1 = dt.date.fromisoformat(rng[0]), dt.date.fromisoformat(rng[1])
            return d0 <= vd <= d1
        except Exception:
            return False
    base = dt.date.fromisoformat(day_spec)
    return base - dt.timedelta(days=1) <= vd <= base


def fetch_courses(day_spec: str, seen: dict) -> dict:
    for q in SEARCH_QUERIES:
        try:
            url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=CAI%253D"
            for e in parse_video_entries(get(url)):
                if e["video_id"] not in seen:
                    seen[e["video_id"]] = e
        except Exception as e:
            print(f"[WARN] course search {q}: {e}", file=sys.stderr)
    for name, cid in CHANNELS.items():
        try:
            xml = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
            for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
                vid = re.search(r"<yt:videoId>(.*?)</yt:videoId>", e)
                title = re.search(r"<title>(.*?)</title>", e)
                pub = re.search(r"<published>(.*?)</published>", e)
                if not (vid and title):
                    continue
                v = vid.group(1)
                if v in seen:
                    continue
                if not is_course(title.group(1), name):
                    continue
                seen[v] = {"video_id": v, "title": clean(title.group(1)), "channel": name, "ago": "",
                           "published": pub.group(1) if pub else "", "views": ""}
        except Exception as e:
            print(f"[WARN] channel {name}: {e}", file=sys.stderr)
    kept = {}
    for vid, v in list(seen.items()):
        meta = get_oembed(vid)
        if meta.get("title"):
            v["title"] = meta["title"].replace("\\", "").strip()
        if meta.get("channel"):
            v["channel"] = meta["channel"]
        low = (v.get("title", "") + " " + v.get("channel", "")).lower()
        if any(b in low for b in BAD_HINTS):
            continue
        if not any(g in low for g in GOOD_HINTS):
            continue
        kept[vid] = v
        time.sleep(0.1)
    return kept


def fetch_trending(day_spec: str) -> list[dict]:
    """抓每日热门视频：用 trending 搜索词 + 按播放量排序筛选近期发布。"""
    candidates = {}
    for q in TRENDING_QUERIES:
        try:
            # sp=CAMSAhAB => sort by view count? use default for trending; also fetch "today"
            url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=CAI%253D"
            for e in parse_video_entries(get(url)):
                if e["video_id"] not in candidates:
                    candidates[e["video_id"]] = e
        except Exception as e:
            print(f"[WARN] trending search {q}: {e}", file=sys.stderr)
    out = []
    today_utc = dt.datetime.now(dt.timezone.utc).date()
    for vid, v in list(candidates.items()):
        ago = (v.get("ago") or "").lower()
        # 没有近期发布信号的（几天前/几周前）直接跳过，避免大量视频页请求
        if not any(k in ago for k in ("hour", "minute", "day", "streamed")):
            continue
        meta = get_oembed(vid)
        title = (meta.get("title") or v.get("title") or "").replace("\\", "").strip()
        channel = meta.get("channel") or v.get("channel") or ""
        pub = get_video_published(vid)
        vd = ""
        try:
            vd = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(dt.timezone.utc).date().isoformat() if pub else ""
        except Exception:
            vd = ""
        if not vd:
            vd = today_utc.isoformat() if ("hour" in ago or "minute" in ago) else (today_utc - dt.timedelta(days=1)).isoformat()
        # 只要最近 2 天窗口内的热门，避免旧视频
        if not in_window(vd, day_spec):
            continue
        if "#shorts" in title.lower() or "shorts" in title.lower():
            continue
        out.append({
            "title": title,
            "channel": channel,
            "url": f"https://www.youtube.com/watch?v={vid}",
            "published": pub,
            "views": v.get("views") or "",
            "view_count": norm_view_count(v.get("views") or ""),
            "date": vd,
            "video_id": vid,
        })
        time.sleep(0.1)
    # 去重 + 按播放量排序
    uniq = {}
    for x in out:
        uniq[x["url"]] = x
    rows = sorted(uniq.values(), key=lambda x: x.get("view_count", 0), reverse=True)
    return rows[:40]


def main():
    day_spec = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date().isoformat()

    # ---- 课程 ----
    seen = {}
    kept = fetch_courses(day_spec, seen)
    videos = []
    for v in kept.values():
        pub = v.get("published") or get_video_published(v["video_id"])
        vid_day = ""
        try:
            vid_day = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(dt.timezone.utc).date().isoformat()
        except Exception:
            vid_day = ""
        if not vid_day or not in_window(vid_day, day_spec):
            continue
        title = v["title"].replace("\\", "").strip()
        videos.append({
            "course": v["channel"] or "YouTube",
            "title": title,
            "url": f"https://www.youtube.com/watch?v={v['video_id']}",
            "published": pub,
            "date": vid_day,
        })
    by_day = {}
    for x in videos:
        by_day.setdefault(x["date"], []).append(x)
    for d, items in by_day.items():
        out = ROOT / f"{d}.json"
        out.write_text(json.dumps({"date": d, "videos": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] courses {d}: {len(items)} videos -> {out}")
    if not by_day:
        print("[OK] no course videos", file=sys.stderr)

    # ---- 每日热门 ----
    trending = fetch_trending(day_spec)
    by_day_t = {}
    for x in trending:
        by_day_t.setdefault(x["date"], []).append(x)
    for d, items in by_day_t.items():
        out = ROOT / f"{d}-trending.json"
        out.write_text(json.dumps({"date": d, "videos": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] trending {d}: {len(items)} videos -> {out}")
    if not by_day_t:
        print("[OK] no trending videos", file=sys.stderr)


if __name__ == "__main__":
    main()
