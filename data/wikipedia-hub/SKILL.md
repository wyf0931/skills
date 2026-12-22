---
name: wikipedia-hub
description: >
  Wikipedia 百科搜索与内容阅读：搜索百科文章、查看页面内容（含章节）、支持多语言。
  当用户提到「wikipedia」「wiki」「百科」「维基百科」「维基」「查一下XXX是什么」
  「XX的定义」「XX的历史背景」「搜索百科」时使用。
  也适用于用户需要查找某个概念、人物、技术、事件的百科介绍，
  包括需要跨语言搜索（英文/中文/日文等）或需要查看文章详细内容时。
  即使用户说「帮我查查维基上怎么说」「百科上关于XX的介绍」「wiki一下」也应触发。
---

# Wikipedia Hub — 百科搜索与阅读

通过 MediaWiki API 搜索和阅读 Wikipedia 百科文章。
无需 API Key，完全免费，支持多语言。

## 依赖

```bash
pip install httpx
```

---

## 功能一：搜索百科文章

使用 `scripts/wiki_search.py`，通过 MediaWiki `action=query&list=search` API 搜索。

```bash
# 英文搜索（默认）
python scripts/wiki_search.py --query "transformer"

# 中文搜索
python scripts/wiki_search.py --query "深度学习" --lang zh

# 日文搜索
python scripts/wiki_search.py --query "機械学習" --lang ja

# 指定返回数量
python scripts/wiki_search.py --query "machine learning" --max 5

# JSON 输出
python scripts/wiki_search.py --query "attention mechanism" --json
```

### 参数

| 参数 | 说明 |
|------|------|
| `--query`, `-q` | 搜索关键词（必填） |
| `--lang`, `-l` | 语言版本：`en`（默认）、`zh`、`ja`、`de`、`fr`、`es`、`ko` 等 |
| `--max`, `-m` | 返回条数（默认 10，上限 50） |
| `--json` | JSON 格式输出 |

### 输出字段

`title`（文章标题）、`url`（百科链接）、`snippet`（摘要片段，已去 HTML 标签）、`word_count`（词数）、`size`（字节数）、`timestamp`（最后编辑时间）、`page_id`、`section_title`（匹配章节标题，如有）、`section_snippet`（匹配章节摘要，如有）。

---

## 功能二：查看文章内容

使用 `scripts/wiki_page.py`，获取文章的完整内容或特定章节。

```bash
# 查看文章摘要（前几段）
python scripts/wiki_page.py --title "Transformer (deep learning architecture)"

# 查看文章简介
python scripts/wiki_page.py --title "深度学习" --lang zh

# 查看完整内容
python scripts/wiki_page.py --title "Attention" --full

# 查看特定章节
python scripts/wiki_page.py --title "Machine learning" --section History

# 查看前 10 段（默认）
python scripts/wiki_page.py --title "Python" --max-paragraphs 5

# 按页面 ID 查看
python scripts/wiki_page.py --page-id 12345678

# JSON 输出
python scripts/wiki_page.py --title "Rust" --full --json
```

### 参数

| 参数 | 说明 |
|------|------|
| `--title` | 文章标题（与 `--page-id` 二选一） |
| `--page-id` | 页面 ID（与 `--title` 二选一） |
| `--lang`, `-l` | 语言版本（默认 `en`） |
| `--full` | 获取完整正文（默认只获取简介） |
| `--section` | 获取特定章节（大小写不敏感，支持部分匹配） |
| `--max-paragraphs`, `-m` | 最大段落数（默认 10，--full 模式下忽略此限制） |
| `--json` | JSON 格式输出 |

### 输出字段

`title`、`url`、`page_id`、`extract`（正文段落数组）、`total_paragraphs`、`section`（章节名，如指定）、`lang`。

---

## 功能三：文章摘要（快速概览）

```bash
# 快速查看概念简介
python scripts/wiki_page.py --title "Large language model"

# 获取前几段作为概述
python scripts/wiki_page.py --title "Quantum computing" --max-paragraphs 3
```

---

## 常用工作流

### 场景 1：查概念定义

```bash
# 先搜索确认文章
python scripts/wiki_search.py --query "attention mechanism"

# 再查看文章简介
python scripts/wiki_page.py --title "Attention (machine learning)"
```

### 场景 2：中英双语查

```bash
# 英文查
python scripts/wiki_page.py --title "Reinforcement learning" --max-paragraphs 3

# 中文查
python scripts/wiki_page.py --title "强化学习" --lang zh --max-paragraphs 3
```

### 场景 3：查阅历史背景

```bash
python scripts/wiki_page.py --title "History of artificial intelligence" --full
```

### 场景 4：技术对比

```bash
python scripts/wiki_page.py --title "Python" --section "Design philosophy"
python scripts/wiki_page.py --title "Rust" --section "Design principles"
```

---

## API 端点参考

完整文档见 `references/api_reference.md`。

| 端点 | 用途 |
|------|------|
| `GET {lang}.wikipedia.org/w/api.php?action=query&list=search` | 搜索文章 |
| `GET {lang}.wikipedia.org/w/api.php?action=query&prop=extracts` | 获取文章正文 |
| `GET {lang}.wikipedia.org/w/api.php?action=parse` | 解析页面内容 |

### 支持的语言

`en`（英文）、`zh`（中文）、`ja`（日文）、`de`（德文）、`fr`（法文）、`es`（西班牙文）、`ko`（韩文）、`ru`（俄文）、`pt`（葡萄牙文）、`it`（意大利文）、`ar`（阿拉伯文）等。

---

## 注意事项

1. **无速率限制**：MediaWiki API 无需 Key，无公开速率限制，但请勿过度频繁请求
2. **搜索结果**：搜索返回的是匹配段落片段，完整内容需用 `wiki_page.py` 获取
3. **HTML 标签**：搜索结果的 snippet 包含 `<span class="searchmatch">` 标签，脚本已自动清理
4. **章节匹配**：`--section` 参数支持部分匹配，如 "History" 可匹配 "History and background"
5. **中文搜索**：中文搜索性能良好，支持简繁体
6. **页面 URL**：URL 中的空格会被替换为下划线，这是 Wikipedia 的约定
