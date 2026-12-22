---
name: hackernews-hub
description: >
  Hacker News 技术新闻研究助手：搜索 HN 帖子/评论/Show HN/Ask HN、获取热门故事排行、
  查看帖子详情与完整评论树、查用户 profile。
  当用户提到「hacker news」「HN」「技术新闻」「科技资讯」「show hn」「ask hn」
  「HN热帖」「HN排名」「ycombinator」「hackernews」时使用。
  也适用于用户想搜索技术讨论、追踪产品发布、查看开发者社区对某话题的看法、
  查找招聘信息、或了解某技术在 HN 上的讨论热度时。
  即使用户只是说「帮我看看 HN 上有什么」「HN 最近在讨论什么」「查下这个技术在 HN 的评价」也应触发。
---

# HackerNews Hub — 技术新闻研究助手

通过两个免费公开 API（Algolia + Firebase）提供完整的 Hacker News 数据访问。

- **搜索/筛选/评论树** → Algolia API（全文搜索、标签过滤、时间范围）
- **实时热门/用户/单条数据** → Firebase API（Top/Best/New 排行、用户 Profile）

两个 API 均无需 API Key，无速率限制。

## 依赖

```bash
pip install httpx
```

脚本位于 `scripts/`，均可独立运行。

---

## 功能一：搜索 HN

使用 `scripts/hn_search.py`，底层调用 Algolia Search API。

```bash
# 基本搜索（按相关度）
python scripts/hn_search.py --query "vector database"

# 按时间排序（最新优先）
python scripts/hn_search.py --query "openai" --sort date

# 仅搜索 Show HN
python scripts/hn_search.py --query "CLI tool" --tag show_hn

# 搜索评论
python scripts/hn_search.py --query "rust is better" --tag comment

# 按作者搜索
python scripts/hn_search.py --query "" --author pg --tag story

# 筛选高赞帖子（≥100 points）
python scripts/hn_search.py --query "LLM" --min-points 100

# 时间范围筛选（最近7天）
python scripts/hn_search.py --query "funding" --days 7

# 组合过滤
python scripts/hn_search.py --query "database" --tag story --min-points 50 --days 30

# JSON 输出（方便管道处理）
python scripts/hn_search.py --query "kubernetes" --json
```

### 搜索参数速查

| 参数 | 说明 |
|------|------|
| `--query` | 搜索关键词，支持 Algolia 高级语法：`"精确短语"`、`-排除`、`前缀*` |
| `--sort` | `relevance`（默认）或 `date`（按时间降序） |
| `--tag` | `story`、`comment`、`ask_hn`、`show_hn`、`job`、`poll`、`front_page` |
| `--author` | 按用户名过滤 |
| `--min-points` | 最低点赞数 |
| `--min-comments` | 最低评论数 |
| `--days` | 最近 N 天 |
| `--max` | 返回条数（默认 20，上限 50） |
| `--page` | 分页（从 0 开始） |
| `--json` | JSON 格式输出 |

### 输出字段

每条结果包含：`title`、`url`（原文链接）、`hn_url`（HN 讨论）、`author`、`points`、`num_comments`、`created_at`、`type`、`snippet`（摘要/评论文本）。

---

## 功能二：帖子详情 + 评论树

使用 `scripts/hn_item.py`，一个命令获取帖子信息和完整评论树。

```bash
# 查看帖子详情
python scripts/hn_item.py --id 8863

# 帖子详情 + 评论树（递归展开）
python scripts/hn_item.py --id 8863 --comments

# 限制评论展开深度
python scripts/hn_item.py --id 8863 --comments --depth 3

# JSON 输出
python scripts/hn_item.py --id 8863 --comments --json
```

评论树通过 Algolia 的 `/items/{id}` 端点一次性获取，无需递归请求。

### 输出示例

```
📰 My YC app: Dropbox - Throw away your USB drive
👤 dhouston | ⬆ 111 points | 💬 71 comments | 📅 2007-04-07
🔗 http://www.getdropbox.com/u/2/screencast.html

💬 评论 (Top 5 / 71 total):
  [1] norvig (2007-08-24): Aw shucks, guys ...
    └─ [1.1] user1: ...
    └─ [1.2] user2: ...
  [2] another_user: ...
```

---

## 功能三：热门排行

使用 `scripts/hn_stories.py`，底层调用 Firebase API 获取实时排行。

```bash
# Top 热帖（首页）
python scripts/hn_stories.py --type top --max 20

# Best 精选（历史最佳）
python scripts/hn_stories.py --type best --max 10

# New 最新
python scripts/hn_stories.py --type new --max 15

# Ask HN
python scripts/hn_stories.py --type ask --max 10

# Show HN
python scripts/hn_stories.py --type show --max 10

# Job 招聘
python scripts/hn_stories.py --type job --max 10

# JSON 输出
python scripts/hn_stories.py --type top --max 5 --json
```

每个故事包含：`id`、`title`、`url`、`by`（作者）、`score`、`descendants`（评论数）、`time`。

---

## 功能四：用户 Profile

使用 `scripts/hn_user.py`，查看 HN 用户信息。

```bash
# 查看用户 profile
python scripts/hn_user.py --user pg

# 包含最近提交内容
python scripts/hn_user.py --user dang --with-submissions --max-submissions 10
```

输出：`id`、`karma`、`created`（注册时间）、`about`（自我介绍）、`submitted`（提交列表）。

---

## 常用工作流

### 场景 1：追踪某技术的讨论热度

```bash
# 搜索最近 30 天关于 Rust 的热帖
python scripts/hn_search.py --query "rust" --tag story --min-points 50 --days 30

# 找到感兴趣的帖子后，拉取评论树
python scripts/hn_item.py --id <objectID> --comments
```

### 场景 2：查看今日 HN 热门

```bash
python scripts/hn_stories.py --type top --max 20
```

### 场景 3：查看 Show HN 新项目

```bash
python scripts/hn_search.py --query "" --tag show_hn --sort date --days 7
```

### 场景 4：竞品/品牌监控

```bash
python scripts/hn_search.py --query "vercel" --tag story --days 30 --min-points 10
```

---

## API 端点参考

完整 API 文档见 `references/api_reference.md`。

### Algolia（搜索）

| 端点 | 用途 |
|------|------|
| `GET hn.algolia.com/api/v1/search` | 按相关度搜索 |
| `GET hn.algolia.com/api/v1/search_by_date` | 按时间搜索 |
| `GET hn.algolia.com/api/v1/items/{id}` | 获取帖子 + 评论树 |

### Firebase（实时数据）

| 端点 | 用途 |
|------|------|
| `GET hacker-news.firebaseio.com/v0/item/{id}.json` | 获取单条 item |
| `GET hacker-news.firebaseio.com/v0/user/{id}.json` | 获取用户 |
| `GET hacker-news.firebaseio.com/v0/topstories.json` | Top 500 |
| `GET hacker-news.firebaseio.com/v0/beststories.json` | Best 500 |
| `GET hacker-news.firebaseio.com/v0/newstories.json` | Newest 500 |
| `GET hacker-news.firebaseio.com/v0/askstories.json` | Ask HN |
| `GET hacker-news.firebaseio.com/v0/showstories.json` | Show HN |
| `GET hacker-news.firebaseio.com/v0/jobstories.json` | Job posts |

---

## 注意事项

1. **无速率限制**：两个 API 均无需 Key，也没有严格的速率限制，但请勿滥用
2. **评论树**：推荐用 Algolia `/items/{id}` 一次获取整棵评论树，Firebase 需要逐条请求
3. **时区**：Algolia 返回 UTC 时间戳，Firebase 返回 Unix 时间戳
4. **HTML 文本**：评论/帖子正文是 HTML 格式，脚本已做文本清理
5. **数据延迟**：Algolia 索引可能有几分钟延迟，Firebase 是近实时的
