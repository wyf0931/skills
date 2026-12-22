#!/usr/bin/env python3
"""
Wikipedia 文章内容阅读 (MediaWiki API)

查看文章摘要、完整正文或特定章节，支持多语言。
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
    """Remove HTML tags and common entities"""
    if not html:
        return ""
    text = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL)
    text = re.sub(r"<[^>]+>", "\n", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    text = re.sub(r"&quot;", '"', text)
    text = re.sub(r"&#39;", "'", text)
    text = re.sub(r"&#x27;", "'", text)
    text = re.sub(r"&#\d+;", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"^\s+", "", text, flags=re.MULTILINE)
    return text.strip()


def _split_paragraphs(text: str) -> list[str]:
    """Split text into non-empty paragraphs"""
    paragraphs = re.split(r"\n\s*\n", text)
    return [p.strip() for p in paragraphs if p.strip()]


def _api_get(url: str, params: dict, httpx) -> dict:
    """Make a MediaWiki API call with error handling"""
    resp = httpx.get(url, params=params, headers=_HEADERS, timeout=15.0)
    resp.raise_for_status()
    # Check if response is JSON
    content_type = resp.headers.get("content-type", "")
    if "json" not in content_type:
        raise RuntimeError(f"API returned non-JSON response: {resp.text[:200]}")
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"API error: {data['error'].get('info', str(data['error']))}")
    return data


def get_page(
    title: str | None = None,
    page_id: int | None = None,
    lang: str = "en",
    full: bool = False,
    section: str | None = None,
    max_paragraphs: int = 10,
) -> dict:
    import httpx

    url = f"https://{lang}.wikipedia.org/w/api.php"

    if not title and not page_id:
        return {"success": False, "error": "需要提供 --title 或 --page-id 参数"}

    try:
        if section:
            return _get_section(url, title, page_id, section, httpx)
        else:
            return _get_extract(url, title, page_id, lang, full, max_paragraphs, httpx)
    except httpx.HTTPStatusError as e:
        return {"success": False, "error": f"HTTP {e.response.status_code}: {e.response.text[:100]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _get_extract(url: str, title, page_id, lang, full, max_paragraphs, httpx) -> dict:
    """Get page extract (introduction or full text)"""
    params = {
        "action": "query",
        "format": "json",
        "utf8": 1,
        "prop": "extracts",
        "explaintext": 1,
    }
    if title:
        params["titles"] = title
    if page_id:
        params["pageids"] = page_id
    if not full:
        params["exintro"] = 1

    data = _api_get(url, params, httpx)

    pages = data.get("query", {}).get("pages", {})
    if not pages:
        return {"success": False, "error": "未找到页面"}

    page_data = list(pages.values())[0]
    if "missing" in page_data or not page_data:
        return {"success": False, "error": f"页面不存在"}

    page_title = page_data.get("title", title or "")
    extract = page_data.get("extract", "")
    paragraphs = _split_paragraphs(extract) if extract else []

    return {
        "success": True,
        "title": page_title,
        "url": f"https://{lang}.wikipedia.org/wiki/{page_title.replace(' ', '_')}",
        "page_id": page_data.get("pageid"),
        "extract": paragraphs[:max_paragraphs] if not full else paragraphs,
        "total_paragraphs": len(paragraphs),
        "lang": lang,
        "full": full,
    }


def _get_section(url: str, title, page_id, section_name, httpx) -> dict:
    """Get specific section content using parse API"""
    # Step 1: Get section listing
    sec_params = {"action": "parse", "prop": "sections", "format": "json", "utf8": 1}
    if title:
        sec_params["page"] = title
    if page_id:
        sec_params["pageid"] = page_id
    section_data = _api_get(url, sec_params, httpx)

    sections = section_data.get("parse", {}).get("sections", [])
    parse_title = section_data.get("parse", {}).get("title", "")

    # Find matching section (case-insensitive, partial match)
    matched = None
    for s in sections:
        s_line = s.get("line", "")
        if section_name.lower() in s_line.lower():
            matched = s
            break

    if not matched:
        return {
            "success": False,
            "error": f"未找到章节 '{section_name}'",
            "available_sections": [s.get("line") for s in sections[:30]],
        }

    sec_index = matched.get("index", "")
    sec_line = matched.get("line", "")

    # Step 2: Get section content
    content_params = {"action": "parse", "section": sec_index, "prop": "text", "format": "json", "utf8": 1}
    if title:
        content_params["page"] = title
    if page_id:
        content_params["pageid"] = page_id
    content_data = _api_get(url, content_params, httpx)

    html_content = content_data.get("parse", {}).get("text", {}).get("*", "")
    text_content = _strip_html(html_content)
    paragraphs = _split_paragraphs(text_content)

    return {
        "success": True,
        "title": parse_title or title or f"page_{page_id}",
        "url": f"https://en.wikipedia.org/wiki/{parse_title.replace(' ', '_') if parse_title else ''}",
        "section": sec_line,
        "section_index": sec_index,
        "extract": paragraphs[:50],
        "total_paragraphs": len(paragraphs),
        "lang": "en",
    }


def _ts(unix_ts) -> str:
    if not unix_ts:
        return ""
    from datetime import datetime, timezone
    try:
        return datetime.fromtimestamp(int(unix_ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(unix_ts)


def main():
    p = argparse.ArgumentParser(description="获取 Wikipedia 文章内容",
        epilog="""示例:
  %(prog)s --title "Transformer (deep learning)"
  %(prog)s --title "深度学习" --lang zh
  %(prog)s --title "Machine learning" --section History
  %(prog)s --title "Python" --full
  %(prog)s --title "Attention" --max-paragraphs 3
  %(prog)s --page-id 12345678
  %(prog)s --title "Rust" --full --json""")
    p.add_argument("--title", "-t", help="文章标题")
    p.add_argument("--page-id", type=int, help="页面 ID")
    p.add_argument("--lang", "-l", default="en", help="语言版本（默认 en）")
    p.add_argument("--full", action="store_true", help="获取完整正文（默认只获取简介）")
    p.add_argument("--section", "-s", help="获取特定章节（大小写不敏感，支持部分匹配）")
    p.add_argument("--max-paragraphs", "-m", type=int, default=10, help="最大段落数（默认 10）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    if not args.title and not args.page_id:
        p.error("需要 --title 或 --page-id 参数")

    result = get_page(
        title=args.title,
        page_id=args.page_id,
        lang=args.lang,
        full=args.full,
        section=args.section,
        max_paragraphs=args.max_paragraphs,
    )

    if not result["success"]:
        print(f"❌ {result['error']}", file=sys.stderr)
        if "available_sections" in result:
            print("📑 可用章节:", file=sys.stderr)
            for s in result["available_sections"]:
                print(f"   - {s}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        r = result
        title_display = r["title"]
        if "section" in r:
            title_display = f"{r['title']} › {r['section']}"
        print(f"\n📖 {title_display}")
        print(f"   🔗 {r['url']}")
        if r.get("page_id"):
            print(f"   🆔 {r['page_id']}")
        print(f"   🌐 Language: {r['lang']}")

        if "section" not in r and not args.full:
            print(f"   📝 简介（{r['total_paragraphs']} 段，显示前 {args.max_paragraphs} 段）")
            print("   💡 使用 --full 获取完整内容")

        if r["extract"]:
            print()
            for para in r["extract"]:
                print(f"   {para}")
                print()

        if not args.full and "section" not in r and r["total_paragraphs"] > args.max_paragraphs:
            print(f"   ... 还有 {r['total_paragraphs'] - args.max_paragraphs} 段未显示")
            print(f"   💡 使用 --full 查看完整内容")
        print()


if __name__ == "__main__":
    main()
