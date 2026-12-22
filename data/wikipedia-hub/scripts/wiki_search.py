#!/usr/bin/env python3
"""
Wikipedia 百科搜索 (MediaWiki API)

搜索百科文章，支持多语言。
"""

import argparse
import json
import re
import sys


_HEADERS = {
    "User-Agent": "wikipedia-hub-skill/1.0 (by /u/oma-skills)",
    "Accept": "application/json",
}


def _strip_html(html: str) -> str:
    if not html:
        return ""
    text = re.sub(r"<[^>]+>", "", html)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def search_wikipedia(query: str, lang: str = "en", limit: int = 10) -> dict:
    import httpx

    url = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srlimit": min(limit, 50),
        "srprop": "snippet|timestamp|wordcount|size|sectiontitle|sectionsnippet",
        "format": "json",
        "utf8": 1,
    }

    try:
        resp = httpx.get(url, params=params, headers=_HEADERS, timeout=15.0)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return {"success": False, "error": str(e)}

    results_raw = data.get("query", {}).get("search", [])

    results = []
    for r in results_raw[:limit]:
        title = r.get("title", "")
        snippet = _strip_html(r.get("snippet", ""))
        section_title = r.get("sectiontitle", "")
        section_snippet = _strip_html(r.get("sectionsnippet", ""))

        results.append({
            "title": title,
            "url": f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}",
            "snippet": snippet,
            "word_count": r.get("wordcount"),
            "size": r.get("size"),
            "timestamp": r.get("timestamp"),
            "page_id": r.get("pageid"),
            "section_title": section_title if section_title else None,
            "section_snippet": section_snippet if section_snippet else None,
        })

    return {
        "success": True,
        "total": len(results),
        "results": results,
        "query": query,
        "lang": lang,
    }


def _format(r: dict, i: int) -> str:
    lines = [f"\n{'—'*72}", f"[{i}] {r['title']}"]
    lines.append(f"   🔗 {r['url']}")
    parts = []
    if r.get("word_count"):
        parts.append(f"📝 {r['word_count']} words")
    if r.get("size"):
        parts.append(f"📦 {r['size']} bytes")
    if r.get("timestamp"):
        parts.append(f"📅 {r['timestamp'][:10]}")
    if r.get("page_id"):
        parts.append(f"🆔 {r['page_id']}")
    if parts:
        lines.append(f"   {'  '.join(parts)}")
    if r["snippet"]:
        lines.append(f"   📋 {r['snippet'][:300]}")
    if r.get("section_title"):
        lines.append(f"   📑 章节: {r['section_title']}")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="搜索 Wikipedia 百科文章",
        epilog="""示例:
  %(prog)s --query "transformer"
  %(prog)s --query "深度学习" --lang zh
  %(prog)s --query "machine learning" --max 5
  %(prog)s --query "attention mechanism" --json""")
    p.add_argument("--query", "-q", required=True, help="搜索关键词")
    p.add_argument("--lang", "-l", default="en", help="语言版本（默认 en，可选 zh, ja, de, fr 等）")
    p.add_argument("--max", "-m", type=int, default=10, help="返回条数（默认 10，上限 50）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    result = search_wikipedia(args.query, args.lang, args.max)

    if not result["success"]:
        print(f"❌ 搜索失败: {result['error']}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        lang_label = {"en": "English", "zh": "中文", "ja": "日本語", "de": "Deutsch",
                      "fr": "Français", "es": "Español", "ko": "한국어", "ru": "Русский"}
        label = lang_label.get(args.lang, args.lang)
        print(f"\n🔍 Wikipedia [{label}] 搜索: {result['total']} 条结果\n")
        for i, r in enumerate(result["results"], 1):
            print(_format(r, i))
        print()


if __name__ == "__main__":
    main()
