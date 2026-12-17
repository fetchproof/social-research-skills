---
name: comment-miner
description: Pull comments from Reddit threads, YouTube videos and TikTok videos, including replies, and mine them for customer pain points, feature requests, objections and buying intent, with a link for every quote. Can find Reddit threads about a topic first. Use when the user wants customer research from comments, voice-of-customer quotes, what people complain about or ask for in a subreddit, or to read a whole thread instead of the top few comments.
license: MIT
---

# comment-miner

Give it thread or video URLs, or a Reddit topic. It collects the comments into one list with scores, depth and links, and you group them into pain points, requests, objections and buying signals.

Scripts are in \`scripts/\` next to this file. They need Python 3.8+ and no packages.

## Setup

\`FETCHPROOF_API_KEY\` must be set. If it isn't, tell the user they can get a key with 100 free credits and no card at https://app.fetchproof.com, then stop.

## Run it

\`\`\`bash
python3 scripts/comments.py --search "invoicing" --subreddit freelance --threads 3
python3 scripts/comments.py "https://www.reddit.com/r/freelance/comments/1yjrjzf/how_do_you_handle_a_client_who_goes_quiet_for_a/"
python3 scripts/comments.py "https://www.youtube.com/watch?v=-Cd_JmKG1SM" --pages 2 --replies
python3 scripts/comments.py "https://www.tiktok.com/@mrbeast/video/7719206743171009823" --pages 3 --json --out comments.json
\`\`\`

\`--replies\` also fetches replies on YouTube and TikTok, up to \`--max-reply-calls\` reply calls per thread (default 5). Reddit replies come back nested in the thread response.

## Or call the API directly

\`\`\`bash
# Reddit: find threads (posts[].permalink, posts[].num_comments)
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/reddit/search?query=invoicing&subreddit=freelance&filter=posts"

# Reddit: post plus comments (comments[].body, comments[].replies.items, more.cursor)
curl -s -G -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/reddit/post/comments" \
  --data-urlencode "url=https://www.reddit.com/r/freelance/comments/1yjrjzf/how_do_you_handle_a_client_who_goes_quiet_for_a/"
# more comments: pass &cursor=<more.cursor>. If the cursor is long, POST the same fields as a JSON body instead.

# YouTube: comments (comments[].content, comments[].engagement.likes, continuationToken)
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/youtube/video/comments?url=https://www.youtube.com/watch?v=-Cd_JmKG1SM&order=top"
# replies to one comment: /v1/youtube/video/comment/replies?continuationToken=<comments[].repliesContinuationToken>

# TikTok: comments (comments[].text, comments[].digg_count, comments[].cid, cursor, has_more)
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/tiktok/video/comments?url=https://www.tiktok.com/@mrbeast/video/7719206743171009823"
# replies: /v1/tiktok/video/comment/replies?comment_id=<cid>&url=<video url>
\`\`\`

## Steps for the agent

1. Get URLs, or a topic plus the subreddits where those customers post. With a topic, use \`--search\`.
2. Run the script with \`--json --out comments.json\` when you plan to group a lot of comments.
3. Group comments into: pain points, feature or product requests, objections and price talk, buying intent ("what do you use for", "looking for an alternative to", "switched from"), and workarounds people describe.
4. For each group, quote 2 to 5 comments word for word with their links. Count how many comments support each theme, and give the denominator (for example "7 of 53 comments fetched").
5. Say how complete the pull was. The output shows how many comments were fetched and, for Reddit and TikTok, how many the thread reports.

## Output

Markdown per thread with linked comments, replies indented under their parent. \`--json\` gives every comment with \`platform\`, \`thread\`, \`depth\`, \`author\`, \`text\`, \`score\`, \`date\` and \`url\`.

## Limits

- Reddit comments can come back incomplete. In testing, a thread that reported 36 comments returned 12, with \`more.has_more\` false. The script flags this in \`Notes:\`. Don't describe a Reddit pull as the full thread unless the fetched count matches the reported count.
- Instagram comments need a login, and \`/v1/instagram/post\` returns empty comment lists, so Instagram isn't supported here.
- YouTube can return up to about 1,000 top comments and about 7,000 newest comments per video.
