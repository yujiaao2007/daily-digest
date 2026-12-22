# -*- coding: utf-8 -*-
from pathlib import Path
import json, html
ROOT=Path(__file__).resolve().parent.parent
days=sorted([p.stem for p in ROOT.glob("20*.json")],reverse=True)
blocks=[]
for day in days[:60]:
    d=json.loads((ROOT/f"{day}.json").read_text(encoding="utf-8"))
    vids=d.get("videos",[])
    if not vids: continue
    vids=sorted(vids,key=lambda x:(x.get("published") or "", x.get("title","")),reverse=True)
    lis="".join(f'<li><span class="course">【{html.escape(v.get("course") or "YouTube")}】</span><a href="{html.escape(v["url"])}" target="_blank">{html.escape(v["title"])}</a><span class="time">{html.escape((v.get("published") or "")[:16].replace("T"," "))}</span></li>' for v in vids)
    blocks.append(f'<section><h2>{day}</h2><ul>{lis}</ul></section>')
page="""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>每日 YouTube 大学课程视频</title><style>
body{font-family:"Microsoft YaHei",sans-serif;max-width:920px;margin:0 auto;padding:24px;background:#f5f7fb;color:#1f2937;line-height:1.75}
h1{color:#14213d} h2{color:#14213d;margin-top:24px} section{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:8px 18px;margin-bottom:12px}
a{color:#2563eb;text-decoration:none} a:hover{text-decoration:underline} li{margin:6px 0;font-size:14px}
.course{font-weight:700;color:#7c3aed;margin-right:6px} .time{color:#64748b;font-size:12px;margin-left:8px}
</style></head><body><h1>每日 YouTube 大学 / 研究生课程视频</h1><p>按发布日期分组；每条标明【课程/频道】和完整视频链接。只保留课程和大学讲座，过滤 K-12 与直播回放。</p>""" + (''.join(blocks) or '<p>暂无数据</p>') + '</body></html>'
(ROOT/"index.html").write_text(page,encoding="utf-8")
