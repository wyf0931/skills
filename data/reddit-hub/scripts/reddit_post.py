#!/usr/bin/env python3
"""
Reddit 帖子详情 + 评论 (尝试 JSON API)

⚠️ Reddit 2025 年起封锁未认证 JSON API，此功能可能不可用。
"""

import argparse
import json
import re
import sys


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


def _extract_post_id(url_or_id: str) -> tuple[str, str]:
    """Extract (post_id, subreddit) from URL or ID"""
    # URL pattern: /r/{sub}/comments/{id}/...
    import re as _re
    match = _re.search(r"/r/(\w+)/comments/(\w+)", url_or_id)
    if match:
        return match.group(2), match.group(1)
    # Plain ID
    return url_or_id, ""


def _format_comment(c: dict, depth: int = 0, max_depth: int = 3) -> list[str]:
    lines = []
    indent = "  " * (depth + 1)
    prefix = "└─" if depth > 0 else ""
    author = c.get("author", "[deleted]")
    score = c.get("score", 0)
    text = _clean_html(c.get("body", ""))[:200]
    lines.append(f"{indent}{prefix}👤 {author} (⬆ {score}): {text}")
    if depth < max_depth:
        for reply in c.get("replies", []):
            if isinstance(reply, dict):
                lines.extend(_format_comment(reply, depth + 1, max_depth))
    return lines


def get_post(
    post_id_or_url: str,
    subreddit: str | None = None,
    include_comments: bool = False,
    comment_limit: int = 20,
    comment_depth: int = 2,
) -> dict:
    import httpx

    post_id, detected_sub = _extract_post_id(post_id_or_url)
    sub = subreddit or detected_sub

    if not sub:
        return {"success": False, "error": "需要提供 subreddit 名称（--subreddit 参数）"}

    url = f"https://www.reddit.com/r/{sub}/comments/{post_id}.json"

    try:
        resp = httpx.get(
            url,
            params={"limit": comment_limit, "depth": comment_depth, "sort": "best"},
            headers=_HEADERS,
            timeout=15.0,
            follow_redirects=True,
        )

        if resp.status_code == 403:
            return {
                "success": False,
                "error": "Reddit API 返回 403（未认证访问已被封锁）",
                "workaround": "请在浏览器中打开帖子链接查看",
                "url": f"https://www.reddit.com/r/{sub}/comments/{post_id}",
            }
        resp.raise_for_status()

        data = resp.json()
        # data[0] = post listing, data[1] = comments listing
        post_data = data[0]["data"]["children"][0]["data"]
        comments_data = data[1]["data"]["children"]

        post = {
            "title": post_data.get("title", ""),
            "selftext": _clean_html(post_data.get("selftext", "")),
            "author": post_data.get("author", ""),
            "subreddit": post_data.get("subreddit", sub),
            "score": post_data.get("score", 0),
            "upvote_ratio": post_data.get("upvote_ratio", 0),
            "num_comments": post_data.get("num_comments", 0),
            "url": f"https://www.reddit.com{post_data.get('permalink', '')}",
            "external_url": post_data.get("url_overridden_by_dest") or "",
            "created_utc": post_data.get("created_utc", 0),
            "link_flair_text": post_data.get("link_flair_text") or "",
        }

        if include_comments:
            comments = []
            for c in comments_data:
                if c["kind"] == "t1":
                    cd = c["data"]
                    comment = {
                        "author": cd.get("author", "[deleted]"),
                        "body": _clean_html(cd.get("body", "")),
                        "score": cd.get("score", 0),
                        "created_utc": cd.get("created_utc", 0),
                        "replies": [],
                    }
                    # Nested replies
                    replies = cd.get("replies")
                    if isinstance(replies, dict):
                        for rc in replies["data"]["children"]:
                            if rc["kind"] == "t1":
                                rcd = rc["data"]
                                comment["replies"].append({
                                    "author": rcd.get("author", "[deleted]"),
                                    "body": _clean_html(rcd.get("body", "")),
                                    "score": rcd.get("score", 0),
                                    "created_utc": rcd.get("created_utc", 0),
                                    "replies": [],
                                })
                    comments.append(comment)
            post["comments"] = comments
            post["total_comments_fetched"] = len(comments)

        return {"success": True, "post": post}

    except httpx.HTTPStatusError as e:
        return {"success": False, "error": f"HTTP {e.response.status_code}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _ts(unix_ts) -> str:
    if not unix_ts:
        return ""
    from datetime import datetime, timezone
    try:
        return datetime.fromtimestamp(int(unix_ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(unix_ts)


def main():
    p = argparse.ArgumentParser(description="获取 Reddit 帖子详情与评论",
        epilog="""示例:
  %(prog)s --url "https://www.reddit.com/r/LocalLLaMA/comments/1kxz7l6/"
  %(prog)s --id 1kxz7l6 --subreddit LocalLLaMA
  %(prog)s --id 1kxz7l6 --subreddit LocalLLaMA --comments
  
⚠️ 如果返回 403 错误，请在浏览器中查看帖子。""")
    p.add_argument("--url", "-u", help="Reddit 帖子 URL")
    p.add_argument("--id", "-i", help="帖子 ID")
    p.add_argument("--subreddit", "-s", help="Subreddit 名称（使用 --id 时需要）")
    p.add_argument("--comments", "-c", action="store_true", help="获取评论")
    p.add_argument("--comment-limit", type=int, default=20, help="评论数量（默认 20）")
    p.add_argument("--comment-depth", type=int, default=2, help="评论深度（默认 2）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    if not args.url and not args.id:
        p.error("需要 --url 或 --id 参数")

    post_ref = args.url or args.id
    result = get_post(post_ref, args.subreddit, args.comments, args.comment_limit, args.comment_depth)

    if not result["success"]:
        print(f"❌ {result['error']}", file=sys.stderr)
        if "workaround" in result:
            print(f"\n💡 替代方案: {result['workaround']}", file=sys.stderr)
            print(f"   🔗 {result.get('url', '')}", file=sys.stderr)
        sys.exit(1)

    post = result["post"]

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    print(f"\n📰 {post['title']}")
    meta = [f"📋 r/{post['subreddit']}", f"👤 {post['author']}", f"⬆ {post['score']}", f"💬 {post['num_comments']}"]
    if post["link_flair_text"]:
        meta.append(f"🏷️ {post['link_flair_text']}")
    print(f"   {'  '.join(meta)}")
    print(f"   📅 {_ts(post['created_utc'])}")
    if post["external_url"]:
        print(f"   🔗 {post['external_url']}")
    print(f"   💬 {post['url']}")
    if post["selftext"]:
        print(f"\n📝 {post['selftext'][:500]}")

    if "comments" in post:
        print(f"\n💬 评论 ({post['total_comments_fetched']} top-level):")
        for c in post["comments"]:
            lines = _format_comment(c, depth=0, max_depth=args.comment_depth - 1)
            for line in lines:
                print(line)
    print()


if __name__ == "__main__":
    main()
