# ShortsCrosspost

Watch your own YouTube channels and cross-post new Shorts to your own TikTok account — automatically, with a duplicate ledger so nothing posts twice and nothing gets lost.

Built for creators and client managers who run several channels: one config entry per client, each with its own channels and caption hashtags.

## How it works

1. Polls each YouTube channel's RSS feed (no YouTube API key needed)
2. First run seeds the ledger with existing videos — only genuinely new Shorts post
3. Long (non-Short) uploads are detected and skipped
4. Caption built from the exact YouTube title + your hashtags
5. Uploads via TikTok's **official Content Posting API** with your own OAuth token (chunked upload for large files)
6. A video is marked in the ledger **only after a successful publish** — dry runs, missing files and failed uploads are retried, never lost

## Requirements

- Python 3.10+ (standard library only)
- A TikTok developer app with Content Posting API access (developers.tiktok.com) and an access token for your account
- Your own video files in the client's `download_dir` (named `<video_id>.mp4`)

> **Privacy note:** unaudited TikTok developer apps can only post `SELF_ONLY` (private). The default config uses `SELF_ONLY`; switch `privacy_level` to `PUBLIC_TO_EVERYONE` after TikTok audits your app.
>
> Only cross-post videos you own or have permission to repost. This tool is for your own channels/accounts.

## Usage

```bash
cp config.example.json config.json   # edit channels + hashtags
export TIKTOK_ACCESS_TOKEN=your_token
python3 crosspost.py --dry-run --once   # see what would post (marks nothing)
python3 crosspost.py                    # run continuously (60s poll)
python3 -m unittest test_crosspost      # run the tests
```

## Config

| Field | Meaning |
|---|---|
| `youtube_channels` | Channel IDs to watch (one TikTok can have several) |
| `tiktok_handle` | Target account (for your records) |
| `hashtags` | Added after the exact video title |
| `download_dir` | Where your `<video_id>.mp4` files live |
| `privacy_level` | `SELF_ONLY` (default, unaudited apps) or `PUBLIC_TO_EVERYONE` (after audit) |
| `only_shorts` | Skip long videos (default `true`) |
| `poll_seconds` | How often to check for new videos |

Split-screen rendering lives in the companion tool [splitshorts](https://github.com/Rahmat433718/splitshorts); clipping in [clipshorts](https://github.com/Rahmat433718/clipshorts).

## Agent skill

Includes `SKILL.md` so Claude Code / Codex agents can run cross-posting for you.

## License

MIT
