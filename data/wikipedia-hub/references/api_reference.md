# Wikipedia MediaWiki API 参考

## 基本信息

- **基础 URL**: `https://{lang}.wikipedia.org/w/api.php`
- **语言支持**: `en`（英文）、`zh`（中文）、`ja`（日文）、`de`（德文）、`fr`（法文）、`es`（西班牙文）、`ko`（韩文）、`ru`（俄文）、`pt`（葡萄牙文）、`it`（意大利文）、`ar`（阿拉伯文）等
- **认证**: 无需 API Key
- **格式**: JSON (format=json)
- **速率限制**: 无公开限制，但请合理使用

---

## 一、搜索文章

`action=query&list=search`

### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `action` | string | 是 | `query` |
| `list` | string | 是 | `search` |
| `srsearch` | string | 是 | 搜索关键词 |
| `srlimit` | int | 否 | 返回数，默认 10，上限 50 |
| `srprop` | string | 否 | 返回属性：`snippet\|timestamp\|wordcount\|size\|sectiontitle\|sectionsnippet` |
| `format` | string | 是 | `json` |
| `utf8` | int | 是 | `1` |

### 响应结构

```json
{
  "query": {
    "search": [
      {
        "ns": 0,
        "title": "Transformer (machine learning model)",
        "pageid": 12345678,
        "size": 45678,
        "wordcount": 5678,
        "snippet": "A <span class=\"searchmatch\">transformer</span> is a deep learning architecture...",
        "timestamp": "2024-12-01T10:00:00Z",
        "sectiontitle": "Applications in NLP",
        "sectionsnippet": "Transformers are widely used in <span class=\"searchmatch\">transformer</span> based models..."
      }
    ]
  }
}
```

### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `title` | string | 文章标题（空格→下划线为 URL 友好格式） |
| `pageid` | int | 页面 ID |
| `snippet` | string | 搜索结果片段（HTML，含 `<span class="searchmatch">`） |
| `wordcount` | int | 词数 |
| `size` | int | 页面字节数 |
| `timestamp` | string | 最后编辑时间（ISO 8601） |
| `sectiontitle` | string\|null | 匹配章节标题（如有） |
| `sectionsnippet` | string\|null | 匹配章节摘要（如有） |

---

## 二、获取文章内容

### 方法 1：Extracts API

`action=query&prop=extracts`

```text
GET /w/api.php?action=query&prop=extracts&titles=Title&explaintext=1&format=json&utf8=1
```

| 参数 | 说明 |
|------|------|
| `prop` | `extracts` |
| `titles` | 文章标题 |
| `pageids` | 页面 ID（与 titles 二选一） |
| `explaintext` | `1` = 纯文本，`0` = HTML |
| `exintro` | `1` = 仅简介（前几段） |
| `exlimit` | 最大返回数 |

### 方法 2：Parse API

`action=parse`

用于获取特定章节内容：

```text
GET /w/api.php?action=parse&page=Title&section=0&prop=text&format=json&utf8=1
```

| 参数 | 说明 |
|------|------|
| `page` | 页面标题 |
| `section` | 章节索引（0 = 首段前导内容, 1+ = 各个章节） |
| `prop` | `text\|sections` |
| `section` 不指定时返回 `sections` 列表（含各章节 line/index/level 信息） |

---

## 三、更多端点

| 端点 | 用途 |
|------|------|
| `action=query&prop=info` | 页面基础信息（长度、最后编辑等） |
| `action=query&generator=search` | 带生成器的搜索结果 |
| `action=query&prop=categories` | 页面分类 |
| `action=query&prop=links` | 页面内部链接 |
| `action=query&prop=revisions` | 编辑历史 |
| `action=query&meta=siteinfo` | 站点信息 |

---

## 四、注意事项

1. **`explaintext=1`**：返回纯文本（推荐用于 LLM 处理），`0` 返回 HTML
2. **搜索查询语言**: 支持自然语言搜索，不支持专有查询语法
3. **搜索结果限制**: `srlimit` 最大 50，翻页需用 `sroffset`
4. **重定向**: Wikipedia 有重定向页面，API 默认跟随
5. **消歧义**: 某些标题可能有消歧义页面（如 "Transformer (disambiguation)"），搜索结果会包含多个条目
