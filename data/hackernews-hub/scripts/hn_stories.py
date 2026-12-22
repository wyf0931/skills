#!/usr/bin/env python3
"""
Hacker News 热门排行 (Firebase API)

获取 Top / Best / New / Ask / Show / Job 故事列表。
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed


_STORY_ENDPOINTS = {
    "top": "topstories",
    "best": "beststories",
    "new": "newstories",
    "ask": "askstories",
    "show": "showstories",
    "job": "jobstories",
}


def _ts(unix_ts) -> str:
    if not unix_ts:
        return ""
    try:
        return datetime.fromtimestamp(int(unix_ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(unix_ts)


def get_stories(story_type: str = "top", max_results: int = 20) -> dict:
    import httpx

    endpoint = _STORY_ENDPOINTS.get(story_type)
    if not endpoint:
        return {"success": False, "error": f"未知类型: {story_type}，可选: {list(_STORY_ENDPOINTS.keys())}"}

    base = "https://hacker-news.firebaseio.com/v0"

    try:
        # 获取故事 ID 列表
        resp = httpx.get(f"{base}/{endpoint}.json", timeout=15.0)
        resp.raise_for_status()
        ids = resp.json()[:max_results]

        # 并发获取每个故事的详情
        stories = []
        with httpx.Client(timeout=15.0) as client:
            def fetch_story(sid):
                r = client.get(f"{base}/item/{sid}.json")
                r.raise_for_status()
                return r.json()

            with ThreadPoolExecutor(max_workers=10) as pool:
                futures = {pool.submit(fetch_story, sid): sid for sid in ids}
                for future in as_completed(futures):
                    try:
                        item = future.result()
                        if item:
                            stories.append({
                                "id": item.get("id"),
                                "title": item.get("title", ""),
                                "url": item.get("url", ""),
                                "by": item.get("by", ""),
                                "score": item.get("score", 0),
                                "descendants": item.get("descendants", 0),
                                "time": _ts(item.get("time")),
                                "type": item.get("type", ""),
                                "text": (item.get("text") or "")[:200],
                            })
                    except Exception:
                        pass

        # 保持原始顺序
        id_order = {sid: i for i, sid in enumerate(ids)}
        stories.sort(key=lambda s: id_order.get(s["id"], 999))

        return {"success": True, "type": story_type, "total": len(stories), "stories": stories}

    except Exception as e:
        return {"success": False, "error": str(e)}


def _format(s: dict, i: int) -> str:
    lines = [f"\n{'—'*72}", f"[{i}] {s['title']}"]
    if s["url"]:
        lines.append(f"   🔗 {s['url']}")
    lines.append(f"   👤 {s['by']}  ⬆ {s['score']}  💬 {s['descendants']}  📅 {s['time']}")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="获取 HN 热门排行",
        epilog="""示例:
  %(prog)s --type top --max 20
  %(prog)s --type best --max 10
  %(prog)s --type show --max 15
  %(prog)s --type job --max 10
  %(prog)s --type top --json""")
    p.add_argument("--type", default="top", choices=list(_STORY_ENDPOINTS.keys()), help="故事类型（默认 top）")
    p.add_argument("--max", "-m", type=int, default=20, help="返回条数（默认 20）")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    args = p.parse_args()

    result = get_stories(args.type, args.max)

    if not result["success"]:
        print(f"❌ 获取失败: {result['error']}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        label = {"top": "Top Stories", "best": "Best Stories", "new": "Newest",
                 "ask": "Ask HN", "show": "Show HN", "job": "Jobs"}.get(args.type, args.type)
        print(f"\n📰 {label} ({result['total']} stories)\n")
        for i, s in enumerate(result["stories"], 1):
            print(_format(s, i))
        print()


if __name__ == "__main__":
    main()
