---
name: reddit-hub
description: >
  Reddit 社区研究助手：浏览 Subreddit 帖子、搜索帖子、查看帖子详情。
  当用户提到「reddit」「r/」「子版块」「社区讨论」「reddit搜索」「看看reddit上怎么说」
  「reddit上的讨论」「热帖」「subreddit」时使用。
  也适用于用户想了解某个话题在 Reddit 上的讨论热度、查看特定社区的内容、
  搜索 Reddit 帖子、或追踪技术社区对某产品的看法。
  即使用户只是说「帮我看看 Reddit」「reddit 最近在讨论什么」也应触发。
---

# Reddit Hub — 社区讨论研究助手

通过 Reddit 公开数据接口（RSS + JSON API）访问 Subreddit 内容。

## 重要：API 现状

Reddit 在 2025 年中期开始对未认证的 `.json` 端点返回 403。
目前可用的免费访问方式：

| 方式 | 状态 | 说明 |
|------|------|------|
| `old.reddit.com` RSS | ✅ 可用 | Atom XML 格式，支持 hot/new/top 排序 |
| `reddit.com/.json` | ❌ 403 | 已被 Reddit 封锁 |
| Reddit OAuth API | ⚠️ 需注册 | 免费但需创建 App 获取 credentials |

脚本已适配：**优先使用 RSS（稳定可用），JSON API 作为备选（可能 403）**。

## 依赖

```bash
pip install httpx
```

---

## 功能一：浏览 Subreddit 帖子

使用 `scripts/reddit_subreddit.py`，通过 `old.reddit.com` RSS 获取帖子。

```bash
# 查看 r/MachineLearning 热帖
python scripts/reddit_subreddit.py --subreddit MachineLearning --sort hot

# 查看最新帖子
python scripts/reddit_subreddit.py --subreddit LocalLLaMA --sort new --max 15

# 查看本周 Top
python scripts/reddit_subreddit.py --subreddit python --sort top --time week

# 多个 subreddit
python scripts/reddit_subreddit.py --subreddit MachineLearning,artificial,deeplearning

# JSON 输出
python scripts/reddit_subreddit.py --subreddit MachineLearning --json
```

### 参数

| 参数 | 说明 |
|------|------|
| `--subreddit`, `-s` | Subreddit 名称（支持逗号分隔多个） |
| `--sort` | `hot`（默认）、`new`、`top`、`rising`、`controversial` |
| `--time`, `-t` | 时间范围：`hour`、`day`、`week`、`month`、`year`、`all`（默认 `week`，仅 top/controversial 有效） |
| `--max`, `-m` | 返回条数（默认 25，上限 100） |
| `--json` | JSON 格式输出 |

### 输出字段

`title`、`url`（Reddit 帖子链接）、`external_url`（原文链接）、`author`、`score`、`published`、`category`、`summary`（正文预览）。

---

## 功能二：搜索 Reddit 帖子

使用 `scripts/reddit_search.py`，尝试 JSON API 搜索（可能 403），失败则提示用户。

```bash
# 全站搜索
python scripts/reddit_search.py --query "large language model"

# 搜索特定 subreddit
python scripts/reddit_search.py --query "fine tuning" --subreddit LocalLLaMA --sort top

# 搜索最新
python scripts/reddit_search.py --query "rust vs go" --sort new --max 10

# 按时间范围
python scripts/reddit_search.py --query "GPT-4" --time month

# JSON 输出
python scripts/reddit_search.py --query "pytorch" --json
```

### 参数

| 参数 | 说明 |
|------|------|
| `--query`, `-q` | 搜索关键词 |
| `--subreddit`, `-s` | 限定 Subreddit（可选） |
| `--sort` | `relevance`（默认）、`hot`、`top`、`new`、`comments` |
| `--time`, `-t` | `hour`、`day`、`week`、`month`、`year`、`all` |
| `--max`, `-m` | 返回条数（默认 20，上限 100） |
| `--json` | JSON 格式输出 |

> ⚠️ 如果搜索返回 403 错误，脚本会给出明确提示。此时可用 subreddit 浏览作为替代。

---

## 功能三：帖子详情 + 评论

使用 `scripts/reddit_post.py`，尝试获取单个帖子的详情和评论。

```bash
# 查看帖子详情
python scripts/reddit_post.py --url "https://www.reddit.com/r/LocalLLaMA/comments/1kxz7l6/"

# 用帖子 ID
python scripts/reddit_post.py --id 1kxz7l6 --subreddit LocalLLaMA

# 获取评论
python scripts/reddit_post.py --id 1kxz7l6 --subreddit LocalLLaMA --comments --depth 2
```

> ⚠️ 此功能依赖 JSON API，可能因 403 不可用。脚本会返回明确错误信息。

---

## 常用工作流

### 场景 1：了解某技术在 Reddit 的讨论

```bash
# 先浏览相关 subreddit 热帖
python scripts/reddit_subreddit.py --subreddit LocalLLaMA --sort hot --max 10

# 再搜索特定关键词
python scripts/reddit_search.py --query "mixtral" --subreddit LocalLLaMA --sort top --time month
```

### 场景 2：查看多个社区的热门内容

```bash
python scripts/reddit_subreddit.py --subreddit MachineLearning,artificial,datascience --sort hot
```

### 场景 3：追踪最近讨论

```bash
python scripts/reddit_subreddit.py --subreddit python --sort new --time day --max 20
```

### 场景 4：查看特定帖子

```bash
python scripts/reddit_post.py --url "https://www.reddit.com/r/MachineLearning/comments/abc123/"
```

---

## 常用 Subreddit 速查

| 领域 | Subreddit |
|------|-----------|
| AI/ML 综合 | MachineLearning, artificial, deeplearning |
| 本地 LLM | LocalLLaMA |
| AI 研究突破 | singularity |
| 编程 | programming, coding, learnprogramming |
| Python | python, learnpython |
| Rust | rust, learnrust |
| 数据科学 | datascience, datasets |
| Web 开发 | webdev, frontend, javascript |
| DevOps | devops, kubernetes, docker |
| 安全 | netsec, cybersecurity |
| 创业 | startups, Entrepreneur |
| 科技新闻 | technology, tech |
| 产品 | gadgets, hardware |

---

## 注意事项

1. **403 封锁**：Reddit 2025 年起封锁未认证 JSON API，RSS 是目前最稳定的免费访问方式
2. **速率限制**：RSS 请求建议间隔 ≥3 秒，频繁请求会触发临时封锁
3. **帖子内容**：RSS 只提供摘要预览，完整内容需访问 Reddit 页面
4. **搜索限制**：搜索依赖 JSON API，可能不可用；可用 subreddit 浏览 + 关键词筛选作为替代
5. **User-Agent**：所有请求都设置了有意义的 User-Agent 头
