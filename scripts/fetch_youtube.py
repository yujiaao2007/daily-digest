# -*- coding: utf-8 -*-
"""每日 YouTube 大学/研究生课程视频抓取器。
只保留：课程/讲座类视频，带完整链接、课程名、发布日期、频道名。
按发布日期（UTC）分组输出 YYYY-MM-DD.json。
"""
from __future__ import annotations
import datetime as dt, html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

SEARCH_QUERIES = [
    "MIT OpenCourseWare lecture", "Stanford university lecture", "Harvard university lecture",
    "Yale university course lecture", "Caltech lecture", "university lecture course",
    "graduate seminar lecture", "physics lecture university", "chemistry lecture university",
    "mathematics lecture university", "computer science lecture university",
    "linear algebra lecture", "statistical mechanics lecture", "quantum mechanics lecture",
    "organic chemistry lecture", "calculus lecture university", "machine learning course lecture",
]

CHANNELS = {
    "MIT OpenCourseWare": "UCEBb1b_L6zDS3xTUrIALZOw",
    # 下面几个是常见开放课程频道；ID 不对会被 404 跳过，不影响主流程
    "YaleCourses": "UC4EY_qnSeAP1xPYXgkyf3Cw",
    "Harvard University": "UCvczqocdOQwP1p8Fbd9j-bg",
    "Stanford Online": "UCWvLI3f5D_5pJ_fRUpXxUOQ",
    "Caltech": "UCwQ42HnL4tZ2n7b5xH6Y7wQ",
    "University of Oxford": "UCogLSWJ4GkwP3T1Z7gX0nAw",
    "University of Cambridge": "UCe2HAn0p4nKkJPW9P3k27kA",
    "MIT": "UC4UJqZcN3h4yZ0U9Y1Q0D1w",
}

UNIVERSITY_HINTS = ("mit", "stanford", "harvard", "yale", "princeton", "caltech", "berkeley", "oxford", "cambridge", "cmu", "carnegie", "columbia", "cornell", "chicago", "physics", "chemistry", "mathematics", "math", "computer science", "calculus", "algebra", "mechanics", "thermodynamics", "quantum", "organic", "seminar", "lecture", "course")
K12_BLOCK = ("ap seminar", "ap ", "sat ", "act ", "gcse", "a-level", "high school", "middle school", "k-12", "tiktok", "shorts", "vlog", "reaction", "gameplay", "minecraft", "fortnite", "prank")

def get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    last = None
    for i in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            last = e; time.sleep(1.5)
    raise last

def clean(s: str) -> str:
    return html.unescape(s.replace("\\u0026", "&").replace("\\/", "/").strip())

def is_course(title: str, channel: str = "") -> bool:
    low = (title + " " + channel).lower()
    if any(b in low for b in K12_BLOCK): return False
    return any(h in low for h in UNIVERSITY_HINTS)

def parse_video_entries(html_text: str) -> list[dict]:
    out = []
    idx = 0
    while True:
        idx = html_text.find('"videoId":"', idx)
        if idx < 0: break
        vid = html_text[idx+11: idx+22]
        if len(vid) != 11:
            idx += 10; continue
        chunk = html_text[idx: idx+7000]
        m_title = re.search(r'"title":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk)
        m_channel = re.search(r'"ownerText":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk)
        m_ago = re.search(r'"publishedTimeText":\s*\{\s*"simpleText":"([^"]+)"', chunk)
        idx += 10
        if not m_title: continue
        title = clean(m_title.group(1))
        channel = clean(m_channel.group(1)) if m_channel else ""
        if not is_course(title, channel): continue
        if m_ago and "streamed" in m_ago.group(1).lower():
            continue
        out.append({"video_id": vid, "title": title, "channel": channel, "ago": m_ago.group(1) if m_ago else ""})
    return out

def get_video_published(video_id: str) -> str:
    try:
        html_text = get(f"https://www.youtube.com/watch?v={video_id}")
        m = re.search(r'"publishDate":"([^"]+)"', html_text) or re.search(r'"uploadDate":"([^"]+)"', html_text)
        if m: return m.group(1)
    except Exception:
        pass
    return ""

def main():
    day = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date().isoformat()
    seen = {}
    for q in SEARCH_QUERIES:
        try:
            url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=CAI%253D"
            for e in parse_video_entries(get(url)):
                if e["video_id"] not in seen:
                    seen[e["video_id"]] = e
        except Exception as e:
            print(f"[WARN] search {q}: {e}", file=sys.stderr)
    for name, cid in CHANNELS.items():
        try:
            xml = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
            for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
                vid = re.search(r"<yt:videoId>(.*?)</yt:videoId>", e)
                title = re.search(r"<title>(.*?)</title>", e)
                pub = re.search(r"<published>(.*?)</published>", e)
                if not (vid and title): continue
                v = vid.group(1)
                if v in seen: continue
                if not is_course(title.group(1), name): continue
                seen[v] = {"video_id": v, "title": clean(title.group(1)), "channel": name, "ago": "", "published": pub.group(1) if pub else ""}
        except Exception as e:
            print(f"[WARN] channel {name}: {e}", file=sys.stderr)
    videos = []
    for v in seen.values():
        pub = v.get("published") or get_video_published(v["video_id"])
        vid_day = ""
        try:
            vid_day = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(dt.timezone.utc).date().isoformat()
        except Exception:
            vid_day = ""
        if not vid_day: continue
        # 允许指定日期范围：day 可以是 "YYYY-MM-DD" 或 "YYYY-MM-DD..YYYY-MM-DD" 或环境变量 START..END
        rng = day.split("..") if ".." in day else None
        if rng:
            try:
                d0, d1 = dt.date.fromisoformat(rng[0]), dt.date.fromisoformat(rng[1])
                vd = dt.date.fromisoformat(vid_day)
                if not (d0 <= vd <= d1): continue
            except Exception:
                continue
        else:
            if abs((dt.date.fromisoformat(vid_day) - dt.date.fromisoformat(day)).days) > 1:
                continue
        videos.append({"course": v["channel"] or "YouTube", "title": v["title"], "url": f"https://www.youtube.com/watch?v={v['video_id']}", "published": pub, "date": vid_day})
    by_day = {}
    for x in videos:
        by_day.setdefault(x["date"], []).append(x)
    for d, items in by_day.items():
        out = ROOT / f"{d}.json"
        out.write_text(json.dumps({"date": d, "videos": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] {d}: {len(items)} videos -> {out}")
    if not by_day:
        print("[OK] no videos", file=sys.stderr)

if __name__ == "__main__":
    main()
