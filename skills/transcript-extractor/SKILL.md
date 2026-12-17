---
name: transcript-extractor
description: Get transcripts from YouTube, TikTok and Facebook video URLs in one run, as plain text, timestamped lines or JSON, and save them to files. Instagram URLs return the reel's written caption, because Fetchproof has no Instagram transcript endpoint. Use when the user wants a transcript of a video or reel, wants to turn several videos into text for research or summaries, or asks what a video says.
license: MIT
---

# transcript-extractor

Give it one or more video URLs from YouTube, TikTok, Facebook or Instagram. It detects the platform from each URL and returns the text.

Scripts are in \`scripts/\` next to this file. They need Python 3.8+ and no packages.

## Setup

\`FETCHPROOF_API_KEY\` must be set. If it isn't, tell the user they can get a key with 100 free credits and no card at https://app.fetchproof.com, then stop.

## Run it

\`\`\`bash
python3 scripts/transcripts.py "https://www.youtube.com/watch?v=-Cd_JmKG1SM"
python3 scripts/transcripts.py URL1 URL2 URL3 --timestamps
python3 scripts/transcripts.py URL1 URL2 --save-dir transcripts/
python3 scripts/transcripts.py URL1 --json
\`\`\`

## Or call the API directly

\`\`\`bash
# YouTube: transcript[].text with startMs, plus transcript_only_text and language
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/youtube/video/transcript?url=https://www.youtube.com/watch?v=-Cd_JmKG1SM"

# TikTok: text, transcript (WebVTT) and transcript_with_timestamp[].{start,end,text}
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/tiktok/video/transcript?url=https://www.tiktok.com/@mrbeast/video/7720003025216998670"

# Facebook reel or video: transcript and transcript_with_timestamp
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/facebook/post/transcript?url=https://www.facebook.com/reel/1535656380759655"

# Instagram reel: the written caption is data.xdt_shortcode_media.edge_media_to_caption.edges[0].node.text
curl -s -H "x-api-key: $FETCHPROOF_API_KEY" \
  "https://api.fetchproof.com/v1/instagram/post?url=https://www.instagram.com/reel/Dg72-ZISqqV/"
\`\`\`

Node:

\`\`\`js
const routes = {
  youtube: "/v1/youtube/video/transcript",
  tiktok: "/v1/tiktok/video/transcript",
  facebook: "/v1/facebook/post/transcript",
};
for (const url of process.argv.slice(2)) {
  const platform = /youtube|youtu\.be/.test(url) ? "youtube" : /tiktok/.test(url) ? "tiktok" : "facebook";
  const res = await fetch("https://api.fetchproof.com" + routes[platform] + "?" + new URLSearchParams({ url }), {
    headers: { "x-api-key": process.env.FETCHPROOF_API_KEY },
  });
  const data = await res.json();
  console.log(url, data.transcript_only_text ?? data.text ?? data.transcript ?? "(no captions)");
}
\`\`\`

## Steps for the agent

1. Collect the URLs. Mixed platforms are fine.
2. Run the script. Use \`--timestamps\` if the user wants to cite moments, and \`--save-dir\` for long transcripts.
3. Return the transcript, or a summary if the user asked for one. Keep the wording as returned; captions can contain mistakes and censored words.
4. For Instagram, say clearly that the text is the written caption, not a transcript of the audio.
5. If a video returns no captions, say so. Empty transcripts cost 0 credits.

## Output

One section per URL with platform, language when known, and the text. \`--json\` gives \`items[]\` with \`platform\`, \`kind\` (\`transcript\` or \`caption\`), \`text\` and \`segments\`.

## Limits

- Transcripts are the platforms' own captions (manual or auto-generated). Fetchproof does not transcribe audio itself, so videos without captions return nothing.
- Some TikTok videos have no captions. Music-only videos return nothing useful.
- A free account can get \`402 requires_paid_pack\` on some YouTube transcript calls when the direct request hits a bot wall. Those calls are not charged.
