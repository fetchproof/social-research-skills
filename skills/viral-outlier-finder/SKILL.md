---
name: viral-outlier-finder
description: Find a creator's outlier videos on TikTok, YouTube or Instagram, meaning posts with far more views than that creator's median (for example 3x to 10x), and pull their captions, links and transcripts. Use when the user asks which of a creator's videos went viral, wants outlier or breakout posts from a TikTok, YouTube or Instagram account, or wants hooks from a creator's best-performing posts.
license: MIT
---

# viral-outlier-finder

Give it a creator handle. It lists that creator's recent posts, works out the median view count, ranks posts by views divided by that median, and fetches transcripts for the top outliers.

Scripts are in \`scripts/\` next to this file. They need Python 3.8+ and no packages.

## Setup

\`FETCHPROOF_API_KEY\` must be set. If it isn't, tell the user they can get a key with 100 free credits and no card at https://app.fetchproof.com, then stop.

## Run it

\`\`\`bash
python3 scripts/outliers.py tiktok mrbeast --pages 2
python3 scripts/outliers.py youtube @mkbhd --min-ratio 3 --transcripts 3
python3 scripts/outliers.py youtube @mkbhd --shorts
python3 scripts/outliers.py instagram --urls https://www.instagram.com/reel/AAA/ https://www.instagram.com/reel/BBB/
python3 scripts/outliers.py tiktok mrbeast --json --out outliers.json
\`\`\`

Options: \`--pages\` (TikTok returns 15 posts per page, YouTube about 30 videos or 48 Shorts), \`--min-ratio\` (default 3), \`--top\` (table rows, default 10), \`--transcripts\` (how many outliers get a transcript, default 3), \`--max-credits\` (default 12).

## Or call the API directly

Base URL \`https://api.fetchproof.com\`, header \`x-api-key: $FETCHPROOF_API_KEY\`. Every response includes \`credits_charged\`.

\`\`\`bash
# TikTok: a profile's posts, newest first, 15 per page. Views are aweme_list[].statistics.play_count.
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v3/tiktok/profile/videos?handle=mrbeast"
# next page: add &max_cursor=<max_cursor from the previous response> while has_more is 1

# YouTube: a channel's videos (videos[].viewCountInt) or Shorts (shorts[].viewCountInt)
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/youtube/channel-videos?handle=@mkbhd"
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/youtube/channel/shorts?handle=@mkbhd"

# Transcripts for the outliers
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/tiktok/video/transcript?url=https://www.tiktok.com/@mrbeast/video/7720003025216998670"
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/youtube/video/transcript?url=https://www.youtube.com/watch?v=Od6M0AXpcxQ"

# Instagram: one reel by URL. Views are data.xdt_shortcode_media.video_view_count
# (or play_count when include_play_count=true returns one).
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/instagram/post?url=https://www.instagram.com/reel/Dg72-ZISqqV/&include_play_count=true"

# Instagram: a profile's first 12 reels with play counts
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/instagram/user/reels?handle=nike"
\`\`\`

Python, same calls:

\`\`\`python
import json, os, statistics, urllib.parse, urllib.request

def fp(path, **params):
    url = "https://api.fetchproof.com" + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"x-api-key": os.environ["FETCHPROOF_API_KEY"]})
    return json.load(urllib.request.urlopen(req, timeout=90))

posts = fp("/v3/tiktok/profile/videos", handle="mrbeast")["aweme_list"]
views = [p["statistics"]["play_count"] for p in posts]
med = statistics.median(views)
for p in sorted(posts, key=lambda p: p["statistics"]["play_count"], reverse=True)[:5]:
    print(round(p["statistics"]["play_count"] / med, 1), p["url"], p["desc"][:60])
\`\`\`

## Steps for the agent

1. Work out the platform and handle from the request. For YouTube, ask whether they mean long videos or Shorts if it isn't clear; the two have different view ranges.
2. Run the script with the defaults. Raise \`--pages\` if the user wants a longer history.
3. Print the script's table. Then say, in a few bullets, what the outliers have in common: topic, format, caption style, the first line of the transcript (the spoken hook), collaborators tagged in the caption.
4. Compare each outlier with the creator's typical posts in the same table, and quote captions or transcript lines rather than paraphrasing loosely.
5. Report the \`Notes:\` lines and the credits line.

## Output

A markdown table with ratio, views, likes, comments, date and a linked caption, followed by the caption and transcript of the top outliers. \`--json\` gives the same data as JSON.

## Limits

- The median is over the posts fetched, not the creator's whole history. Very new posts have had less time to collect views, and a pinned post with old views can rank high.
- Some TikTok videos have no captions, so the transcript call returns nothing. That costs 0 credits.
- Instagram: \`/v1/instagram/user/reels\` returned \`404 not_found\` ("Profile not found (or not available signed out)") for every handle tried on Dec 16, 2026, including large public accounts. Until that works, pass reel URLs with \`--urls\`; the script scores them against each other's median. Fetchproof has no Instagram transcript endpoint, so Instagram outliers show the caption only.
- A free account can get \`402 requires_paid_pack\` on some YouTube transcript calls when the direct request hits a bot wall. Those calls are not charged. The script notes it and keeps going.
