# -*- coding: utf-8 -*-
import re, json, urllib.request
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
def get(u,t=25):
    return urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept-Language":"en-US,en;q=0.9"}),timeout=t).read().decode("utf-8","ignore")
url="https://www.youtube.com/playlist?list=UUEBb1b_L6zDS3xTUrIALZOw"
try:
    html=get(url); print("[PROBE] len",len(html), flush=True)
    print("[PROBE] api_key", bool(re.search(r'"INNERTUBE_API_KEY":"([^"]+)"',html)), flush=True)
    print("[PROBE] client_version", (re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"',html) or [None,None])[1] if re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"',html) else None, flush=True)
    print("[PROBE] videoIds", len(set(re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"',html))), flush=True)
    print("[PROBE] continuations", len(re.findall(r'"continuationCommand":\{"token":"([^"]+)"',html)), flush=True)
    print("[PROBE] publishedTimeText", html.count("publishedTimeText"), flush=True)
    print("[PROBE] sample", re.findall(r'"publishedTimeText":\{"simpleText":"([^"]+)"',html)[:5], flush=True)
except Exception as e:
    print("[PROBE] ERR", repr(e), flush=True)
