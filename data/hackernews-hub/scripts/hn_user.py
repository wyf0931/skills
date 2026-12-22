#!/usr/bin/env python3
"""
Hacker News 用户 Profile (Firebase API)

查看用户信息，可选展示最近提交内容。
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed


def _clean_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    for ent, char in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#x27;", "'")]:
        text = text.replace(ent, char)
    return text.strip()


def _ts(unix_ts) -> str:
    if not unix_ts:
        return ""
    try:
        return datetime.fromtimestamp(int(unix_ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(unix_ts)


def get_user(username: str, with_submissions: bool = False, max_submissions: int = 10) -> dict:
    import httpx

    base = "https://hacker-news.firebaseio.com/v0"

    try:
        resp = httpx.get(f"{base}/user/{username}.json", timeout=15.0)
        resp.raise_for_status()
        data = resp.json()

        if not data:
            return {"success": False, "error": f"用户 '{username}' 不存在"}

        user = {
            "id": data.get("id", ""),
            "karma": data.get("karma", 0),
            "created": _ts(data.get("created")),
            "about": _clean_html(data.get("about", "")),
            "total_submissions": len(data.get("submitted", [])),
        }

        if with_submissions and data.get("submitted"):
            ids = data["submitted"][:max_submissions]
            submissions = []
            with httpx.Client(timeout=15.0) as client:
                def fetch(sid):
                    r = client.get(f"{base}/item/{sid}.json")
                    return r.json() if r.status_code == 200 else None

                with ThreadPoolExecutor(max_workers=10) as pool:
                    futures = {pool.submit(fetch, sid): sid for sid in ids}
                    for future in as_completed(futures):
                        try:
                            item = future.result()
                            if item:
                                submissions.append({
                                    "id": item.get("id"),
                                    "type": item.get("type", ""),
                                    "title": item.get("title", ""),
                                    "url": item.get("url", ""),
                                    "score": item.get("score", 0),
                                    "time": _ts(item.get("time")),
                                    "text": _clean_html((item.get("text") or ""))[:200],
                                })
                        except Exception:
                            pass

            # 按原始顺序
            id_order = {sid: i for i, sid in enumerate(ids)}
            submissions.sort(key=lambda s: id_order.get(s["id"], 999))
            user["submissions"] = submissions

        return {"success": True, "user": user}

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return {"success": False, "error": f"用户 '{username}' 不存在"}
        return {"success": False, "error": str(e)}
    except Exception as e:
        return {"success": False, "error": str(e)}


def main():
    p = argparse.ArgumentParser(description="查看 HN 用户 Profile",
        epilog="""示例:
  %(prog)s --user pg
  %(prog)s --user dang --with-submissions
  %(prog)s --user tptacek --with-submissions --max-submissions 5""")
    p.add_argument("--user", "-u", required=True, help="HN 用户名")
    p.add_argument("--with-submissions", "-s", action="store_true", help="展示最近提交内容")
    p.add_argument("--max-submissions", type=int, default=10, help="最多展示提交条数（默认 10）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    result = get_user(args.user, args.with_submissions, args.max_submissions)

    if not result["success"]:
        print(f"❌ {result['error']}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    u = result["user"]
    print(f"\n👤 {u['id']}")
    print(f"   ⭐ Karma: {u['karma']:,}")
    print(f"   📅 注册: {u['created']}")
    print(f"   📊 总提交: {u['total_submissions']:,}")
    if u["about"]:
        print(f"   📝 {u['about'][:300]}")

    if "submissions" in u:
        print(f"\n   最近提交 ({len(u['submissions'])} 条):")
        for i, s in enumerate(u["submissions"], 1):
            title = s["title"] or s["text"][:80] or "(comment)"
            print(f"   [{i}] [{s['type']}] {title}")
            if s["url"]:
                print(f"       🔗 {s['url']}")
            print(f"       ⬆ {s['score']}  📅 {s['time']}")
    print()


if __name__ == "__main__":
    main()
