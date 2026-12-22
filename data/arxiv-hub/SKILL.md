---
name: arxiv-hub
description: ArXiv学术研究助手：论文搜索、分类速查、全文阅读。当用户提到「搜索论文」「arxiv」「学术论文」「文献调研」「查找论文」「阅读论文」「arxiv 搜索」「论文摘要」「AI论文」「ML论文」「cvpr」「neurips」「iclr」时使用。也适用于用户需要查找特定作者、特定会议论文、按分类筛选论文、下载论文全文、或使用trafilatura提取markdown版本时。即使只是说「找篇关于XXX的论文」「查下最新的transformer论文」也应触发。
---

# ArXiv Hub - 学术论文研究助手

一个高效的 ArXiv 学术论文搜索和阅读工具。

## 核心功能

### 1. 论文搜索

使用 `scripts/search_arxiv.py` 搜索 ArXiv 论文。

**依赖要求：**
```bash
# 安装 httpx（用于 API 请求）
pip install httpx
```

**基本用法：**
```bash
python scripts/search_arxiv.py --query "transformer architecture" --max 5
```

**按分类搜索：**
```bash
python scripts/search_arxiv.py --query "attention" --category cs.CL --max 10
```

**按作者搜索：**
```bash
python scripts/search_arxiv.py --query "au:hinton" --max 10
```

**按标题搜索：**
```bash
python scripts/search_arxiv.py --query "ti:large language models" --max 10
```

**布尔组合：**
```bash
python scripts/search_arxiv.py --query "(ti:transformer OR ti:attention) AND cat:cs.AI" --max 10
```

**按相关性排序：**
```bash
python scripts/search_arxiv.py --query "reinforcement learning" --sort relevance --max 10
```

**按提交日期排序（最新）：**
```bash
python scripts/search_arxiv.py --query "diffusion models" --sort submittedDate --order descending --max 10
```

### 2. 分类速查

常用 ArXiv 分类（来自 `references/categories.json`）：

```
cs.AI   人工智能        cs.CL   计算语言学      cs.CV   计算机视觉
cs.LG   机器学习        cs.IR   信息检索        cs.NE   神经进化
cs.RO   机器人学        cs.SE   软件工程        cs.DB   数据库
cs.CR   密码学          stat.ML 机器学习(统计)  math.OC 优化与控制
```

### 3. 全文阅读

**使用 trafilatura 提取 Markdown：**

确保已安装 trafilatura：
```bash
# 方法 1: 使用 uv（推荐）
uv tool install trafilatura

# 方法 2: 使用 pip
pip install trafilatura
```

提取论文为 Markdown：
```bash
trafilatura -u https://arxiv.org/html/2605.29950v1 --markdown --precision --links --images --formatting
```

或者使用 skill 内的脚本（如果存在）：
```bash
python scripts/extract_markdown.py --arxiv-id 2605.29950v1 --output /path/to/output.md
```

## 搜索语法详解

### 字段限定符

- `all:keyword` - 全字段搜索（默认）
- `ti:keyword` - 标题搜索
- `au:author` - 作者搜索
- `abs:keyword` - 摘要搜索
- `cat:category` - 分类搜索

### 布尔运算符

- `AND` - 逻辑与
- `OR` - 逻辑或
- `NOT` - 逻辑非

示例：
```
(ti:attention OR ti:transformer) AND cat:cs.CV AND NOT review
```

### 排序选项

- `relevance` - 相关度（默认）
- `lastUpdatedDate` - 最后更新日期
- `submittedDate` - 提交日期

### 排序方向

- `descending` - 降序（默认）
- `ascending` - 升序

## 论文信息字段

搜索结果包含以下信息：

- `title` - 论文标题
- `arxiv_id` - ArXiv ID（如 2401.00001v1）
- `authors` - 作者列表
- `summary` - 摘要
- `published` - 提交日期
- `updated` - 最后更新日期
- `categories` - 所有分类
- `primary_category` - 主分类
- `pdf_url` - PDF 下载链接
- `html_url` - HTML 版本链接（如有）
- `comment` - 备注（如会议信息）
- `journal_ref` - 期刊引用
- `doi` - DOI

## 工作流程示例

### 场景 1：搜索最新论文

```bash
# 查找最新 10 篇关于 diffusion models 的论文
python scripts/search_arxiv.py --query "diffusion models" --sort submittedDate --order descending --max 10
```

### 场景 2：查找特定作者

```bash
# 查找 Geoffrey Hinton 的论文
python scripts/search_arxiv.py --query "au:hinton" --max 10
```

### 场景 3：按分类筛选

```bash
# 查找计算机视觉（cs.CV）领域的 transformer 论文
python scripts/search_arxiv.py --query "transformer" --category cs.CV --max 10
```

### 场景 4：提取论文全文

```bash
# 提取论文为 Markdown 格式
trafilatura -u https://arxiv.org/html/2605.29950v1 --markdown --precision --links --images --formatting > paper.md
```

## API 参考

**ArXiv API 端点：**
```
https://export.arxiv.org/api/query
```

**支持参数：**
- `search_query` - 搜索表达式
- `id_list` - ArXiv ID 列表（逗号分隔）
- `max_results` - 最大返回数（默认 10，上限 100）
- `start` - 分页偏移（默认 0）
- `sortBy` - 排序字段
- `sortOrder` - 排序方向

**返回格式：** Atom XML

## 注意事项

1. **速率限制**：ArXiv API 没有严格的速率限制，但建议每次请求间隔 1 秒以上
2. **结果数量**：单次请求最多返回 100 条结果
3. **HTML 版本**：2018 年后的论文通常有 HTML 版本，可以直接用 trafilatura 提取
4. **中文字符**：搜索中文关键词时可能效果不佳，建议使用英文