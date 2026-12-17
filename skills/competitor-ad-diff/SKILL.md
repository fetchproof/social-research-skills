---
name: competitor-ad-diff
description: Track a competitor's active ads in the Meta Ad Library (Facebook and Instagram) and the Google Ads Transparency Center. Saves a JSON snapshot of each run and diffs it against the previous one to show new creatives and ads that stopped running. Use when the user asks what ads a competitor launched or killed, wants to monitor competitor ad creatives over time, or wants a do-it-yourself ad tracking workflow.
license: MIT
---

# competitor-ad-diff

Give it a competitor. It pulls their active Meta ads and Google ads, saves a snapshot, and on later runs lists what is new and what disappeared since the last snapshot.

Scripts are in \`scripts/\` next to this file. They need Python 3.8+ and no packages.

## Setup

\`FETCHPROOF_API_KEY\` must be set. If it isn't, tell the user they can get a key with 100 free credits and no card at https://app.fetchproof.com, then stop.

## Run it

\`\`\`bash
# first run: saves a baseline
python3 scripts/ad_diff.py --meta "Nike" --google nike.com --out snapshots/nike

# later runs: same command, diffs against the newest snapshot in snapshots/nike
python3 scripts/ad_diff.py --meta "Nike" --google nike.com --out snapshots/nike

# one source only, more pages, a specific country
python3 scripts/ad_diff.py --meta "Nike" --country US --pages 4 --out snapshots/nike
python3 scripts/ad_diff.py --meta-page-id 15087023444 --out snapshots/nike
\`\`\`

Keep \`--out\` the same for a competitor and keep the same \`--pages\`, \`--country\` and \`--region\` between runs, or the diff will mix coverage changes with real ones.

## Or call the API directly

\`\`\`bash
# Meta: find the page id for a brand name (searchResults[].page_id)
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/facebook/adLibrary/search/companies?query=Nike"

# Meta: active ads for that page (results[].ad_archive_id, results[].snapshot.body.text, start_date_string)
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/facebook/adLibrary/company/ads?pageId=15087023444&status=ACTIVE&country=ALL"
# next page: add &cursor=<cursor from the previous response>

# Google: ads for a domain (ads[].creativeId, ads[].format, ads[].firstShown, ads[].lastShown)
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/google/company/ads?domain=nike.com"

# Google: look up an advertiser id by name if you don't know the domain
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/google/adLibrary/advertisers/search?query=Nike"
\`\`\`

Node, saving a snapshot:

\`\`\`js
import { writeFileSync } from "node:fs";
const key = process.env.FETCHPROOF_API_KEY;
const get = async (path, params) => {
  const url = "https://api.fetchproof.com" + path + "?" + new URLSearchParams(params);
  const res = await fetch(url, { headers: { "x-api-key": key } });
  return res.json();
};
const meta = await get("/v1/facebook/adLibrary/company/ads", { companyName: "Nike", status: "ACTIVE" });
const google = await get("/v1/google/company/ads", { domain: "nike.com" });
const ads = [
  ...(meta.results ?? []).map((a) => ({ source: "meta", id: String(a.ad_archive_id) })),
  ...(google.ads ?? []).map((a) => ({ source: "google", id: String(a.creativeId) })),
];
writeFileSync("nike-snapshot.json", JSON.stringify({ taken_at: new Date().toISOString(), ads }, null, 2));
\`\`\`

## Steps for the agent

1. Confirm the competitor and which sources to track. Use \`--meta-page-id\` if the name lookup picks the wrong page (the output lists other matches).
2. Run the script. On the first run, summarise what is running now: how many ads per source, formats, repeated offers or hooks in the Meta ad text, and the oldest start dates.
3. On later runs, print the "New" and "Gone" lists, then describe patterns: new angles, formats that keep showing up, creatives that ran a long time before stopping.
4. Before calling an ad killed, check the notes. If the run stopped before the last page, an ad can be missing because it moved to a page that wasn't fetched. Say so.
5. Don't state spend, impressions or results. The Meta Ad Library doesn't publish spend for ordinary commercial ads, and the Google list doesn't include spend.

## Output

Markdown with the counts per source, the snapshot path, and on repeat runs the new and gone ads with links. \`--json\` gives the diff as JSON. Snapshots are \`<UTC timestamp>.json\` files in \`--out\`.

## Limits

- Fetchproof has no TikTok ads endpoint, so TikTok ads are not covered. Meta and Google only.
- Google's ad list gives ids, format, advertiser and dates, not the ad text. Open the \`adUrl\` link to see the creative.
- Result order can shift between runs. In testing, two Nike runs 13 seconds apart differed by one Google ad in and one out, because ads near the page boundary moved. Fetch enough pages to cover the advertiser, and treat single swaps at the edge with suspicion.
- If a source fails on one run, the script skips "gone" for that source instead of reporting every ad as killed.
