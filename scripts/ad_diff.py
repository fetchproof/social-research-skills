#!/usr/bin/env python3
"""Snapshot a competitor's active ads and diff them against an earlier snapshot.

Usage:
  ad_diff.py --meta "Nike" --google nike.com --out snapshots/nike
  ad_diff.py --meta "Nike" --google nike.com --out snapshots/nike     # run again later: diffs against the last snapshot

Fetchproof covers the Meta Ad Library (Facebook and Instagram ads) and the Google
Ads Transparency Center. It has no TikTok ads endpoint, so TikTok ads are not included.

Snapshots are JSON files named <UTC timestamp>.json inside --out. Each run compares
against the newest earlier snapshot unless --against points at a file.
"""
import argparse
import datetime as dt
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fp_common import Client, clean, md_escape, write_json  # noqa: E402


def meta_ads(c, name, page_id, country, pages):
    ads, cursor, resolved = [], None, {"query": name, "page_id": page_id}
    if not page_id and name:
        b = c.try_get("/v1/facebook/adLibrary/search/companies", {"query": name}, label=f"Meta page lookup for {name}")
        hits = (b or {}).get("searchResults") or []
        if hits:
            exact = [h for h in hits if (h.get("name") or "").lower() == name.lower()]
            pick = (exact or hits)[0]
            page_id = pick.get("page_id")
            resolved.update({"page_id": page_id, "page_name": pick.get("name"),
                             "other_matches": [h.get("name") for h in hits[1:4]]})
        elif b is not None:
            c.notes.append(f"No Meta Ad Library page matched {name!r}")
            return [], resolved
    if not page_id:
        return [], resolved
    for _ in range(max(1, pages)):
        b = c.try_get("/v1/facebook/adLibrary/company/ads",
                      {"pageId": page_id, "country": country, "status": "ACTIVE", "cursor": cursor},
                      label=f"Meta ads for page {page_id}")
        if not b:
            break
        for a in b.get("results") or []:
            s = a.get("snapshot") or {}
            body = ((s.get("body") or {}).get("text")) or ""
            if not body and s.get("cards"):
                body = (s["cards"][0] or {}).get("body") or ""
            ads.append({
                "source": "meta",
                "id": str(a.get("ad_archive_id")),
                "advertiser": a.get("page_name") or s.get("page_name"),
                "format": s.get("display_format"),
                "text": clean(body),
                "title": clean(s.get("title")),
                "cta": s.get("cta_text"),
                "landing": s.get("link_url"),
                "platforms": a.get("publisher_platform") or [],
                "started": (a.get("start_date_string") or "")[:10],
                "url": a.get("url") or f"https://www.facebook.com/ads/library/?id={a.get('ad_archive_id')}",
            })
        cursor = b.get("cursor")
        if not cursor:
            break
    if cursor:
        c.notes.append(f"Meta: more pages exist (stopped after {pages}); raise --pages to include them")
    return ads, resolved


def google_ads(c, domain, advertiser_id, region, pages):
    ads, cursor = [], None
    for _ in range(max(1, pages)):
        b = c.try_get("/v1/google/company/ads",
                      {"domain": domain, "advertiser_id": advertiser_id, "region": region, "cursor": cursor},
                      label=f"Google ads for {domain or advertiser_id}")
        if not b:
            break
        for a in b.get("ads") or []:
            ads.append({
                "source": "google",
                "id": str(a.get("creativeId")),
                "advertiser": a.get("advertiserName"),
                "format": a.get("format"),
                "started": (a.get("firstShown") or "")[:10],
                "last_shown": (a.get("lastShown") or "")[:10],
                "url": a.get("adUrl"),
                "image": a.get("imageUrl"),
            })
        cursor = b.get("cursor")
        if not cursor:
            break
    if cursor:
        c.notes.append(f"Google: more pages exist (stopped after {pages}); raise --pages to include them")
    return ads


def load_previous(out_dir, against):
    if against:
        return against, json.load(open(against, encoding="utf-8"))
    files = sorted(glob.glob(os.path.join(out_dir, "*.json")))
    if not files:
        return None, None
    return files[-1], json.load(open(files[-1], encoding="utf-8"))


def key(ad):
    return f"{ad['source']}:{ad['id']}"


def describe(ad):
    if ad["source"] == "meta":
        text = md_escape(clean(ad.get("text") or ad.get("title"), 90)) or "(no text)"
        extra = f"{ad.get('format') or '?'}, started {ad.get('started') or '?'}"
    else:
        text = f"{ad.get('advertiser') or ''} {ad.get('format') or ''}".strip()
        extra = f"first shown {ad.get('started') or '?'}, last shown {ad.get('last_shown') or '?'}"
    return f"- [{text}]({ad.get('url')}) ({extra})"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--meta", help="brand or Facebook page name, e.g. \"Nike\"")
    ap.add_argument("--meta-page-id", help="Meta Ad Library page id (skips the name lookup)")
    ap.add_argument("--country", default="ALL", help="Meta country filter, e.g. US (default ALL)")
    ap.add_argument("--google", help="advertiser domain, e.g. nike.com")
    ap.add_argument("--google-advertiser-id", help="Google advertiser id (AR...) instead of a domain")
    ap.add_argument("--region", help="Google region, e.g. US (default anywhere)")
    ap.add_argument("--pages", type=int, default=2, help="pages per source (default 2)")
    ap.add_argument("--out", required=True, help="snapshot folder for this competitor")
    ap.add_argument("--against", help="snapshot file to diff against (default: newest in --out)")
    ap.add_argument("--max-credits", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not (a.meta or a.meta_page_id or a.google or a.google_advertiser_id):
        ap.error("give --meta/--meta-page-id and/or --google/--google-advertiser-id")

    prev_path, prev = load_previous(a.out, a.against)
    c = Client(max_credits=a.max_credits)
    ads, resolved = [], {}
    sources_ok = set()
    if a.meta or a.meta_page_id:
        m, resolved = meta_ads(c, a.meta, a.meta_page_id, a.country, a.pages)
        ads += m
        if m:
            sources_ok.add("meta")
    if a.google or a.google_advertiser_id:
        g = google_ads(c, a.google, a.google_advertiser_id, a.region, a.pages)
        ads += g
        if g:
            sources_ok.add("google")

    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    snap = {
        "taken_at": now.isoformat(),
        "inputs": {"meta": a.meta, "meta_page_id": a.meta_page_id, "country": a.country,
                   "google": a.google, "google_advertiser_id": a.google_advertiser_id,
                   "region": a.region, "pages": a.pages},
        "meta_page": resolved,
        "sources_with_ads": sorted(sources_ok),
        "ads": ads,
        "notes": c.notes,
    }
    snap_path = os.path.join(a.out, now.strftime("%Y%m%dT%H%M%SZ") + ".json")
    write_json(snap_path, snap)

    diff = None
    if prev:
        cur = {key(x): x for x in ads}
        old = {key(x): x for x in prev.get("ads") or []}
        prev_sources = set(prev.get("sources_with_ads") or [])
        # Only call an ad "gone" if its source returned ads this run; a failed call is not a killed ad.
        comparable = sources_ok & prev_sources if prev_sources else sources_ok
        diff = {
            "against": prev_path,
            "previous_taken_at": prev.get("taken_at"),
            "new": [cur[k] for k in cur if k not in old and cur[k]["source"] in comparable],
            "gone": [old[k] for k in old if k not in cur and old[k]["source"] in comparable],
            "still_running": [k for k in cur if k in old],
            "sources_compared": sorted(comparable),
        }

    if a.json:
        print(json.dumps({"snapshot": snap_path, "ads": len(ads), "diff": diff, "notes": c.notes,
                          "credits_charged": c.charged}, ensure_ascii=False, indent=2))
        return

    label = a.meta or a.meta_page_id or a.google or a.google_advertiser_id
    print(f"# Ad snapshot: {label}\n")
    counts = {}
    for x in ads:
        counts[x["source"]] = counts.get(x["source"], 0) + 1
    print("Active ads captured: " + (", ".join(f"{v} {k}" for k, v in sorted(counts.items())) or "none"))
    if resolved.get("page_name"):
        print(f"Meta page matched: {resolved['page_name']} (page id {resolved.get('page_id')})"
              + (f"; other matches: {', '.join(filter(None, resolved.get('other_matches') or []))}" if resolved.get("other_matches") else ""))
    print(f"Saved: {snap_path}\n")
    if not diff:
        print("No earlier snapshot, so there is nothing to diff yet. Run the same command again later.")
    else:
        print(f"Compared with {diff['against']} (taken {diff['previous_taken_at']}). "
              f"Sources compared: {', '.join(diff['sources_compared']) or 'none'}.\n")
        print(f"## New since last run ({len(diff['new'])})\n")
        for x in diff["new"]:
            print(describe(x))
        print(f"\n## Gone since last run ({len(diff['gone'])})\n")
        for x in diff["gone"]:
            print(describe(x))
        print(f"\nStill running: {len(diff['still_running'])}")
    if c.notes:
        print("\nNotes:")
        for n in c.notes:
            print(f"- {n}")
    print("\nAn ad missing from a later snapshot can also mean it fell outside the pages fetched, "
          "so check --pages before calling it killed.")
    print(c.credits_line())


if __name__ == "__main__":
    main()
