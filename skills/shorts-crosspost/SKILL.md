---
name: shorts-crosspost
description: Cross-post new YouTube Shorts to TikTok automatically. Use when the user wants their own YouTube channel videos posted to their own TikTok, client channel management, or duplicate-safe cross-posting.
---

# ShortsCrosspost

Watch YouTube channels (RSS) and post new Shorts to TikTok via the official Content Posting API, with a ledger preventing duplicates.

```bash
cp config.example.json config.json
export TIKTOK_ACCESS_TOKEN=your_token
python3 crosspost.py --dry-run --once
python3 crosspost.py
```

Only for channels/accounts the user owns or has permission for.
