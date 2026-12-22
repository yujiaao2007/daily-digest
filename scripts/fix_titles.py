# -*- coding: utf-8 -*-
"""把某条视频链接对应到真实标题/频道，并修正已有日期 JSON 里对不上的条目。
用法: python fix_titles.py <video_id> <published_utc_date>
"""
from __future__ import annotations
import base64, html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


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


def oembed(vid: str) -> dict:
    try:
        u = "https://www.youtube.com/oembed?url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}", safe="") + "&format=json"
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=20) as r:
            j = json.loads(r.read().decode("utf-8", "ignore"))
        return {"title": html.unescape(j.get("title") or ""), "channel": html.unescape(j.get("author_name") or "")}
    except Exception as e:
        print("[WARN] oembed", vid, e, file=sys.stderr)
        return {}


def watch_meta(vid: str) -> dict:
    """回退方案：从视频页 HTML 抓标题/频道/发布日期。"""
    out = {"title": "", "channel": "", "published": "", "desc": ""}
    try:
        h = get(f"https://www.youtube.com/watch?v={vid}")
        m = re.search(r"<meta name="property" content="([^"]+)"", h)
        t = re.search(r'"title":\s*"([^"]+)"', h)
        a = re.search(r'"ownerChannelName":\s*"([^"]+)"', h)
        p = re.search(r'"publishDate":\s*"([^"]+)"', h)
        d = re.search(r'"shortDescription":\s*"((?:[^"\\]|\\.)*)"', h)
        if t: out["title"] = html.unescape(t.group(1))
        if a: out["channel"] = html.unescape(a.group(1))
        if p: out["published"] = p.group(1)
        if d: out["desc"] = d.group(1).encode("utf-8").decode("unicode_escape", "ignore")[:400]
    except Exception as e:
        print("[WARN] watch", vid, e, file=sys.stderr)
    return out


def main():
    if len(sys.argv) < 2:
        print("usage: fix_titles.py <video_id> [yyyy-mm-dd]")
        return
    vid = sys.argv[1].strip()
    given_day = sys.argv[2] if len(sys.argv) > 2 else ""
    meta = oembed(vid)
    if not meta.get("title"):
        meta = watch_meta(vid)
    print("[INFO] meta", vid, meta)
    title = (meta.get("title") or "").replace("\\", "").strip()
    channel = (meta.get("channel") or "").strip() or "YouTube"
    pub = meta.get("published") or ""
    day = given_day
    if not day and pub:
        try:
            import datetime as dt
            day = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(dt.timezone.utc).date().isoformat()
        except Exception:
            day = ""
    if not day:
        print("[WARN] no day known; nothing to patch")
        return
    p = ROOT / f"{day}.json"
    obj = {"date": day, "videos": []}
    if p.exists():
        obj = json.loads(p.read_text(encoding="utf-8"))
    vids = obj.setdefault("videos", [])
    # remove entries with the same video id anywhere
    vids = [v for v in vids if vid not in (v.get("url") or "")]
    entry = {
        "course": channel,
        "title": title,
        "url": f"https://www.youtube.com/watch?v={vid}",
        "published": pub or f"{day}T00:00:00+00:00",
        "date": day,
    }
    if meta.get("desc"):
        entry["description"] = meta["desc"]
    vids.append(entry)
    vids.sort(key=lambda x: (x.get("published") or ""), reverse=True)
    obj["videos"] = vids
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] patched {p.relative_to(ROOT)} -> {title} | {channel}")


if __name__ == "__main__":
    main()
