#!/usr/bin/env python3
"""
Reddit Subreddit 帖子浏览 (通过 old.reddit.com RSS)

稳定的免费访问方式，支持 hot/new/top 排序。
"""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime


_ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _clean_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    for ent, char in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#x27;", "'"), ("&#39;", "'")]:
        text = text.replace(ent, char)
    return text.strip()


def _parse_entry(entry) -> dict:
    title_el = entry.find("atom:title", _ATOM_NS)
    link_el = entry.find("atom:link", _ATOM_NS)
    author_el = entry.find("atom:author/atom:name", _ATOM_NS)
    published_el = entry.find("atom:published", _ATOM_NS)
    updated_el = entry.find("atom:updated", _ATOM_NS)
    content_el = entry.find("atom:content", _ATOM_NS)
    category_el = entry.find("atom:category", _ATOM_NS)

    title = title_el.text.strip() if title_el is not None and title_el.text else ""
    link = link_el.get("href", "") if link_el is not None else ""
    author = author_el.text.replace("/u/", "") if author_el is not None and author_el.text else ""
    published = published_el.text if published_el is not None else ""
    content = _clean_html(content_el.text) if content_el is not None and content_el.text else ""
    subreddit = category_el.get("label", "").replace("r/", "") if category_el is not None else ""

    # Extract external URL from content (the first link in the post body)
    external_url = ""
    url_match = re.search(r'href="(https?://[^"]+)"', content_el.text if content_el is not None and content_el.text else "")
    if url_match and "reddit.com" not in url_match.group(1):
        external_url = url_match.group(1)

    # Extract score from comments link text
    score = 0
    score_match = re.search(r"(\d+)\s*(?:points?|upvotes?)", content[:200], re.IGNORECASE)
    if score_match:
        score = int(score_match.group(1))

    return {
        "title": title,
        "url": link,
        "external_url": external_url,
        "author": author,
        "published": published[:19] if published else "",
        "subreddit": subreddit,
        "summary": content[:500] if content else "",
        "score": score,
    }


def fetch_subreddit(
    subreddit: str,
    sort: str = "hot",
    time_range: str = "week",
    max_results: int = 25,
) -> dict:
    import httpx

    base = "https://old.reddit.com"
    path = f"/r/{subreddit}/{sort}/.rss"
    params = {}
    if sort in ("top", "controversial") and time_range != "week":
        params["t"] = time_range

    try:
        resp = httpx.get(
            base + path,
            params=params,
            headers=_HEADERS,
            timeout=20.0,
            follow_redirects=True,
        )

        if resp.status_code == 403:
            return {
                "success": False,
                "error": "Reddit 返回 403（被临时封锁）。请等待几秒后重试，或减少请求频率。",
                "hint": "建议每次请求间隔 ≥3 秒",
            }
        resp.raise_for_status()

        root = ET.fromstring(resp.text)
        entries = root.findall("atom:entry", _ATOM_NS)

        results = []
        for entry in entries[:max_results]:
            results.append(_parse_entry(entry))

        return {
            "success": True,
            "subreddit": subreddit,
            "sort": sort,
            "time_range": time_range,
            "total": len(results),
            "results": results,
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


def _format(r: dict, i: int) -> str:
    lines = [f"\n{'—'*72}", f"[{i}] {r['title']}"]
    if r["external_url"]:
        lines.append(f"   🔗 {r['external_url']}")
    lines.append(f"   💬 {r['url']}")
    parts = []
    if r["author"]:
        parts.append(f"👤 {r['author']}")
    if r["score"]:
        parts.append(f"⬆ {r['score']}")
    if r["published"]:
        parts.append(f"📅 {r['published'][:10]}")
    if r["subreddit"]:
        parts.append(f"📋 r/{r['subreddit']}")
    if parts:
        lines.append(f"   {'  '.join(parts)}")
    if r["summary"]:
        preview = r["summary"][:200].replace("\n", " ")
        lines.append(f"   📝 {preview}...")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="浏览 Reddit Subreddit 帖子",
        epilog="""示例:
  %(prog)s --subreddit MachineLearning --sort hot
  %(prog)s --subreddit LocalLLaMA --sort new --max 15
  %(prog)s --subreddit python --sort top --time week
  %(prog)s --subreddit MachineLearning,artificial,deeplearning
  %(prog)s --subreddit MachineLearning --json""")
    p.add_argument("--subreddit", "-s", required=True, help="Subreddit 名称（逗号分隔支持多个）")
    p.add_argument("--sort", default="hot", choices=["hot", "new", "top", "rising", "controversial"], help="排序方式（默认 hot）")
    p.add_argument("--time", "-t", default="week", choices=["hour", "day", "week", "month", "year", "all"], help="时间范围（默认 week）")
    p.add_argument("--max", "-m", type=int, default=25, help="返回条数（默认 25）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    subreddits = [s.strip() for s in args.subreddit.split(",")]
    all_results = []

    import time
    for idx, sub in enumerate(subreddits):
        if idx > 0:
            time.sleep(3)  # Rate limit: 3s between requests
        result = fetch_subreddit(sub, args.sort, args.time, args.max)
        if not result["success"]:
            print(f"❌ r/{sub}: {result.get('error', '未知错误')}", file=sys.stderr)
            if "hint" in result:
                print(f"   💡 {result['hint']}", file=sys.stderr)
            continue
        all_results.extend(result.get("results", []))

    if not all_results:
        print("🔍 未获取到结果", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps({"success": True, "total": len(all_results), "results": all_results}, indent=2, ensure_ascii=False))
    else:
        print(f"\n📋 Reddit 浏览: {len(all_results)} 条帖子 (r/{' + r/'.join(subreddits)})\n")
        for i, r in enumerate(all_results, 1):
            print(_format(r, i))
        print()


if __name__ == "__main__":
    main()
