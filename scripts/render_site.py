# -*- coding: utf-8 -*-
from pathlib import Path
import json, html
ROOT=Path(__file__).resolve().parent.parent
days=sorted([p.stem for p in ROOT.glob("20*.json")],reverse=True)
blocks=[]
for day in days[:30]:
    d=json.loads((ROOT/f"{day}.json").read_text(encoding="utf-8"))
    vids=d.get("videos",[])
    if not vids: continue
    lis="".join(f'<li><a href="{html.escape(v["url"])}" target="_blank">{html.escape(v["title"])}</a></li>' for v in vids)
    blocks.append(f'<h2>{day}</h2><ul>{lis}</ul>')
page="<!DOCTYPE html><html lang=zh-CN><head><meta charset=utf-8><title>每日YouTube课程视频</title><style>body{font-family:Microsoft YaHei,sans-serif;max-width:860px;margin:0 auto;padding:24px;background:#f5f7fb;color:#1f2937;line-height:1.8}h1{color:#14213d}h2{color:#14213d}a{color:#2563eb;text-decoration:none}a:hover{text-decoration:underline}li{margin:6px 0}</style></head><body><h1>每日 YouTube 大学/研究生课程视频</h1><p>每天自动抓取新发布的课程类视频，只列标题和完整链接。</p>"+("".join(blocks) or "<p>暂无数据</p>")+"</body></html>"
(ROOT/"index.html").write_text(page,encoding="utf-8")
