# Fetchproof social research skills

Four Agent Skills for Claude Code, Cursor and Codex that do social media research with the [Fetchproof API](https://fetchproof.com): finding a creator's outlier videos, tracking competitor ads over time, mining comments, and pulling transcripts.

New accounts get 100 free credits at [app.fetchproof.com](https://app.fetchproof.com), with no card required. Errors, blocked or timed-out requests, invalid requests and cache hits cost nothing. A not-found or empty result is charged only where that operation's published cost says so. Credits never expire, and there is no subscription.

More Fetchproof skills, including creator teardowns, viral hooks, a Meta Ad Library teardown, YouTube transcripts and sponsor discovery, are in [fetchproof/skill](https://github.com/fetchproof/skill).

| Skill | Give it | You get |
|---|---|---|
| [viral-outlier-finder](skills/viral-outlier-finder/SKILL.md) | a TikTok, YouTube or Instagram creator | their posts ranked by views against their median, with captions and transcripts of the top outliers |
| [competitor-ad-diff](skills/competitor-ad-diff/SKILL.md) | a competitor's name or domain | a snapshot of their active Meta and Google ads, and on later runs the ads that are new or gone since last time |
| [comment-miner](skills/comment-miner/SKILL.md) | Reddit, YouTube or TikTok URLs, or a Reddit topic | comments and replies with links, ready to group into pain points, requests and buying signals |
| [transcript-extractor](skills/transcript-extractor/SKILL.md) | video URLs from YouTube, TikTok, Facebook or Instagram | transcripts as text, timestamped lines or JSON (Instagram returns the written caption) |

## Install

Claude Code:

```bash
npx skills add fetchproof/social-research-skills -a claude-code
```

Cursor:

```bash
npx skills add fetchproof/social-research-skills -a cursor
```

Codex:

```bash
npx skills add fetchproof/social-research-skills -a codex
```

Or clone the repo and copy a folder from `skills/` into your agent's skills directory, for example `~/.claude/skills/`. Each skill folder carries its own copy of the script it runs, so it works on its own.

Then set your key:

```bash
export FETCHPROOF_API_KEY=your_key_here
```

The scripts use Python 3.8 or newer and only the standard library.

## Meta and Google Ad Library

Fetchproof gives you programmatic access to the Meta Ad Library and the Google Ad Library (Ads Transparency Center) with just an API key: no Meta identity verification and no subscription. The `competitor-ad-diff` skill ([source](skills/competitor-ad-diff/SKILL.md)) uses these endpoints to snapshot a competitor's active ads and report what is new or gone between runs.

**Meta Ad Library (Facebook and Instagram ads)**

- `GET /v1/facebook/adLibrary/search/ads`: search ads by keyword, with country, language, status, media type, ad type, sort and date-range filters
- `GET /v1/facebook/adLibrary/search/companies`: find an advertiser's Ad Library page id by name
- `GET /v1/facebook/adLibrary/company/ads`: one advertiser's ads by `pageId` or `companyName`, with the same filters

**Google Ad Library (Ads Transparency Center)**

- `GET /v1/google/adLibrary/advertisers/search`: find an advertiser id by name (`region` for non-US advertisers)
- `GET /v1/google/company/ads`: an advertiser's ads by `domain` or `advertiser_id`, with first-shown and last-shown dates where Google publishes them

All paths are on `https://api.fetchproof.com` and take the `x-api-key` header. Walkthroughs: [Facebook Ad Library API guide](https://fetchproof.com/guides/facebook-ad-library-api) and [Google Ads Transparency API guide](https://fetchproof.com/guides/google-ads-transparency-api).

## MCP

If you'd rather give your agent the API directly, Fetchproof runs a hosted MCP server at `https://api.fetchproof.com/mcp`. Send the key as `Authorization: Bearer <key>` or `x-api-key`. Each tool maps to one API endpoint and takes the same parameters.

The unscoped endpoint lists one tool per published operation. To keep the tool list small and save context tokens, add `?platforms=` with a comma-separated list. `tools/list` then returns only those platforms, plus the account and job tools:

- `https://api.fetchproof.com/mcp?platforms=tiktok,instagram`
- `https://api.fetchproof.com/mcp?platforms=facebook,google` (Meta and Google Ad Library tools)

Each tool result includes `credits_charged` and `cache_hit`.

Cursor, in `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "fetchproof": {
      "url": "https://api.fetchproof.com/mcp?platforms=facebook,google",
      "headers": { "Authorization": "Bearer your_key_here" }
    }
  }
}
```

Clients that only run local stdio servers can use `npx -y @fetchproof/mcp` with `FETCHPROOF_API_KEY` in its environment. More setup options are in the [MCP docs](https://docs.fetchproof.com/mcp).

## Scripts

The same scripts are in [`scripts/`](scripts/) if you want to run them without an agent:

```bash
python3 scripts/outliers.py tiktok mrbeast --pages 2
python3 scripts/ad_diff.py --meta "Nike" --google nike.com --out snapshots/nike
python3 scripts/comments.py --search "invoicing" --subreddit freelance --threads 3
python3 scripts/transcripts.py "https://www.youtube.com/watch?v=-Cd_JmKG1SM" "https://www.facebook.com/reel/1535656380759655"
```

Every script prints a credits line and a `Notes:` list for calls that failed or came back partial. `--max-credits` caps spending per run, and `--json` gives machine-readable output.

## Endpoints used

All paths are on `https://api.fetchproof.com` and take the `x-api-key` header. Each skill lists the parameters and response fields it reads.

| Endpoint | Used by |
|---|---|
| `GET /v3/tiktok/profile/videos` | viral-outlier-finder |
| `GET /v1/youtube/channel-videos`, `GET /v1/youtube/channel/shorts` | viral-outlier-finder |
| `GET /v1/instagram/user/reels`, `GET /v1/instagram/post` | viral-outlier-finder, transcript-extractor |
| `GET /v1/tiktok/video/transcript`, `GET /v1/youtube/video/transcript`, `GET /v1/facebook/post/transcript` | viral-outlier-finder, transcript-extractor |
| `GET /v1/facebook/adLibrary/search/companies`, `GET /v1/facebook/adLibrary/company/ads` | competitor-ad-diff |
| `GET /v1/google/company/ads`, `GET /v1/google/adLibrary/advertisers/search` | competitor-ad-diff |
| `GET /v1/reddit/search`, `GET /v1/reddit/post/comments` | comment-miner |
| `GET /v1/youtube/video/comments`, `GET /v1/youtube/video/comment/replies` | comment-miner |
| `GET /v1/tiktok/video/comments`, `GET /v1/tiktok/video/comment/replies` | comment-miner |

The full list is in the [OpenAPI spec](https://api.fetchproof.com/openapi.json).

## Pricing

Prepaid, one-time credit packs. Credits never expire, and there is no subscription.

| Pack | Price | Credits | Per 1,000 credits |
|---|---|---|---|
| Freelance | $27 | 25,000 | $1.08 |
| Pro | $79 | 100,000 | $0.79 |
| Studio | $149 | 250,000 | $0.60 |
| Business | $297 | 500,000 | $0.59 |

New accounts start with 100 free credits, no card required. Errors, blocked or timed-out requests, invalid requests and cache hits cost nothing. A not-found or empty result is charged only where that operation's published cost says so. Current prices are on [fetchproof.com/pricing](https://fetchproof.com/pricing).

## Status

Fetchproof checks its published endpoints every day. The latest results are on the [status page](https://fetchproof.com/status).

## Known limits

- Instagram profile endpoints (`/v1/instagram/user/reels`, `/v1/instagram/profile`) returned 404 for every public handle tried on Dec 16, 2026. Instagram reel lookups by URL worked, so the outlier finder accepts a list of reel URLs instead.
- Fetchproof has no Instagram transcript endpoint and no TikTok ads endpoint.
- Reddit comment responses can hold fewer comments than the thread reports. The comment miner says so when that happens.
- Ad diffs compare the pages fetched. Fetch enough pages to cover the advertiser before reading a missing ad as stopped.

## License

[MIT](LICENSE)
