# -*- coding: utf-8 -*-
"""课程条目二次过滤（白名单/黑名单），可在 CI 或本地手动跑：python scripts/filter_courses.py 2026-12-22.json ..."""
from __future__ import annotations
import json, sys
from pathlib import Path

UNI = ("mit opencourseware", "stanford", "harvard", "yale", "princeton", "caltech", "berkeley",
       "oxford", "cambridge", "open university", "openlearn", "coursera", "edx", "khan academy",
       "iit ", "iisc", "nptel", "tsinghua", "peking university", "fudan", "zhejiang",
       "shanghai jiao tong", "university", "college", "institute", "school of", "polytechnic",
       "lab", "learn", "academy", "professor", "prof.", "teaching")
BAD_TITLE = ("viral", "animation", "youtube channel", "javascript", "how to start", "tutorial",
             "subscribe", "promo", "online course", "full course", "dental", "house wiring",
             "fyp", "goviral", "admission", "enroll", "react", "funny", "meme", "claude",
             "video editing", "coding school")
BAD_CH = ("vlogs", "clips", "shorts", "news", "entertainment", "gossip", "podcast", "replay",
          "coding school", "simplified", "tv")


def is_ok(v: dict) -> bool:
    t = (v.get("title") or "").lower()
    c = (v.get("course") or "").lower()
    if any(b in t for b in BAD_TITLE):
        return False
    if any(b in c for b in BAD_CH) and not any(u in c for u in ("university", "college", "institute", "school of", "mit opencourseware")):
        return False
    return any(u in c for u in UNI) or any(u in t for u in ("lecture", "course", "seminar"))


def main():
    for p in sys.argv[1:]:
        f = Path(p)
        j = json.loads(f.read_text(encoding="utf-8"))
        before = len(j.get("videos", []))
        j["videos"] = [v for v in j.get("videos", []) if is_ok(v)]
        f.write_text(json.dumps(j, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{f.name}: {before} -> {len(j['videos'])}")


if __name__ == "__main__":
    main()
