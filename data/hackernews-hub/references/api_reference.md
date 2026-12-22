# Hacker News API 完整参考

## 一、Algolia Search API

基础 URL: `https://hn.algolia.com/api/v1`

### 搜索端点

| 端点 | 用途 |
|------|------|
| `GET /search` | 按相关度排序搜索 |
| `GET /search_by_date` | 按时间降序搜索 |
| `GET /items/{id}` | 获取帖子 + 完整评论树 |
| `GET /users/{username}` | 获取用户（Algolia 索引） |

### 搜索参数

| 参数 | 类型 | 说明 |
|------|------|------|
| `query` | string | 搜索关键词。支持高级语法：`"精确短语"`、`-排除`、`前缀*` |
| `tags` | string | 标签过滤。可选: `story`、`comment`、`ask_hn`、`show_hn`、`job`、`poll`、`front_page`。支持组合: `story,author_pg` (AND)，`(story,comment)` (OR) |
| `numericFilters` | string | 数值过滤。字段: `points`、`num_comments`、`created_at_i`(Unix)。如 `points>100,created_at_i>1700000000` |
| `hitsPerPage` | int | 每页条数，默认 20，上限 1000 |
| `page` | int | 页码，从 0 开始 |

### 搜索响应

```json
{
  "hits": [{
    "objectID": "12345",
    "title": "Story Title",
    "url": "https://example.com",
    "author": "username",
    "points": 123,
    "num_comments": 45,
    "created_at": "2024-06-01T12:00:00.000Z",
    "created_at_i": 1717233600,
    "story_text": null,
    "comment_text": null,
    "_tags": ["story", "author_username", "story_12345"]
  }],
  "nbHits": 1000,
  "page": 0,
  "nbPages": 50,
  "hitsPerPage": 20
}
```

### Items 端点响应

`GET /items/{id}` 返回帖子 + 嵌套评论树（`children` 数组递归展开）。

---

## 二、Firebase Official API

基础 URL: `https://hacker-news.firebaseio.com/v0`

### Items

`GET /item/{id}.json`

所有类型（story、comment、job、poll、pollopt）共用此端点。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 唯一 ID |
| type | string | `job`/`story`/`comment`/`poll`/`pollopt` |
| by | string | 作者用户名 |
| time | int | 创建时间 (Unix) |
| text | string | 正文 (HTML) |
| url | string | 外部链接 |
| score | int | 得分 |
| title | string | 标题 (HTML) |
| kids | int[] | 子评论 ID 列表（按排名） |
| descendants | int | 总评论数（story/poll） |
| dead | bool | 是否已 dead |
| deleted | bool | 是否已删除 |

### Users

`GET /user/{id}.json`

| 字段 | 类型 | 说明 |
|------|------|------|
| id | string | 用户名（大小写敏感） |
| created | int | 注册时间 (Unix) |
| karma | int | Karma 分 |
| about | string | 自我介绍 (HTML) |
| submitted | int[] | 所有提交的 item ID |

### 故事列表

| 端点 | 返回 | 数量 |
|------|------|------|
| `/topstories.json` | Top 故事 ID | 最多 500 |
| `/beststories.json` | Best 故事 ID | 最多 500 |
| `/newstories.json` | 最新故事 ID | 最多 500 |
| `/askstories.json` | Ask HN ID | 最多 200 |
| `/showstories.json` | Show HN ID | 最多 200 |
| `/jobstories.json` | Job ID | 最多 200 |

### 实时更新

`GET /updates.json` — 返回最近变化的 items 和 profiles。

---

## 三、对比与选择

| 场景 | 推荐 API |
|------|----------|
| 搜索/过滤 | Algolia |
| 获取评论树 | Algolia `/items/{id}`（一次请求） |
| 热门排行 | Firebase（实时） |
| 用户 Profile | Firebase（更详细） |
| 单条 item | Firebase（更轻量） |
| 时间范围搜索 | Algolia |
| 竞品/关键词监控 | Algolia |

---

## 四、注意事项

- 两个 API 均无需认证，无速率限制
- Algolia 数据有几分钟索引延迟，Firebase 近实时
- Firebase `kids` 只有 ID，需逐条获取（不推荐用于评论树）
- Algolia `/items/{id}` 一次返回整棵评论树，推荐使用
