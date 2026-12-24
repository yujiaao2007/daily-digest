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
    'lecture',
    'university lecture',
    'college lecture',
    'full lecture',
    'official lecture',
    'university course',
    'college course',
    'complete course',
    'full course',
    'entire course',
    'graduate course',
    'undergraduate course',
    'seminar',
    'graduate seminar',
    'research seminar',
    'departmental seminar',
    'phd seminar',
    'open courseware',
    'open university',
    'open lecture',
    'guest lecture',
    'distinguished lecture',
    'public lecture',
    'invited lecture',
    'keynote lecture',
    'colloquium',
    'symposium',
    'workshop lecture',
    'class recording',
    'lecture recording',
    'module 1 lecture',
    'unit lecture',
    'course introduction',
    'course overview',
    'university class',
    'college class',
    'online course',
    'online lecture',
    'course lecture',
    'professor lecture',
    'professor course',
    'lecturer',
    'teaching',
    'academic lecture',
    'university seminar',
    'honors lecture',
    'general education lecture',
    'introductory lecture',
    'advanced lecture',
    'capstone lecture',
    'extension school lecture',
    'continuing education course',
    'MIT OpenCourseWare',
    'MIT lecture',
    'MIT course',
    'Stanford lecture',
    'Stanford course',
    'Harvard lecture',
    'Harvard course',
    'Yale lecture',
    'Yale course',
    'Caltech lecture',
    'Princeton lecture',
    'Columbia lecture',
    'Cornell lecture',
    'Berkeley lecture',
    'UCLA lecture',
    'UCSD lecture',
    'Oxford lecture',
    'Cambridge lecture',
    'Imperial College lecture',
    'ETH Zurich lecture',
    'EPFL lecture',
    'University of Toronto lecture',
    'University of Chicago lecture',
    'Carnegie Mellon lecture',
    'UW lecture',
    'Michigan lecture',
    'NYU lecture',
    'Duke lecture',
    'Johns Hopkins lecture',
    'Georgia Tech lecture',
    'CMU lecture',
    'Tsinghua lecture',
    'Peking University lecture',
    'NUS lecture',
    'NTU lecture',
    'Imperial College course',
    'Oxford course',
    'Cambridge course',
    'IIT lecture',
    'IISc lecture',
    '清华大学 课程',
    '北京大学 课程',
    '公开课',
    '名校公开课',
    '耶鲁公开课',
    'calculus lecture',
    'calculus course',
    'multivariable calculus',
    'linear algebra lecture',
    'linear algebra course',
    'differential equations lecture',
    'ordinary differential equations',
    'partial differential equations lecture',
    'real analysis lecture',
    'complex analysis lecture',
    'functional analysis lecture',
    'abstract algebra lecture',
    'group theory lecture',
    'ring theory lecture',
    'number theory lecture',
    'topology lecture',
    'algebraic topology lecture',
    'differential geometry lecture',
    'algebraic geometry lecture',
    'probability lecture',
    'probability course',
    'stochastic processes lecture',
    'measure theory lecture',
    'discrete mathematics lecture',
    'combinatorics lecture',
    'graph theory lecture',
    'mathematical logic lecture',
    'set theory lecture',
    'numerical analysis lecture',
    'optimization lecture',
    'convex optimization lecture',
    'game theory lecture',
    'mathematical physics lecture',
    'complex variables lecture',
    'harmonic analysis lecture',
    'dynamical systems lecture',
    'chaos theory lecture',
    'category theory lecture',
    'representation theory lecture',
    'differential topology lecture',
    'fourier analysis lecture',
    'physics lecture',
    'physics course',
    'classical mechanics lecture',
    'classical mechanics course',
    'electromagnetism lecture',
    'electromagnetism course',
    'quantum mechanics lecture',
    'quantum mechanics course',
    'quantum physics lecture',
    'quantum field theory lecture',
    'statistical mechanics lecture',
    'statistical physics lecture',
    'thermodynamics lecture',
    'thermodynamics and statistical mechanics',
    'optics lecture',
    'waves and optics lecture',
    'condensed matter physics lecture',
    'solid state physics lecture',
    'nuclear physics lecture',
    'particle physics lecture',
    'string theory lecture',
    'general relativity lecture',
    'special relativity lecture',
    'astrophysics lecture',
    'cosmology lecture',
    'physical chemistry lecture',
    'physics seminar',
    'theoretical physics lecture',
    'computational physics lecture',
    'electrodynamics lecture',
    'electrodynamics course',
    'fluid mechanics lecture',
    'quantum information lecture',
    'quantum computing lecture',
    'quantum optics lecture',
    'atomic physics lecture',
    'molecular physics lecture',
    'plasma physics lecture',
    'chemistry lecture',
    'chemistry course',
    'general chemistry lecture',
    'general chemistry course',
    'organic chemistry lecture',
    'organic chemistry course',
    'inorganic chemistry lecture',
    'analytical chemistry lecture',
    'biochemistry lecture',
    'biochemistry course',
    'polymer chemistry lecture',
    'computational chemistry lecture',
    'materials chemistry lecture',
    'electrochemistry lecture',
    'spectroscopy lecture',
    'nanochemistry lecture',
    'catalysis lecture',
    'chemical kinetics lecture',
    'chemical engineering lecture',
    'chemical engineering course',
    'crystal structure lecture',
    'quantum chemistry lecture',
    'solid state chemistry lecture',
    'medicinal chemistry lecture',
    'coordination chemistry lecture',
    'organometallic chemistry lecture',
    'photochemistry lecture',
    'surface chemistry lecture',
    'colloid chemistry lecture',
    'chemistry seminar',
    'biology lecture',
    'biology course',
    'cell biology lecture',
    'molecular biology lecture',
    'genetics lecture',
    'genomics lecture',
    'microbiology lecture',
    'neuroscience lecture',
    'neuroscience course',
    'ecology lecture',
    'evolution lecture',
    'botany lecture',
    'zoology lecture',
    'physiology lecture',
    'anatomy lecture',
    'immunology lecture',
    'virology lecture',
    'developmental biology lecture',
    'bioinformatics lecture',
    'geology lecture',
    'earth science lecture',
    'climatology lecture',
    'oceanography lecture',
    'environmental science lecture',
    'atmospheric science lecture',
    'sustainability seminar',
    'public health lecture',
    'epidemiology lecture',
    'medical lecture',
    'anatomy course',
    'computer science lecture',
    'computer science course',
    'algorithms lecture',
    'algorithms course',
    'data structures lecture',
    'data structures course',
    'operating systems lecture',
    'computer networks lecture',
    'computer architecture lecture',
    'database systems lecture',
    'distributed systems lecture',
    'compilers lecture',
    'programming languages lecture',
    'theory of computation lecture',
    'automata theory lecture',
    'machine learning lecture',
    'machine learning course',
    'deep learning lecture',
    'deep learning course',
    'reinforcement learning lecture',
    'natural language processing lecture',
    'computer vision lecture',
    'artificial intelligence lecture',
    'robotics lecture',
    'information theory lecture',
    'cryptography lecture',
    'cybersecurity lecture',
    'software engineering lecture',
    'electrical engineering lecture',
    'signal processing lecture',
    'control systems lecture',
    'digital circuits lecture',
    'circuit analysis lecture',
    'microelectronics lecture',
    'mechanical engineering lecture',
    'civil engineering lecture',
    'materials science lecture',
    'materials science course',
    'fluid dynamics lecture',
    'aerospace engineering lecture',
    'biomedical engineering lecture',
    'industrial engineering lecture',
    'engineering seminar',
    'systems engineering lecture',
    'economics lecture',
    'economics course',
    'microeconomics lecture',
    'macroeconomics lecture',
    'econometrics lecture',
    'financial economics lecture',
    'game theory course',
    'finance lecture',
    'accounting lecture',
    'marketing lecture',
    'management lecture',
    'operations research lecture',
    'supply chain lecture',
    'entrepreneurship lecture',
    'public policy lecture',
    'political science lecture',
    'international relations lecture',
    'sociology lecture',
    'psychology lecture',
    'cognitive science lecture',
    'anthropology lecture',
    'education lecture',
    'pedagogy lecture',
    'law lecture',
    'constitutional law lecture',
    'criminal law lecture',
    'history lecture',
    'philosophy lecture',
    'ethics lecture',
    'logic lecture',
    'linguistics lecture',
    'literature lecture',
    'art history lecture',
    'music theory lecture',
    'architecture lecture',
    'urban planning lecture',
    'computational biology lecture',
    'systems biology lecture',
    'data science lecture',
    'data science course',
    'statistics lecture',
    'statistics course',
    'applied statistics lecture',
    'bayesian statistics lecture',
    'numerical methods lecture',
    'scientific computing lecture',
    'simulation lecture',
    'modeling lecture',
    'research methods lecture',
    'research methodology',
    'academic writing lecture',
    'dissertation seminar',
    'thesis seminar',
    'graduate seminar course',
    'qualifying exam prep',
    'journal club',
    'research talk',
    'seminar talk',
    'department seminar',
    'candidacy seminar',
    'reading seminar',
    'topics in physics',
    'topics in chemistry',
    'topics in mathematics',
    'advanced topics lecture',
    'special topics lecture',
    'short course',
    'summer school lecture',
    'winter school lecture',
    'bootcamp lecture',
]

# 热门搜索词（每日热门前沿）
CHANNELS = {
    "MIT OpenCourseWare": "UCEBb1b_L6zDS3xTUrIALZOw",
}

# 判断“课程/讲座”的关键词（用于前端粗筛，最终会用 oEmbed 再校验）
GOOD_HINTS = ("lecture", "lectures", "course", "seminar", "university", "college", "professor", "prof.",
              "mit", "stanford", "harvard", "yale", "princeton", "caltech", "berkeley", "oxford",
              "cambridge", "open course", "open university", "semester", "module", "tutorial",
              "class", "lesson", "workshop", "symposium", "colloquium", "keynote", "talk", "review",
              "session", "series", "part", "chapter", "unit", "introduction to", "fundamentals",
              "principles", "methods", "analysis", "theory", "coursework", "curriculum", "syllabus",
              "school of", "department of", "institute of technology", "cohort", "academic",
              "exam", "prep", "grading", "assignment", "problem set", "homework", "study",
              "公开课", "课程", "讲座", "大学")
BAD_HINTS = ("#shorts", "short", "vlog", "reaction", "gameplay", "prank", "training session",
             "tutorial for beginners", "song", "music", "trailer", "movie", "review", "unboxing",
             "reacts", "funny", "meme", "compilation", "tiktok", "#goviral", "#viral", "#fyp",
             "admission", "admissions", "campus", "college admission", "what do you think",
             "subscribe", "giveaway", "promo", "apply now", "enroll", "enrollment", "coaching",
             "tuition", "fee structure", "entrance exam", "cutoff")
BAD_CHANNELS = ("campus", "admission", "coaching", "vlogs", "clips", "shorts", "official music",
                "news", "gossip", "entertainment")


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
    if any(b in channel.lower() for b in BAD_CHANNELS):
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
    # 每个词：先按上传时间排序，再按默认相关度，两个都抓，扩大命中
    for qi, q in enumerate(SEARCH_QUERIES):
        for sp in (None, "CAI%253D"):
            try:
                url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q)
                if sp:
                    url += "&sp=" + sp
                for e in parse_video_entries(get(url)):
                    if e["video_id"] not in seen:
                        e["from_query"] = q
                        seen[e["video_id"]] = e
            except Exception as e:
                print(f"[WARN] course search {q}: {e}", file=sys.stderr)
        if (qi + 1) % 20 == 0:
            print(f"[INFO] searched {qi+1}/{len(SEARCH_QUERIES)} queries, {len(seen)} candidates", file=sys.stderr)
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
    # 候选太多时截断（按出现顺序保留最新的搜索结果），避免 oEmbed 调用爆量
    items = list(seen.items())
    if len(items) > 600:
        items = items[:600]
    kept = {}
    n_bad = n_good = n_meta = 0
    for vid, v in items:
        meta = get_oembed(vid)
        if meta.get("title"):
            v["title"] = meta["title"].replace("\\", "").strip()
            n_meta += 1
        if meta.get("channel"):
            v["channel"] = meta["channel"]
        low = (v.get("title", "") + " " + v.get("channel", "")).lower()
        if any(b in low for b in BAD_HINTS):
            n_bad += 1
            continue
        if any(b in (v.get("channel", "") or "").lower() for b in BAD_CHANNELS):
            n_bad += 1
            continue
        if not any(g in low for g in GOOD_HINTS):
            continue
        n_good += 1
        kept[vid] = v
        time.sleep(0.05)
    print(f"[INFO] after oembed: {n_meta}/{len(items)} got meta, bad={n_bad}, good={n_good}, kept={len(kept)}", file=sys.stderr)
    return kept


def main():
    single = False
    if len(sys.argv) > 1 and sys.argv[1] == "--single":
        single = True
        day_spec = sys.argv[2]
    elif len(sys.argv) > 1:
        day_spec = sys.argv[1]
    else:
        day_spec = dt.datetime.now(dt.timezone.utc).date().isoformat()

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
        if not vid_day:
            continue
        if single:
            if vid_day != day_spec:
                continue
        elif not in_window(vid_day, day_spec):
            print(f"[DBG] out of window: {v['video_id']} day={vid_day} spec={day_spec} title={v['title'][:40]}", file=sys.stderr)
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
    # 如果单日模式下该天没有任何课程，写入空文件，保证页面按日期显示“空”而不是保留旧数据
    if single and not by_day:
        by_day[day_spec] = []
    for d, items in by_day.items():
        out = ROOT / f"{d}.json"
        out.write_text(json.dumps({"date": d, "videos": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] courses {d}: {len(items)} videos -> {out}")
    if not by_day:
        print("[OK] no course videos", file=sys.stderr)

if __name__ == "__main__":
    main()
