# 每日国外热帖（GitHub Actions 版）

不用翻墙：GitHub 的云端服务器在墙外，替你定时抓 Reddit / Hacker News / Lobsters / YouTube，把每天的结果写进仓库，你在国内正常打开 GitHub Pages 就能看。

## 你要做的（一次性，约 10 分钟）

1. 在 GitHub 网页上新建一个仓库，名字随意，例如 `daily-digest`，**Public 或 Private 都行**。
2. 把本目录（`github-daily-digest`）里的全部文件上传到这个仓库：
   - 最简单：在仓库页面点 **Add file → Upload files**，把 `.github`、`scripts`、`README.md` 拖进去。注意 `.github` 是隐藏文件夹，用 Git 客户端（GitHub Desktop）提交更稳。
   - 或者在本机用 git：`git init → git add . → git commit → git remote add origin ... → git push`（本机没外网时 push 可能失败，可在网页上传）。
3. 进入仓库 **Settings → Pages**：Source 选 `Deploy from a branch`，Branch 选 `main` / 根目录，保存。
   - 之后你的日报地址就是：`https://<你的用户名>.github.io/<仓库名>/`
4. 进入 **Actions** 标签，允许 workflows；点 `daily-digest` → **Run workflow** 手动跑一次，验证能抓到数据。

之后它每天 UTC 0 点（北京时间早上 8 点）自动跑一次；你也可以随时在 Actions 里点 Run workflow。

## 文件说明

- `scripts/fetch_digest.py`：抓 Reddit（top/day.json）、Hacker News（Algolia API）、Lobsters（当日热帖）、YouTube 频道 RSS，写入 `site/YYYY-MM-DD.json`
- `scripts/translate.py`：可选，把标题翻成中文（需要仓库 Secret 里配置 `LLM_API_KEY`，DeepSeek 等 OpenAI 兼容接口；不配就跳过）
- `scripts/render_site.py`：把 `site/*.json` 渲染成 `site/index.html`
- `.github/workflows/daily.yml`：定时任务（每天 UTC 0 点 + 手动触发），抓取 → 翻译（可选）→ 渲染 → 提交回仓库
- `site/`：生成的每日数据与页面

## 可选：让它每天给你发邮件

在 workflow 里加一个 `actions` 发邮件的 step（SMTP 授权码放 Secrets），或者订阅 GitHub Pages 的更新 RSS。需要的话我可以补。
