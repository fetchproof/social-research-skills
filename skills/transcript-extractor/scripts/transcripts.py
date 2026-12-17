#!/usr/bin/env python3
"""Get transcripts for YouTube, TikTok, Facebook and Instagram video URLs in one run.

Usage:
  transcripts.py URL [URL ...] [--timestamps] [--save-dir transcripts/] [--json]

YouTube, TikTok and Facebook return the platform's own captions. Fetchproof has no
Instagram transcript endpoint, so Instagram URLs return the reel's caption text,
marked as a caption, not a transcript.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fp_common import Client, clean, detect_platform, write_json  # noqa: E402


def stamp(seconds):
    s = int(seconds or 0)
    return f"{s // 60}:{s % 60:02d}"


def fetch(c, url):
    p = detect_platform(url)
    item = {"url": url, "platform": p, "kind": "transcript", "language": None, "text": None, "segments": []}
    if p == "youtube":
        b = c.try_get("/v1/youtube/video/transcript", {"url": url}, label=url)
        if b:
            item["language"] = b.get("language")
            item["text"] = clean(b.get("transcript_only_text"))
            item["segments"] = [{"start": float(s.get("startMs") or 0) / 1000, "text": clean(s.get("text"))}
                                for s in b.get("transcript") or []]
    elif p == "tiktok":
        b = c.try_get("/v1/tiktok/video/transcript", {"url": url}, label=url)
        if b:
            item["language"] = b.get("language")
            item["text"] = clean(b.get("text"))
            item["segments"] = [{"start": s.get("start"), "text": clean(s.get("text"))}
                                for s in b.get("transcript_with_timestamp") or []]
    elif p == "facebook":
        b = c.try_get("/v1/facebook/post/transcript", {"url": url}, label=url)
        if b:
            item["text"] = clean(b.get("transcript"))
            item["segments"] = [{"start": s.get("start"), "text": clean(s.get("text"))}
                                for s in b.get("transcript_with_timestamp") or []]
    elif p == "instagram":
        item["kind"] = "caption"
        b = c.try_get("/v1/instagram/post", {"url": url}, label=url)
        m = ((b or {}).get("data") or {}).get("xdt_shortcode_media") or {}
        caps = ((m.get("edge_media_to_caption") or {}).get("edges")) or []
        if caps:
            item["text"] = clean((caps[0].get("node") or {}).get("text"))
        item["owner"] = (m.get("owner") or {}).get("username")
    else:
        c.notes.append(f"Unsupported URL: {url}")
    if p in ("youtube", "tiktok", "facebook") and not item["text"]:
        item["status"] = "no captions returned"
    else:
        item["status"] = "ok" if item["text"] else "nothing returned"
    return item


def slug(url):
    s = re.sub(r"^https?://", "", url)
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_")[:80]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--timestamps", action="store_true", help="print timestamped lines instead of one paragraph")
    ap.add_argument("--save-dir", help="write each transcript to a .txt file in this folder")
    ap.add_argument("--max-credits", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    c = Client(max_credits=a.max_credits)
    items = [fetch(c, u) for u in a.urls]

    if a.save_dir:
        os.makedirs(a.save_dir, exist_ok=True)
        for it in items:
            if it["text"]:
                with open(os.path.join(a.save_dir, slug(it["url"]) + ".txt"), "w", encoding="utf-8") as f:
                    f.write(it["text"] + "\n")

    if a.json:
        print(json.dumps({"items": items, "notes": c.notes, "calls": c.calls, "credits_charged": c.charged},
                         ensure_ascii=False, indent=2))
        return

    for it in items:
        label = "caption only" if it["kind"] == "caption" else "transcript"
        lang = f", {it['language']}" if it.get("language") else ""
        print(f"## {it['platform'] or 'unknown'} ({label}{lang}): {it['url']}\n")
        if it["kind"] == "caption":
            print("_Fetchproof has no Instagram transcript endpoint. This is the reel's written caption._\n")
        if not it["text"]:
            print(f"({it['status']})\n")
            continue
        if a.timestamps and it["segments"]:
            for s in it["segments"]:
                print(f"[{stamp(s['start'])}] {s['text']}")
        else:
            print(it["text"])
        print()
    if c.notes:
        print("Notes:")
        for n in c.notes:
            print(f"- {n}")
        print()
    print(c.credits_line())


if __name__ == "__main__":
    main()
