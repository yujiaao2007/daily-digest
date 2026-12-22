# -*- coding: utf-8 -*-
"""每日 YouTube 大学/研究生课程视频抓取器。
输出 JSON：list of {"date","title","url"}
只保留视频完整链接（url）。
"""
from __future__ import annotations
import datetime as dt, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

SEARCH_QUERIES = [
    "university lecture course", "graduate lecture course", "seminar course",
    "MIT OpenCourseWare", "physics lecture", "chemistry lecture", "mathematics lecture",
    "computer science lecture", "linear algebra lecture", "statistical mechanics lecture",
    "quantum mechanics lecture", "organic chemistry lecture", "calculus lecture",
    "machine learning course", "academic seminar", "university course lecture",
]

CHANNELS = {
    "MIT OpenCourseWare": "UCEBb1b_L6zDS3xTUrIALZOw",
    "YaleCourses": "UC4EY_qnSeAP1xPYXgkyf3Cw",
    "Harvard University": "UCvczqocdOQwP1p8Fbd9j-bg",
    "Stanford": "UC4U_IBE4Jqk2YpB8A7Qb4pA",
    "Caltech": "UCwQ42HnL4tZ2n7b5xH6Y7wQ",
}

COURSE_HINTS = (
    "lecture","course","seminar","university","college","class","lesson","workshop",
    "introduction","advanced","graduate","undergraduate","phd","professor","physics",
    "chemistry","mathematics","math","calculus","linear algebra","statistics","mechanics",
    "thermodynamics","quantum","organic","analysis","algorithm","computer science",
    "machine learning","economics","biology","academic",
)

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

def is_course_title(title: str) -> bool:
    t = title.lower()
    return any(k in t for k in COURSE_HINTS)

def parse_search(html: str, day: str, seen: set[str]) -> list[dict]:
    out = []
    for m in re.finditer(r'\\{"videoRenderer":\\{"videoId":"([A-Za-z0-9_-]{11})".*?"title":\\{"runs":\\[\\{"text":"([^"]+)".*?"publishedTimeText":\\{"simpleText":"([^"]+)"', html):
        vid, title, ago = m.group(1), m.group(2), m.group(3)
        if vid in seen: continue
        if not is_course_title(title): continue
        if not any(x in ago.lower() for x in ("hour", "minute", "day")):
            continue
        seen.add(vid)
        out.append({"date": day, "title": title, "url": f"https://www.youtube.com/watch?v={vid}", "published": ago})
    return out

def main():
    day = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date().isoformat()
    seen = set(); videos = []
    for q in SEARCH_QUERIES:
        try:
            url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=CAI%253D"  # sort by upload date
            html = get(url)
            videos += parse_search(html, day, seen)
        except Exception as e:
            print(f"[WARN] search {q}: {e}", file=sys.stderr)
    # channel RSS supplement
    for name, cid in CHANNELS.items():
        try:
            xml = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
            for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
                pub = re.search(r"<published>(.*?)</published>", e)
                vid = re.search(r"<yt:videoId>(.*?)</yt:videoId>", e)
                title = re.search(r"<title>(.*?)</title>", e)
                if not (pub and vid and title): continue
                if vid.group(1) in seen: continue
                if not (pub.group(1).startswith(day)): continue
                if not is_course_title(title.group(1)): continue
                seen.add(vid.group(1))
                videos.append({"date": day, "title": title.group(1), "url": f"https://www.youtube.com/watch?v={vid.group(1)}", "published": pub.group(1)})
        except Exception as e:
            print(f"[WARN] channel {name}: {e}", file=sys.stderr)
    out = ROOT / f"{day}.json"
    out.write_text(json.dumps({"date": day, "videos": videos}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] {day}: {len(videos)} videos -> {out}")
if __name__ == "__main__":
    main()
