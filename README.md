# ShortsCrosspost

Watch your own YouTube channels and cross-post new Shorts to your own TikTok account — automatically, with a duplicate ledger so nothing posts twice.

Built for creators and client managers who run several channels: one config file per client, each with its own channels, caption hashtags and style.

## How it works

1. Polls each YouTube channel's RSS feed (no YouTube API key needed)
2. New video detected → claimed in the ledger (never posted twice, even across restarts)
3. Caption built from the exact YouTube title + your hashtags
4. Uploads via TikTok's **official Content Posting API** with your own OAuth token

## Requirements

- Python 3.10+
- A TikTok developer app with Content Posting API access (developers.tiktok.com) and an access token for your account
- Your own video files in the client's `download_dir` (named `<video_id>.mp4`)

> Only cross-post videos you own or have permission to repost. This tool is for your own channels/accounts.

## Usage

```bash
cp config.example.json config.json   # edit channels + hashtags
export TIKTOK_ACCESS_TOKEN=your_token
python3 crosspost.py --dry-run --once   # see what would post
python3 crosspost.py                    # run continuously (60s poll)
```

## Config

| Field | Meaning |
|---|---|
| `youtube_channels` | Channel IDs to watch (one TikTok can have several) |
| `tiktok_handle` | Target account (for your records) |
| `style` | `plain` or `split` (split-screen rendering hook) |
| `hashtags` | Added after the exact video title |
| `download_dir` | Where your `<video_id>.mp4` files live |
| `poll_seconds` | How often to check for new videos |

## Agent skill

Includes `SKILL.md` so Claude Code / Codex agents can run cross-posting for you.

## License

MIT
