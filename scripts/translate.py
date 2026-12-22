# -*- coding: utf-8 -*-
"""可选：调用大模型把当天帖子标题翻成中文，写回 site/YYYY-MM-DD.json。"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

# 兼容 OpenAI 风格接口（DeepSeek 等），用环境变量 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
KEY = os.environ.get("LLM_API_KEY", "")
MODEL = os.environ.get("LLM_MODEL", "deepseek-chat")


def call(prompt: str) -> str:
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
    }).encode("utf-8")
    req = urllib.request.Request(
        BASE + "/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.loads(r.read().decode("utf-8"))
    return j["choices"][0]["message"]["content"].strip()


def main() -> int:
    day = sys.argv[1]
    p = SITE / f"{day}.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    posts = data.get("posts", [])
    if not KEY or not posts:
        print("[SKIP] translate: 无 LLM_API_KEY 或没有帖子")
        return 0
    for post in posts:
        title = post.get("title", "")
        if not title:
            continue
        try:
            post["title_zh"] = call(f"把下面这条英文帖子的标题翻译成简短自然的中文，只输出中文译文：\n{title}")
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] translate {title[:30]}: {e}", file=sys.stderr)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] translated {len(posts)} posts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
