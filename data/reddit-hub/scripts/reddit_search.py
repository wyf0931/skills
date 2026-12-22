#!/usr/bin/env python3
"""
Reddit 搜索 (尝试 JSON API，失败则提示)

⚠️ Reddit 2025 年起封锁未认证 JSON API，搜索功能可能不可用。
如果 403，建议使用 reddit_subreddit.py 浏览帖子作为替代。
"""

import argparse
import json
import re
import sys
import time as _time


def _clean_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    for ent, char in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#x27;", "'")]:
        text = text.replace(ent, char)
    return text.strip()


_HEADERS = {
    "User-Agent": "macos:reddit-hub-skill:v1.0 (by /u/reddit-hub-skill)",
    "Accept": "application/json",
}


def search_reddit(
    query: str,
    subreddit: str | None = None,
    sort: str = "relevance",
    time_range: str = "all",
    max_results: int = 20,
) -> dict:
    import httpx

    if subreddit:
        url = f"https://www.reddit.com/r/{subreddit}/search.json"
    else:
        url = "https://www.reddit.com/search.json"

    params = {
        "q": query,
        "sort": sort,
        "t": time_range,
        "limit": min(max_results, 100),
        "restrict_sr": "on" if subreddit else "off",
    }

    try:
        resp = httpx.get(url, params=params, headers=_HEADERS, timeout=15.0, follow_redirects=True)

        if resp.status_code == 403:
            return {
                "success": False,
                "error": "Reddit 搜索 API 返回 403（未认证访问已被封锁）",
                "workaround": "使用 reddit_subreddit.py 浏览特定 Subreddit 的帖子，或在 Reddit 网站上手动搜索",
                "command": f"python scripts/reddit_subreddit.py --subreddit {subreddit or 'all'} --sort hot",
            }
        resp.raise_for_status()

        data = resp.json()
        posts = data.get("data", {}).get("children", [])
        results = []

        for post in posts:
            d = post.get("data", {})
            results.append({
                "title": d.get("title", ""),
                "url": f"https://www.reddit.com{d.get('permalink', '')}",
                "external_url": d.get("url_overridden_by_dest") or "",
                "snippet": (d.get("selftext") or "")[:300],
                "subreddit": d.get("subreddit", ""),
                "score": d.get("score", 0),
                "num_comments": d.get("num_comments", 0),
                "author": d.get("author", ""),
                "created_utc": d.get("created_utc", 0),
                "upvote_ratio": d.get("upvote_ratio", 0),
                "link_flair_text": d.get("link_flair_text") or "",
            })

        return {
            "success": True,
            "total": len(results),
            "results": results,
            "query": query,
            "subreddit": subreddit,
        }

    except httpx.HTTPStatusError as e:
        return {"success": False, "error": f"HTTP {e.response.status_code}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _ts(unix_ts) -> str:
    if not unix_ts:
        return ""
    from datetime import datetime, timezone
    try:
        return datetime.fromtimestamp(int(unix_ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(unix_ts)


def _format(r: dict, i: int) -> str:
    lines = [f"\n{'—'*72}", f"[{i}] {r['title']}"]
    if r["external_url"]:
        lines.append(f"   🔗 {r['external_url']}")
    lines.append(f"   💬 {r['url']}")
    parts = [f"📋 r/{r['subreddit']}"]
    if r["author"]:
        parts.append(f"👤 {r['author']}")
    parts.append(f"⬆ {r['score']}")
    parts.append(f"💬 {r['num_comments']}")
    if r["created_utc"]:
        parts.append(f"📅 {_ts(r['created_utc'])[:10]}")
    if r["link_flair_text"]:
        parts.append(f"🏷️ {r['link_flair_text']}")
    lines.append(f"   {'  '.join(parts)}")
    if r["snippet"]:
        lines.append(f"   📝 {r['snippet'][:200]}...")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="搜索 Reddit 帖子（可能因 403 不可用）",
        epilog="""示例:
  %(prog)s --query "large language model"
  %(prog)s --query "fine tuning" --subreddit LocalLLaMA --sort top
  %(prog)s --query "GPT-4" --time month --json
  
⚠️ 如果返回 403 错误，请使用 reddit_subreddit.py 浏览帖子作为替代。""")
    p.add_argument("--query", "-q", required=True, help="搜索关键词")
    p.add_argument("--subreddit", "-s", help="限定 Subreddit")
    p.add_argument("--sort", default="relevance", choices=["relevance", "hot", "top", "new", "comments"], help="排序方式")
    p.add_argument("--time", "-t", default="all", choices=["hour", "day", "week", "month", "year", "all"], help="时间范围")
    p.add_argument("--max", "-m", type=int, default=20, help="返回条数（默认 20）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    result = search_reddit(args.query, args.subreddit, args.sort, args.time, args.max)

    if not result["success"]:
        print(f"❌ 搜索失败: {result['error']}", file=sys.stderr)
        if "workaround" in result:
            print(f"\n💡 替代方案: {result['workaround']}", file=sys.stderr)
            print(f"   命令: {result['command']}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        sub = f"r/{args.subreddit}" if args.subreddit else "全站"
        print(f"\n🔍 Reddit 搜索 [{sub}]: {result['total']} 条结果\n")
        for i, r in enumerate(result["results"], 1):
            print(_format(r, i))
        print()


if __name__ == "__main__":
    main()
