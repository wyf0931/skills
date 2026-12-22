---
name: spa-web-scraping
description: >
  Use when a target website is a JS-rendered SPA (Next.js, React, Vue, etc.)
  and simple HTTP fetch or web_reader returns limited/empty content.
  Also use when you need to extract structured list data (blogs, products,
  articles) from a page with pagination ("加载更多", "Load More", infinite
  scroll). Do NOT use for server-rendered pages where simple fetch suffices.
---

# SPA 页面数据采集：从侦察到结构化输出

## 核心原则

**先侦察，后钻探，再收网。** 不要直接跳到最复杂的工具。按层级尝试：

```
轻量探测 → 发现 CSR → 浏览器工具 → 分析 DOM → 处理分页 → JS 注入提取 → JSON 落地
```

有两种浏览器工具可选，二选一即可：

| 浏览器工具 | 适用场景 |
|------------|----------|
| **Chrome DevTools MCP** | 需要精细 JS 注入、页内交互（分页点击） |
| **playwright-cli** (skill) | 需要截图、表单填写、键盘操作 |

---

## 侦察阶段 (Recon)

### Step 1: 快速探测页面类型

用轻量 HTTP GET 判断页面是否 SPA。以下方法任选其一：

```bash
# 方法 A: Python httpx（无工具绑定，最通用）
python3 -c "
import httpx
r = httpx.get('https://target.com/page', timeout=15)
text = r.text
# SPA 的特征：没有真实内容，只有 script/div#root 等
if len(text) > 2000 and ('<p>' in text.lower() or '<article>' in text.lower()):
    print('SSR: page has meaningful content')
else:
    print('CSR: likely SPA, need browser')
"

# 方法 B: curl
curl -sL -o /dev/stdout -w '' 'https://target.com/page' | head -100
```

**结果判断：**
- ✅ **有实际内容（`<p>`、`<article>` 等）** → 服务端渲染，直接解析
- ❌ **只有 `<script>`、`<div id=root>`、少量 meta** → SPA，继续

### Step 2: 加载浏览器

浏览器就绪后，提取 body 文本确认数据存在：

```javascript
// Chrome DevTools MCP
chrome_devtools_evaluate_script(
  expression: "document.body.innerText.substring(0, 2000)"
)

// playwright-cli（先 open + goto）
playwright-cli open
playwright-cli goto https://target.com/page
# snapshot 可以看到页面文本内容
playwright-cli snapshot
```

## 分析阶段 (Analyze)

### Step 3: 定位数据容器和卡片结构

```javascript
// Chrome DevTools MCP: 看主体 HTML 结构
chrome_devtools_evaluate_script(
  expression: "document.querySelector('main')?.outerHTML.substring(0, 3000) || document.body.outerHTML.substring(0, 3000)"
)

// playwright-cli: snapshot 自带 DOM 结构
playwright-cli highlight main
playwright-cli snapshot
```

从 HTML 中找到：
1. **列表容器** — 包裹所有卡片的父元素
2. **卡片结构** — 单个 item 的 `<a>` 标签
3. **字段锚点** — 标题（`<span>`）、日期（`<span>`）、链接（`href`）

**典型模式：**

```html
<a target="_blank" href="/zh/resources/xxx">
  <img alt="标题文本..." ...>
  <div>
    <span>标题文本</span>           <!-- 标题 -->
    <p>
      <svg><!-- 日历图标 --></svg>
      <span>2026-05-23</span>       <!-- 日期 -->
    </p>
  </div>
</a>
```

### Step 4: 检查分页机制

```javascript
// DevTools: 查看页面末尾是否有分页元素
chrome_devtools_evaluate_script(
  expression: "document.body.innerText.includes('加载更多') || document.body.innerText.includes('Show More')"
)

// playwright-cli: 搜索按钮文本
playwright-cli snapshot  # 查看页面底部
```

常见分页模式：`加载更多` / `Load More` / `显示更多` / `Show More` / 页码导航

## 采集阶段 (Collect)

### Step 5: 处理分页 — 全部加载

**核心技巧：反复点击"加载更多"直到按钮消失**

```javascript
// ===== Chrome DevTools MCP 方案 =====

// 方法 A: 手动脉击（推荐）
// 每点一次检查数量变化，重复直到按钮消失

// 方法 B: 自动循环
chrome_devtools_evaluate_script(
  expression: "async () => { while(true) { const btn = document.querySelector('button:has(svg.lucide-chevrons-down)'); if(!btn) break; btn.click(); await new Promise(r => setTimeout(r, 1500)); } return 'done'; }"
)

// ===== playwright-cli 方案 =====
# 爬虫模式遍历
playwright-cli spider --selector "button:has-text('加载更多'), button:has-text('Load More')" --max-clicks 20
# 或手动点
playwright-cli click e42   # 点加载更多按钮
playwright-cli wait 1500
playwright-cli click e42   # 再点一次
```

**注意：** 一些站点一次点击可能加载全部剩余数据。

### Step 6: JS 注入提取结构化数据

```javascript
// ===== Chrome DevTools MCP =====
chrome_devtools_evaluate_script(
  expression: "() => { const c = document.querySelector('div.flex.flex-col.gap-4'); if(!c) return '[]'; const items = []; c.querySelectorAll(':scope > a').forEach(a => { const t = a.querySelector('span'); const d = a.querySelector('p.flex span:last-child'); if(t && d) items.push({ title: t.textContent.trim(), date: d.textContent.trim() }); }); return JSON.stringify(items); }",
  filePath: "/tmp/extracted_data.json"
)

// ===== playwright-cli =====
# 用 evaluate 提取
playwright-cli evaluate "Array.from(document.querySelectorAll('div.flex.flex-col.gap-4 > a')).map(a => ({ title: a.querySelector('span')?.textContent?.trim(), date: a.querySelector('p.flex span:last-child')?.textContent?.trim() }))"

# 或先 snapshot 分析 DOM，提取到文件
playwright-cli snapshot
```

**关键要点：**
- 使用 `filePath` 直接保存到文件（DevTools 特有），避免截断
- 使用 `:scope >` 限制直接子元素，避免嵌套干扰
- playwright-cli 的 evaluate 输出会显示在终端，数据量大时需用 shell 重定向

### Step 7: 验证和清洗

```bash
python3 -c "
import json
with open('/tmp/extracted_data.json') as f:
    d = json.load(f)
print(f'Total: {len(d)}')
print(f'Sample: {d[0]}')
"
```

**常见陷阱：JSON 双重编码**

```
问题：工具将 JS 返回的 JSON string 再次 JSON 编码
表现：json.load 后得到的是 str 而非 list
解决：
  inner = json.loads(raw_string)   # 第一层解码
  data = json.loads(inner)         # 第二层解码
```

## 浏览器工具选择指南

| 场景 | Chrome DevTools MCP | playwright-cli |
|------|:-------------------:|:--------------:|
| 快速看页面内容 | ✅ evaluate_script | ✅ snapshot |
| 精确 CSS 选择器提取 | ✅ evaluate_script | ✅ evaluate + JS |
| 分页循环点击 | ✅ evaluate_script auto-loop | ✅ spider / manual click |
| 截图 | ❌ | ✅ screenshot |
| 表单填写 | ❌ | ✅ fill + type |
| 文件下载 | ✅ filePath 参数 | ❌（需 shell 重定向） |
| 长列表大量数据 | ✅ filePath 避免截断 | ⚠️ JSON 输出有长度限制 |
| 免安装 | ✅ MCP 自带 | ❌ 需 npx playwright 依赖 |

## 常用数据处理模版

```python
from collections import Counter

# 按日期分组统计
dates = Counter(b['date'] for b in data)
for date, count in sorted(dates.items(), reverse=True):
    print(f'{date}: {count} posts')

# 保存为结构化 JSON
with open('output.json', 'w') as f:
    json.dump({'total': len(data), 'items': data},
              f, ensure_ascii=False, indent=2)
```

## 常见问题排查

| 症状 | 原因 | 解决 |
|------|------|------|
| httpx/curl 返回很少内容 | SPA 需 JS 渲染 | 切换到浏览器工具 |
| 提取到 20w+ 条假数据 | 选择器太宽泛 | 用 `:scope >` 限制直接子元素 |
| 脚本超时 | 循环分页太久 | 拆成多次手动点击 |
| JSON 是字符串而非数组 | 双重编码 | 两次 `json.loads()` |
| 只有前 N 条数据 | 分页未加载完 | 继续点击直到按钮消失 |

## 经验要点

1. **httpx/curl 做初筛** — 零成本探测页面类型
2. **Chrome DevTools MCP 适合精细 JS 注入** — evaluate_script + filePath 拿大结果
3. **playwright-cli 适合交互操作** — 表单填写、截图、spider 模式自动分页
4. **先手动点一次分页验证逻辑** — 再决定是否自动化循环
5. **用 `filePath` 保存大结果** — 避免截断和超时（仅 DevTools）
6. **Python 做最终清洗和统计** — 处理编码、去重、格式化
