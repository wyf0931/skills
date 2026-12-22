# Reddit 公开 API 参考

## 现状（2025 年中起）

Reddit 已封锁未认证的 `.json` 端点访问（返回 403）。
本 skill 使用 `old.reddit.com` RSS 作为主要数据源，JSON API 作为备选。

## 一、old.reddit.com RSS（当前可用）

### 端点

```
GET https://old.reddit.com/r/{subreddit}/{sort}/.rss
GET https://old.reddit.com/r/{subreddit}/comments/{id}/.rss
GET https://old.reddit.com/user/{username}/submitted/.rss
```

### 参数

| 参数 | 说明 |
|------|------|
| `sort` | `hot`、`new`、`top`、`rising`、`controversial` |
| `t` | 时间范围（仅 top/controversial）：`hour`、`day`、`week`、`month`、`year`、`all` |
| `limit` | 返回条数 |

### 返回格式

Atom XML（`<feed>` + `<entry>` 元素）。

每个 entry 包含：
- `<title>` — 帖子标题
- `<link href="...">` — Reddit 帖子链接
- `<author><name>` — 作者（/u/username 格式）
- `<published>` — 发布时间（ISO 8601）
- `<content type="html">` — 帖子正文 HTML
- `<category term="..." label="r/Subreddit"/>` — 所属 Subreddit

### 注意

- 请求间隔建议 ≥3 秒，频繁请求会触发临时 403
- 每次返回约 25 条帖子
- 搜索功能在 RSS 中不可用

---

## 二、Reddit JSON API（已被封锁，仅作文档）

### 端点

```
GET https://www.reddit.com/search.json
GET https://www.reddit.com/r/{subreddit}/search.json
GET https://www.reddit.com/r/{subreddit}/{sort}.json
GET https://www.reddit.com/r/{subreddit}/comments/{id}.json
GET https://www.reddit.com/user/{username}/about.json
GET https://www.reddit.com/user/{username}/submitted.json
```

### 搜索参数

| 参数 | 类型 | 说明 |
|------|------|------|
| `q` | string | 搜索关键词 |
| `sort` | enum | `relevance`、`hot`、`top`、`new`、`comments` |
| `t` | enum | `hour`、`day`、`week`、`month`、`year`、`all` |
| `limit` | int | 返回数，上限 100 |
| `restrict_sr` | string | `"on"` 限定 subreddit 内搜索 |
| `after` | string | 分页游标 |

### 帖子响应字段

```json
{
  "kind": "t3",
  "data": {
    "title": "Post Title",
    "selftext": "Post body...",
    "subreddit": "MachineLearning",
    "score": 456,
    "num_comments": 89,
    "author": "username",
    "permalink": "/r/sub/comments/abc/",
    "created_utc": 1717200000,
    "url_overridden_by_dest": "https://example.com",
    "upvote_ratio": 0.95,
    "link_flair_text": "Discussion",
    "over_18": false,
    "is_video": false,
    "thumbnail": "https://..."
  }
}
```

### 评论响应

`/comments/{id}.json` 返回数组：
- `[0]` = 帖子 listing
- `[1]` = 评论 listing（嵌套树结构）

评论对象：
```json
{
  "kind": "t1",
  "data": {
    "author": "username",
    "body": "Comment text...",
    "score": 42,
    "created_utc": 1717200000,
    "replies": { "data": { "children": [...] } }
  }
}
```

---

## 三、Reddit OAuth API（需注册）

### 注册

1. 访问 https://www.reddit.com/prefs/apps
2. 创建 "script" 类型应用
3. 获取 `client_id` 和 `client_secret`

### 认证

```bash
POST https://www.reddit.com/api/v1/access_token
  grant_type=password
  username=YOUR_USERNAME
  password=YOUR_PASSWORD
Authorization: Basic base64(client_id:client_secret)
```

### 速率限制

- OAuth: 100 requests/minute
- 未认证: 60 requests/minute（现已基本不可用）

---

## 四、替代方案

如果需要更稳定的 Reddit 数据访问：

1. **Reddit RSS** (本 skill 使用) — 稳定但功能有限
2. **Reddit OAuth API** — 需注册，免费但有限制
3. **第三方 API** — 如 Apify、SocialGrep（付费）
4. **Web Scraping** — 使用 Playwright/Selenium 模拟浏览器
