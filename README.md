# Fetchproof social research skills

Four Agent Skills for Claude Code, Cursor and Codex that do social media research with the [Fetchproof API](https://fetchproof.com): finding a creator's outlier videos, tracking competitor ads over time, mining comments, and pulling transcripts.

New accounts get 100 free credits at [app.fetchproof.com](https://app.fetchproof.com), with no card required. Errors, timeouts and cache hits cost 0 credits, and credits never expire.

| Skill | Give it | You get |
|---|---|---|
| [viral-outlier-finder](skills/viral-outlier-finder/SKILL.md) | a TikTok, YouTube or Instagram creator | their posts ranked by views against their median, with captions and transcripts of the top outliers |
| [competitor-ad-diff](skills/competitor-ad-diff/SKILL.md) | a competitor's name or domain | a snapshot of their active Meta and Google ads, and on later runs the ads that are new or gone since last time |
| [comment-miner](skills/comment-miner/SKILL.md) | Reddit, YouTube or TikTok URLs, or a Reddit topic | comments and replies with links, ready to group into pain points, requests and buying signals |
| [transcript-extractor](skills/transcript-extractor/SKILL.md) | video URLs from YouTube, TikTok, Facebook or Instagram | transcripts as text, timestamped lines or JSON (Instagram returns the written caption) |

## Install

Claude Code:

\`\`\`bash
npx skills add fetchproof/social-research-skills -a claude-code
\`\`\`

Cursor:

\`\`\`bash
npx skills add fetchproof/social-research-skills -a cursor
\`\`\`

Codex:

\`\`\`bash
npx skills add fetchproof/social-research-skills -a codex
\`\`\`

Or clone the repo and copy a folder from \`skills/\` into your agent's skills directory, for example \`~/.claude/skills/\`. Each skill folder carries its own copy of the script it runs, so it works on its own.

Then set your key:

\`\`\`bash
export FETCHPROOF_API_KEY=your_key_here
\`\`\`

The scripts use Python 3.8 or newer and only the standard library.

## MCP

If you'd rather give your agent the API directly, Fetchproof runs an MCP server at \`https://api.fetchproof.com/mcp\`. Send the key as \`Authorization: Bearer <key>\` or \`x-api-key\`. Each tool maps to one API endpoint and takes the same parameters.

Cursor, in \`.cursor/mcp.json\`:

\`\`\`json
{
  "mcpServers": {
    "fetchproof": {
      "url": "https://api.fetchproof.com/mcp",
      "headers": { "Authorization": "Bearer your_key_here" }
    }
  }
}
\`\`\`

Clients that only run local stdio servers can use \`npx -y @fetchproof/mcp\` with \`FETCHPROOF_API_KEY\` in its environment. More setup options are in the [MCP docs](https://docs.fetchproof.com/mcp).

## Scripts

The same scripts are in [\`scripts/\`](scripts/) if you want to run them without an agent:

\`\`\`bash
python3 scripts/outliers.py tiktok mrbeast --pages 2
python3 scripts/ad_diff.py --meta "Nike" --google nike.com --out snapshots/nike
python3 scripts/comments.py --search "invoicing" --subreddit freelance --threads 3
python3 scripts/transcripts.py "https://www.youtube.com/watch?v=-Cd_JmKG1SM" "https://www.facebook.com/reel/1535656380759655"
\`\`\`

Every script prints a credits line and a \`Notes:\` list for calls that failed or came back partial. \`--max-credits\` caps spending per run, and \`--json\` gives machine-readable output.

## Endpoints used

All paths are on \`https://api.fetchproof.com\` and take the \`x-api-key\` header. Each skill lists the parameters and response fields it reads.

| Endpoint | Used by |
|---|---|
| \`GET /v3/tiktok/profile/videos\` | viral-outlier-finder |
| \`GET /v1/youtube/channel-videos\`, \`GET /v1/youtube/channel/shorts\` | viral-outlier-finder |
| \`GET /v1/instagram/user/reels\`, \`GET /v1/instagram/post\` | viral-outlier-finder, transcript-extractor |
| \`GET /v1/tiktok/video/transcript\`, \`GET /v1/youtube/video/transcript\`, \`GET /v1/facebook/post/transcript\` | viral-outlier-finder, transcript-extractor |
| \`GET /v1/facebook/adLibrary/search/companies\`, \`GET /v1/facebook/adLibrary/company/ads\` | competitor-ad-diff |
| \`GET /v1/google/company/ads\`, \`GET /v1/google/adLibrary/advertisers/search\` | competitor-ad-diff |
| \`GET /v1/reddit/search\`, \`GET /v1/reddit/post/comments\` | comment-miner |
| \`GET /v1/youtube/video/comments\`, \`GET /v1/youtube/video/comment/replies\` | comment-miner |
| \`GET /v1/tiktok/video/comments\`, \`GET /v1/tiktok/video/comment/replies\` | comment-miner |

The full list is in the [OpenAPI spec](https://api.fetchproof.com/openapi.json).

## Known limits

- Instagram profile endpoints (\`/v1/instagram/user/reels\`, \`/v1/instagram/profile\`) returned 404 for every public handle tried on Dec 16, 2026. Instagram reel lookups by URL worked, so the outlier finder accepts a list of reel URLs instead.
- Fetchproof has no Instagram transcript endpoint and no TikTok ads endpoint.
- Reddit comment responses can hold fewer comments than the thread reports. The comment miner says so when that happens.
- Ad diffs compare the pages fetched. Fetch enough pages to cover the advertiser before reading a missing ad as stopped.

## License

[MIT](LICENSE)
