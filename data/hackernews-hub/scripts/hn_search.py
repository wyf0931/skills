#!/usr/bin/env python3
"""
Hacker News 搜索工具 (Algolia API)

支持全文搜索、标签过滤、时间范围、最低点数筛选。
"""

import argparse
import json
import re
import sys
import time as _time
from datetime import datetime, timezone


def _clean_html(text: str) -> str:
    """去除 HTML 标签，还原常见实体"""
    if not text:
        return ""
    text = re.sub(r"<p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    for ent, char in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#x27;", "'")]:
        text = text.replace(ent, char)
    return text.strip()


def search_hn(
    query: str,
    sort: str = "relevance",
    tag: str | None = None,
    author: str | None = None,
    min_points: int | None = None,
    min_comments: int | None = None,
    days: int | None = None,
    max_results: int = 20,
    page: int = 0,
) -> dict:
    import httpx

    base = "https://hn.algolia.com/api/v1/"
    endpoint = "search" if sort == "relevance" else "search_by_date"

    params: dict = {
        "query": query,
        "hitsPerPage": min(max_results, 50),
        "page": page,
    }

    # 构建 tags 过滤
    tags_parts = []
    if tag:
        tags_parts.append(tag)
    if author:
        tags_parts.append(f"author_{author}")
    if tags_parts:
        params["tags"] = ",".join(tags_parts)

    # 数值过滤
    numeric_filters = []
    if min_points is not None:
        numeric_filters.append(f"points>={min_points}")
    if min_comments is not None:
        numeric_filters.append(f"num_comments>={min_comments}")
    if days is not None:
        cutoff = int(_time.time()) - days * 86400
        numeric_filters.append(f"created_at_i>={cutoff}")
    if numeric_filters:
        params["numericFilters"] = ",".join(numeric_filters)

    try:
        resp = httpx.get(f"{base}{endpoint}", params=params, timeout=15.0)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return {"success": False, "error": str(e)}

    results = []
    for hit in data.get("hits", []):
        title = hit.get("title") or hit.get("story_title") or ""
        url = hit.get("url") or ""
        obj_id = hit.get("objectID", "")
        snippet = _clean_html(hit.get("story_text") or hit.get("comment_text") or "")
        results.append({
            "title": title,
            "url": url,
            "hn_url": f"https://news.ycombinator.com/item?id={obj_id}",
            "author": hit.get("author", ""),
            "points": hit.get("points") or 0,
            "num_comments": hit.get("num_comments") or 0,
            "created_at": hit.get("created_at", ""),
            "type": ", ".join(hit.get("_tags", [])),
            "object_id": obj_id,
            "snippet": snippet[:500] if snippet else "",
        })

    return {
        "success": True,
        "total": data.get("nbHits", 0),
        "page": data.get("page", 0),
        "nb_pages": data.get("nbPages", 0),
        "results": results,
    }


def _format(r: dict, i: int) -> str:
    lines = [f"\n{'—'*72}", f"[{i}] {r['title']}"]
    if r["url"]:
        lines.append(f"   🔗 {r['url']}")
    lines.append(f"   💬 {r['hn_url']}")
    lines.append(f"   👤 {r['author']}  ⬆ {r['points']}  💬 {r['num_comments']}  📅 {r['created_at'][:10]}")
    if r["snippet"]:
        lines.append(f"   📝 {r['snippet'][:200]}")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="搜索 Hacker News", formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""示例:
  %(prog)s --query "vector database"
  %(prog)s --query "openai" --sort date --days 7
  %(prog)s --query "CLI tool" --tag show_hn
  %(prog)s --query "LLM" --min-points 100 --tag story
  %(prog)s --query "" --author pg --tag story
  %(prog)s --query "funding" --days 30 --json""")
    p.add_argument("--query", "-q", default="", help="搜索关键词")
    p.add_argument("--sort", default="relevance", choices=["relevance", "date"], help="排序方式")
    p.add_argument("--tag", "-t", choices=["story", "comment", "ask_hn", "show_hn", "job", "poll", "front_page"], help="内容类型过滤")
    p.add_argument("--author", "-a", help="按作者过滤")
    p.add_argument("--min-points", type=int, help="最低点赞数")
    p.add_argument("--min-comments", type=int, help="最低评论数")
    p.add_argument("--days", type=int, help="最近 N 天")
    p.add_argument("--max", "-m", type=int, default=20, help="返回条数（默认 20）")
    p.add_argument("--page", type=int, default=0, help="分页页码（从 0 开始）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    result = search_hn(
        query=args.query, sort=args.sort, tag=args.tag, author=args.author,
        min_points=args.min_points, min_comments=args.min_comments,
        days=args.days, max_results=args.max, page=args.page,
    )

    if not result["success"]:
        print(f"❌ 搜索失败: {result['error']}", file=sys.stderr)
        sys.exit(1)

    if not result["results"]:
        print("🔍 未找到结果")
        return

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"\n🔍 HN 搜索: {result['total']} 条结果 (第 {result['page']+1}/{result['nb_pages']} 页)\n")
        for i, r in enumerate(result["results"], 1):
            print(_format(r, i))


if __name__ == "__main__":
    main()
