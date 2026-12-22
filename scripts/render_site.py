# -*- coding: utf-8 -*-
"""把 site/*.json 渲染成可静态托管的页面（GitHub Pages）。"""
from __future__ import annotations

import datetime as dt
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def render_index() -> Path:
    days = sorted([p.stem for p in SITE.glob("20*.json")], reverse=True)
    blocks = []
    for day in days[:14]:
        data = json.loads((SITE / f"{day}.json").read_text(encoding="utf-8"))
        posts = sorted(data.get("posts", []), key=lambda x: (x.get("score", 0), x.get("comments", 0)), reverse=True)[:20]
        if not posts:
            continue
        items = []
        for p in posts:
            meta = f'{esc(p.get("platform",""))}'
            if p.get("score"):
                meta += f' · ▲{p.get("score",0)}'
            if p.get("comments"):
                meta += f' · {p.get("comments",0)} 评论'
            items.append(
                f'<li><a href="{esc(p.get("url",""))}" target="_blank" rel="noreferrer">{esc(p.get("title",""))}</a>'
                f'<span class="meta">{meta}</span></li>'
            )
        blocks.append(f'<section><h2>{day}</h2><ol>{"".join(items)}</ol></section>')
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>每日国外热帖</title>
<style>
body{{font-family:"Microsoft YaHei",system-ui,sans-serif;max-width:860px;margin:0 auto;padding:24px;background:#f5f7fb;color:#1f2937;line-height:1.7}}
h1{{color:#14213d}} h2{{color:#14213d;margin-top:26px}}
section{{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:14px 20px;margin-bottom:14px}}
li{{margin:6px 0}} .meta{{color:#64748b;font-size:13px;margin-left:8px}}
a{{color:#2563eb;text-decoration:none}} a:hover{{text-decoration:underline}}
</style></head><body>
<h1>每日国外热帖（GitHub Actions 自动抓取）</h1>
<p>每天定时从 Reddit / Hacker News / Lobsters / YouTube 抓取热帖，按热度排序。完整数据在仓库 site/ 目录。</p>
{''.join(blocks) or '<p>暂无数据</p>'}
</body></html>"""
    out = SITE / "index.html"
    out.write_text(page, encoding="utf-8")
    return out


if __name__ == "__main__":
    print("[OK]", render_index())
