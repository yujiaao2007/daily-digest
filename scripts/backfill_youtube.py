# -*- coding: utf-8 -*-
import re, json, time, urllib.request, urllib.parse, datetime as dt, sys, html
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
def get(u,t=25):
    return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept-Language":"en-US,en;q=0.9"}),timeout=t).read().decode("utf-8","ignore")
def post_json(url, payload, headers):
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers=headers,method="POST")
    return urllib.request.urlopen(req,timeout=30).read().decode("utf-8","ignore")

def parse_playlist_videos(html_text):
    out=[]; seen=set()
    for m in re.finditer(r'"videoId":\s*"([A-Za-z0-9_-]{11})"', html_text):
        vid=m.group(1)
        if vid in seen: continue
        chunk=html_text[m.end():m.end()+8000]
        mt=re.search(r'"title":\s*\{\s*"runs":\s*\[\s*\{\s*"text":"([^"]+)"', chunk)
        if not mt: continue
        seen.add(vid)
        out.append({"video_id":vid,"title":html.unescape(mt.group(1)),"channel":""})
    return out

def get_published(video_id):
    try:
        h=get(f"https://www.youtube.com/watch?v={video_id}")
        m=re.search(r'"publishDate":"([^"]+)"',h) or re.search(r'"uploadDate":"([^"]+)"',h)
        return m.group(1) if m else ""
    except Exception: return ""

def backfill_channel(cid, start_date, end_date):
    uploads = "UU"+cid[2:] if cid.startswith("UC") else cid
    url=f"https://www.youtube.com/playlist?list={uploads}"
    h=get(url)
    api_key=re.search(r'"INNERTUBE_API_KEY":"([^"]+)"',h).group(1)
    cv=re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"',h)
    cv=cv.group(1) if cv else "2.20261221.00.00"
    videos=parse_playlist_videos(h)
    print("[BACKFILL] initial videos", len(videos), file=sys.stderr)
    # paginate via innertube browse continuation
    token=re.search(r'"continuationCommand":\{"token":"([^"]+)"',h)
    last_old=0
    pages=0
    while token and pages < 30:
        pages+=1
        payload={"context":{"client":{"clientName":"WEB","clientVersion":cv,"hl":"en","gl":"US"}},"continuation":token.group(1)}
        resp=post_json(f"https://www.youtube.com/youtubei/v1/browse?key={api_key}",payload,{"User-Agent":UA,"Content-Type":"application/json","Accept-Language":"en-US,en;q=0.9"})
        page_vids=parse_playlist_videos(resp)
        print("[BACKFILL] resp bytes", len(resp), "page vids", len(page_vids), "videoId count", resp.count('"videoId"'), file=sys.stderr)
        if not page_vids:
            i=resp.find('videoId'); print("[BACKFILL] resp snippet", resp[max(0,i-200):i+300].replace(chr(10),' ')[:500], file=sys.stderr)
        if not page_vids: break
        videos += page_vids
        token=re.search(r'"continuationCommand":\{"token":"([^"]+)"',resp)
        # stop if we already passed start_date significantly: check published of last few (expensive)
        print(f"[BACKFILL] {cid} page {pages} vids={len(videos)}", flush=True)
    # get dates for all, stop when older than start
    out=[]
    for v in videos:
        pub=get_published(v["video_id"])
        if not pub: continue
        try: d=dt.datetime.fromisoformat(pub.replace("Z","+00:00")).astimezone(dt.timezone.utc).date().isoformat()
        except Exception: continue
        if start_date <= d <= end_date:
            out.append({"course":v["channel"] or "YouTube","title":v["title"],"url":f"https://www.youtube.com/watch?v={v['video_id']}","published":pub,"date":d})
    return out

if __name__=="__main__":
    start="2026-12-01"; end="2026-12-22"
    res=backfill_channel("UCEBb1b_L6zDS3xTUrIALZOw",start,end)
    print("[BACKFILL] total",len(res))
    by={}
    for x in res: by.setdefault(x["date"],[]).append(x)
    for d,items in by.items():
        open(f"{d}.json","w",encoding="utf-8").write(json.dumps({"date":d,"videos":items},ensure_ascii=False,indent=2))
        print("[BACKFILL] wrote",d,len(items))
