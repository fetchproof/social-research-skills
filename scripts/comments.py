#!/usr/bin/env python3
"""Pull comments from Reddit threads, YouTube videos and TikTok videos into one flat list.

Usage:
  comments.py --search "invoicing software" [--subreddit freelance] [--threads 3]
  comments.py URL [URL ...] [--pages 2] [--replies]

Each comment is printed with its link, score and depth, so you can quote it with a source.
Use --json to get the raw list for your own grouping.
"""
import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fp_common import Client, clean, detect_platform, write_json  # noqa: E402


def unix_date(ts):
    try:
        return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        return ""


def reddit_thread(c, url, pages):
    out, cursor, post = [], None, {}
    complete = False
    for _ in range(max(1, pages)):
        b = c.try_get("/v1/reddit/post/comments", {"url": url, "cursor": cursor}, label=f"Reddit comments {url}")
        if not b:
            break
        post = b.get("post") or post

        def walk(items, depth):
            for cm in items or []:
                out.append({
                    "platform": "reddit", "thread": url, "depth": depth,
                    "author": cm.get("author"), "text": clean(cm.get("body")),
                    "score": cm.get("score"), "date": (cm.get("created_at_iso") or "")[:10],
                    "url": cm.get("url"),
                })
                walk(((cm.get("replies") or {}).get("items")) or [], depth + 1)
        walk(b.get("comments"), 0)
        more = b.get("more") or {}
        if not more.get("has_more") or not more.get("cursor"):
            complete = True
            break
        cursor = more["cursor"]
    if complete and post.get("num_comments") and len(out) < post["num_comments"]:
        complete = False
        c.notes.append(f"Reddit {url}: got {len(out)} of the {post['num_comments']} comments the thread reports; "
                       "the archive behind this endpoint does not always hold every comment")
    return {"platform": "reddit", "url": url, "title": post.get("title"),
            "reported_comments": post.get("num_comments"), "fetched": len(out),
            "complete": complete, "comments": out}


def youtube_thread(c, url, pages, reply_budget):
    out, token, complete = [], None, False
    for _ in range(max(1, pages)):
        params = {"continuationToken": token} if token else {"url": url, "order": "top"}
        b = c.try_get("/v1/youtube/video/comments", params, label=f"YouTube comments {url}")
        if not b:
            break
        for cm in b.get("comments") or []:
            eng = cm.get("engagement") or {}
            out.append({
                "platform": "youtube", "thread": url, "depth": 0,
                "author": (cm.get("author") or {}).get("name"), "text": clean(cm.get("content")),
                "score": eng.get("likes"), "replies": eng.get("replies"),
                "date": (cm.get("publishedTime") or cm.get("publishedTimeText") or "")[:10],
                "url": f"{url}&lc={cm.get('id')}" if "?" in url else f"{url}?lc={cm.get('id')}",
            })
            rt = cm.get("repliesContinuationToken")
            if reply_budget[0] > 0 and rt and (eng.get("replies") or 0) > 0:
                reply_budget[0] -= 1
                rb = c.try_get("/v1/youtube/video/comment/replies", {"continuationToken": rt},
                               label=f"YouTube replies {cm.get('id')}")
                for r in (rb or {}).get("comments") or []:
                    out.append({
                        "platform": "youtube", "thread": url, "depth": 1,
                        "author": (r.get("author") or {}).get("name"), "text": clean(r.get("content")),
                        "score": (r.get("engagement") or {}).get("likes"),
                        "date": (r.get("publishedTime") or r.get("publishedTimeText") or "")[:10],
                        "url": f"{url}&lc={r.get('id')}" if "?" in url else f"{url}?lc={r.get('id')}",
                    })
        token = b.get("continuationToken")
        if not token:
            complete = True
            break
    return {"platform": "youtube", "url": url, "fetched": len(out), "complete": complete, "comments": out}


def tiktok_thread(c, url, pages, reply_budget):
    out, cursor, complete, total = [], None, False, None
    for _ in range(max(1, pages)):
        b = c.try_get("/v1/tiktok/video/comments", {"url": url, "cursor": cursor}, label=f"TikTok comments {url}")
        if not b:
            break
        total = b.get("total", total)
        for cm in b.get("comments") or []:
            out.append({
                "platform": "tiktok", "thread": url, "depth": 0,
                "author": (cm.get("user") or {}).get("unique_id"), "text": clean(cm.get("text")),
                "score": cm.get("digg_count"), "replies": cm.get("reply_comment_total"),
                "date": unix_date(cm.get("create_time")),
            })
            if reply_budget[0] > 0 and cm.get("cid") and (cm.get("reply_comment_total") or 0) > 0:
                reply_budget[0] -= 1
                rb = c.try_get("/v1/tiktok/video/comment/replies", {"comment_id": cm["cid"], "url": url},
                               label=f"TikTok replies {cm['cid']}")
                for r in (rb or {}).get("comments") or []:
                    out.append({
                        "platform": "tiktok", "thread": url, "depth": 1,
                        "author": (r.get("user") or {}).get("unique_id"), "text": clean(r.get("text")),
                        "score": r.get("digg_count"), "date": unix_date(r.get("create_time")),
                    })
        if not b.get("has_more") or b.get("cursor") is None:
            complete = True
            break
        cursor = b["cursor"]
    return {"platform": "tiktok", "url": url, "reported_comments": total, "fetched": len(out),
            "complete": complete, "comments": out}


def find_reddit_threads(c, query, subreddit, n):
    b = c.try_get("/v1/reddit/search", {"query": query, "subreddit": subreddit, "filter": "posts"},
                  label=f"Reddit search {query!r}")
    posts = (b or {}).get("posts") or []
    posts = [p for p in posts if p.get("permalink")]
    posts.sort(key=lambda p: p.get("num_comments") or 0, reverse=True)
    return [(p["permalink"], p.get("title"), p.get("num_comments")) for p in posts[:n]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="*", help="Reddit post, YouTube video or TikTok video URLs")
    ap.add_argument("--search", help="find Reddit threads about this topic first")
    ap.add_argument("--subreddit", help="limit --search to one subreddit")
    ap.add_argument("--threads", type=int, default=3, help="threads to open from --search (default 3)")
    ap.add_argument("--pages", type=int, default=2, help="comment pages per thread (default 2)")
    ap.add_argument("--replies", action="store_true", help="also fetch replies on YouTube and TikTok")
    ap.add_argument("--max-reply-calls", type=int, default=5,
                    help="with --replies, reply calls per thread, spent on the comments with the most replies (default 5)")
    ap.add_argument("--max-credits", type=int, default=15)
    ap.add_argument("--show", type=int, default=40, help="comments to print in markdown (default 40)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write the JSON result to this file")
    a = ap.parse_args()
    if not a.urls and not a.search:
        ap.error("give URLs or --search")

    c = Client(max_credits=a.max_credits)
    urls = list(a.urls)
    found = []
    if a.search:
        found = find_reddit_threads(c, a.search, a.subreddit, a.threads)
        urls += [u for u, _, _ in found]
        if not found:
            c.notes.append(f"Reddit search for {a.search!r} returned no posts")

    threads = []
    for u in urls:
        budget = [a.max_reply_calls if a.replies else 0]
        p = detect_platform(u)
        if p == "reddit":
            threads.append(reddit_thread(c, u, a.pages))
        elif p == "youtube":
            threads.append(youtube_thread(c, u, a.pages, budget))
        elif p == "tiktok":
            threads.append(tiktok_thread(c, u, a.pages, budget))
        else:
            c.notes.append(f"Unsupported URL (Reddit, YouTube and TikTok only): {u}")

    result = {"threads": threads, "search_results": [{"url": u, "title": t, "num_comments": n} for u, t, n in found],
              "notes": c.notes, "calls": c.calls, "credits_charged": c.charged}
    if a.out:
        write_json(a.out, result)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print("# Comments\n")
    for t in threads:
        head = f"## {t['platform']}: {t.get('title') or t['url']}"
        print(head)
        rep = t.get("reported_comments")
        status = "reached the end" if t["complete"] else f"stopped after {a.pages} page(s) or on an error"
        print(f"{t['url']}\n\nFetched {t['fetched']} comments" + (f" (thread reports {rep})" if rep is not None else "")
              + f"; {status}.\n")
        for cm in t["comments"][: a.show]:
            indent = "  " * cm.get("depth", 0)
            score = f"{cm['score']} pts" if cm.get("score") is not None else ""
            link = f" [link]({cm['url']})" if cm.get("url") else ""
            print(f"{indent}- ({score}) {clean(cm['text'], 400)}{link}")
        if len(t["comments"]) > a.show:
            print(f"- ... {len(t['comments']) - a.show} more in --json/--out")
        print()
    if c.notes:
        print("Notes:")
        for n in c.notes:
            print(f"- {n}")
        print()
    print(c.credits_line())


if __name__ == "__main__":
    main()
