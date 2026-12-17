#!/usr/bin/env python3
"""Find a creator's outlier videos: posts with far more views than that creator's median.

Usage:
  outliers.py tiktok mrbeast [--pages 2] [--min-ratio 3] [--transcripts 3]
  outliers.py youtube @mkbhd [--shorts] [--pages 1] [--min-ratio 3] [--transcripts 3]
  outliers.py instagram <handle>            # needs /v1/instagram/user/reels
  outliers.py instagram --urls URL [URL ...] # score a list of reel URLs instead

An outlier ratio is views / median views of the fetched posts. Pinned or very new
posts can skew it; the table shows the posting date so you can judge.
"""
import argparse
import json
import os
import time
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fp_common import Client, ApiError, median, fmt_n, clean, md_escape, write_json  # noqa: E402


def tiktok_posts(c, handle, pages):
    posts, cursor = [], None
    handle = handle.lstrip("@")
    for _ in range(max(1, pages)):
        body = c.try_get("/v3/tiktok/profile/videos", {"handle": handle, "max_cursor": cursor},
                         label=f"TikTok videos for @{handle}")
        if not body:
            break
        for a in body.get("aweme_list") or []:
            st = a.get("statistics") or {}
            posts.append({
                "platform": "tiktok",
                "url": a.get("url") or a.get("share_url"),
                "title": clean(a.get("desc")),
                "views": st.get("play_count"),
                "likes": st.get("digg_count"),
                "comments": st.get("comment_count"),
                "date": (a.get("create_time_utc") or "")[:10],
            })
        if not body.get("has_more") or not body.get("max_cursor"):
            break
        cursor = body["max_cursor"]
    return posts


def youtube_posts(c, handle, pages, shorts):
    posts, token = [], None
    if not handle.startswith("@") and not handle.startswith("UC"):
        handle = "@" + handle
    path = "/v1/youtube/channel/shorts" if shorts else "/v1/youtube/channel-videos"
    key = "channelId" if handle.startswith("UC") else "handle"
    for _ in range(max(1, pages)):
        body = c.try_get(path, {key: handle, "continuationToken": token}, label=f"YouTube list for {handle}")
        if not body:
            break
        items = (body.get("shorts") if shorts else body.get("videos")) or []
        for v in items:
            posts.append({
                "platform": "youtube",
                "url": v.get("url") or f"https://www.youtube.com/watch?v={v.get('id')}",
                "title": clean(v.get("title")),
                "views": v.get("viewCountInt"),
                "likes": v.get("likeCountInt"),
                "comments": v.get("commentCountInt"),
                "date": v.get("publishDate") or v.get("publishedTimeText") or "",
            })
        token = body.get("continuationToken")
        if not token:
            break
    return posts


def instagram_posts(c, handle, urls):
    posts = []
    if urls:
        for u in urls:
            body = c.try_get("/v1/instagram/post", {"url": u, "include_play_count": "true"}, label=u)
            m = ((body or {}).get("data") or {}).get("xdt_shortcode_media") or {}
            if not m:
                continue
            caps = ((m.get("edge_media_to_caption") or {}).get("edges")) or []
            posts.append({
                "platform": "instagram",
                "url": u,
                "title": clean(((caps[0].get("node") or {}).get("text")) if caps else ""),
                "views": m.get("play_count") or m.get("video_play_count") or m.get("video_view_count"),
                "likes": ((m.get("edge_media_preview_like") or {}).get("count")),
                "comments": ((m.get("edge_media_to_parent_comment") or {}).get("count")),
                "date": ts_date(m.get("taken_at_timestamp")),
                "owner": (m.get("owner") or {}).get("username"),
            })
        return posts
    handle = handle.lstrip("@")
    body = c.try_get("/v1/instagram/user/reels", {"handle": handle}, label=f"Instagram reels for @{handle}")
    if not body:
        return posts
    items = body.get("reels") or body.get("items") or []
    for r in items:
        cap = r.get("caption")
        if isinstance(cap, dict):
            cap = cap.get("text")
        posts.append({
            "platform": "instagram",
            "url": r.get("url"),
            "title": clean(cap if isinstance(cap, str) else ""),
            "views": r.get("play_count"),
            "likes": r.get("like_count"),
            "comments": r.get("comment_count"),
            "date": (r.get("taken_at") or "")[:10],
        })
    if not items:
        c.notes.append("Instagram reels response had no list this script recognised; keys: " + ", ".join(list(body)[:12]))
    return posts


def ts_date(ts):
    if not ts:
        return ""
    return time.strftime("%Y-%m-%d", time.gmtime(int(ts)))


def transcript(c, post):
    p = post["platform"]
    if p == "tiktok":
        b = c.try_get("/v1/tiktok/video/transcript", {"url": post["url"]}, label=f"transcript {post['url']}")
        return clean((b or {}).get("text")) or None
    if p == "youtube":
        b = c.try_get("/v1/youtube/video/transcript", {"url": post["url"]}, label=f"transcript {post['url']}")
        return clean((b or {}).get("transcript_only_text")) or None
    return None  # Fetchproof has no Instagram transcript endpoint.


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("platform", choices=["tiktok", "youtube", "instagram"])
    ap.add_argument("handle", nargs="?", default="")
    ap.add_argument("--urls", nargs="*", help="Instagram reel URLs to score against each other")
    ap.add_argument("--pages", type=int, default=2, help="pages of posts to fetch (TikTok 15/page, YouTube about 30)")
    ap.add_argument("--shorts", action="store_true", help="YouTube: use the channel's Shorts tab")
    ap.add_argument("--min-ratio", type=float, default=3.0, help="outlier threshold, views / median (default 3)")
    ap.add_argument("--top", type=int, default=10, help="rows in the table")
    ap.add_argument("--transcripts", type=int, default=3, help="fetch transcripts for the top N outliers")
    ap.add_argument("--max-credits", type=int, default=12)
    ap.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    ap.add_argument("--out", help="also write the JSON result to this file")
    a = ap.parse_args()

    if not a.handle and not a.urls:
        ap.error("give a handle, or --urls for Instagram")

    c = Client(max_credits=a.max_credits)
    if a.platform == "tiktok":
        posts = tiktok_posts(c, a.handle, a.pages)
    elif a.platform == "youtube":
        posts = youtube_posts(c, a.handle, a.pages, a.shorts)
    else:
        posts = instagram_posts(c, a.handle, a.urls)

    scored = [p for p in posts if isinstance(p.get("views"), (int, float))]
    med = median([p["views"] for p in scored])
    for p in scored:
        p["ratio"] = round(p["views"] / med, 2) if med else None
    scored.sort(key=lambda p: p.get("ratio") or 0, reverse=True)
    outliers = [p for p in scored if (p.get("ratio") or 0) >= a.min_ratio]

    for p in outliers[: max(0, a.transcripts)]:
        p["transcript"] = transcript(c, p)

    result = {
        "platform": a.platform,
        "handle": a.handle,
        "posts_fetched": len(posts),
        "posts_with_views": len(scored),
        "median_views": med,
        "min_ratio": a.min_ratio,
        "outliers": outliers,
        "top": scored[: a.top],
        "notes": c.notes,
        "calls": c.calls,
        "credits_charged": c.charged,
    }
    if a.out:
        write_json(a.out, result)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    who = a.handle or f"{len(a.urls or [])} reel URLs"
    print(f"# Outliers: {a.platform} {who}\n")
    if not scored:
        print("No posts with view counts came back.")
    else:
        print(f"Posts fetched: {len(posts)}. Median views: {fmt_n(med)}. "
              f"Outliers at {a.min_ratio:g}x median or more: {len(outliers)}.\n")
        print("| Ratio | Views | Likes | Comments | Date | Post |")
        print("|---|---|---|---|---|---|")
        for p in scored[: a.top]:
            title = md_escape(clean(p["title"], 70)) or "(no caption)"
            link = f"[{title}]({p['url']})" if p.get("url") else title
            r = f"{p['ratio']:.1f}x" if p.get("ratio") is not None else "?"
            print(f"| {r} | {fmt_n(p['views'])} | {fmt_n(p.get('likes'))} | {fmt_n(p.get('comments'))} | {p.get('date') or ''} | {link} |")
        shown = [p for p in outliers[: max(0, a.transcripts)]]
        if shown:
            print("\n## Hooks and transcripts of the top outliers\n")
            for p in shown:
                print(f"### {p.get('ratio')}x: {p['url']}")
                print(f"Caption: {clean(p['title'], 300) or '(none)'}")
                if p["platform"] == "instagram":
                    print("Transcript: not available (Fetchproof has no Instagram transcript endpoint).")
                elif p.get("transcript"):
                    print(f"Transcript: {clean(p['transcript'], 1200)}")
                else:
                    print("Transcript: none returned (no captions, or the call failed; see notes).")
                print()
    if c.notes:
        print("\nNotes:")
        for n in c.notes:
            print(f"- {n}")
    print(f"\n{c.credits_line()}")


if __name__ == "__main__":
    main()
