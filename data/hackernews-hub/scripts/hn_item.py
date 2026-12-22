#!/usr/bin/env python3
"""
Hacker News 帖子详情 + 评论树

使用 Algolia /items/{id} 一次性获取帖子信息和完整评论树。
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone


def _clean_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    for ent, char in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#x27;", "'")]:
        text = text.replace(ent, char)
    return text.strip()


def _ts(ts) -> str:
    """Unix timestamp → 可读日期"""
    if not ts:
        return ""
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(ts)


def get_item(item_id: str | int, include_comments: bool = False, max_depth: int = 10) -> dict:
    import httpx

    try:
        resp = httpx.get(f"https://hn.algolia.com/api/v1/items/{item_id}", timeout=15.0)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return {"success": False, "error": str(e)}

    item = {
        "id": data.get("id"),
        "title": data.get("title", ""),
        "url": data.get("url", ""),
        "author": data.get("author", ""),
        "points": data.get("points", 0),
        "created_at": data.get("created_at", ""),
        "num_comments": len(data.get("children", [])),
    }

    # 正文
    text = _clean_html(data.get("story_text") or data.get("text") or "")
    if text:
        item["text"] = text

    if not include_comments:
        item["hn_url"] = f"https://news.ycombinator.com/item?id={item_id}"
        return {"success": True, "item": item}

    # 展开评论树
    def _flatten_children(node, depth=0):
        if depth > max_depth:
            return []
        out = []
        for child in node.get("children", []):
            c = {
                "id": child.get("id"),
                "author": child.get("author", "[deleted]"),
                "text": _clean_html(child.get("text", "")),
                "created_at": child.get("created_at", ""),
                "depth": depth,
            }
            out.append(c)
            out.extend(_flatten_children(child, depth + 1))
        return out

    comments = _flatten_children(data)
    item["comments"] = comments
    item["total_comments"] = len(comments)
    item["hn_url"] = f"https://news.ycombinator.com/item?id={item_id}"

    return {"success": True, "item": item}


def _format_tree(comments, limit=None):
    lines = []
    shown = 0
    for c in comments:
        if limit and shown >= limit:
            lines.append(f"\n  ... 还有 {len(comments) - shown} 条评论未显示")
            break
        indent = "  " * (c["depth"] + 1)
        prefix = "└─" if c["depth"] > 0 else ""
        text_preview = c["text"][:150].replace("\n", " ") + ("..." if len(c["text"]) > 150 else "")
        lines.append(f"{indent}{prefix}👤 {c['author']} ({c['created_at'][:10]}): {text_preview}")
        shown += 1
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="获取 HN 帖子详情与评论树",
        epilog="""示例:
  %(prog)s --id 8863
  %(prog)s --id 8863 --comments
  %(prog)s --id 8863 --comments --depth 3
  %(prog)s --id 8863 --comments --json""")
    p.add_argument("--id", "-i", required=True, help="HN 帖子 ID")
    p.add_argument("--comments", "-c", action="store_true", help="获取评论树")
    p.add_argument("--depth", "-d", type=int, default=10, help="评论展开深度（默认 10）")
    p.add_argument("--limit", "-l", type=int, default=30, help="最多显示评论数（默认 30）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    result = get_item(args.id, include_comments=args.comments, max_depth=args.depth)

    if not result["success"]:
        print(f"❌ 获取失败: {result['error']}", file=sys.stderr)
        sys.exit(1)

    item = result["item"]

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    # 格式化输出
    print(f"\n📰 {item['title']}")
    print(f"👤 {item['author']}  ⬆ {item['points']}  💬 {item.get('total_comments', item.get('num_comments', 0))} comments  📅 {item['created_at'][:10]}")
    if item["url"]:
        print(f"🔗 {item['url']}")
    print(f"💬 {item['hn_url']}")
    if "text" in item:
        print(f"\n📝 {item['text'][:500]}")

    if args.comments and "comments" in item:
        print(f"\n💬 评论 ({item['total_comments']} total):")
        print(_format_tree(item["comments"], limit=args.limit))

    print()


if __name__ == "__main__":
    main()
