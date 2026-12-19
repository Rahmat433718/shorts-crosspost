#!/usr/bin/env python3
"""ShortsCrosspost: watch your own YouTube channels and cross-post new Shorts
to your own TikTok account via the official TikTok Content Posting API.

- Polls YouTube channel RSS feeds (no API key needed)
- Duplicate ledger: a video is never posted twice
- Per-client config: channels, style (plain/split), caption hashtags
- Uploads through TikTok's official Content Posting API (your own OAuth token)

You must own (or have permission for) both the YouTube channel and the
TikTok account. See README for TikTok app setup.
"""
import argparse, json, os, sys, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}

def fetch_latest(channel_id, limit=5):
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "ShortsCrosspost/0.1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    out = []
    for e in root.findall("a:entry", NS)[:limit]:
        vid = e.findtext("yt:videoId", namespaces=NS)
        title = e.findtext("a:title", namespaces=NS)
        out.append({"id": vid, "title": title,
                    "url": f"https://www.youtube.com/shorts/{vid}"})
    return out

class Ledger:
    def __init__(self, path):
        self.path = Path(path)
        self.seen = set(json.loads(self.path.read_text())) if self.path.exists() else set()
    def claim(self, vid):
        if vid in self.seen:
            return False
        self.seen.add(vid)
        self.path.write_text(json.dumps(sorted(self.seen), indent=1))
        return True

def build_caption(title, hashtags):
    tags = " ".join("#" + h.lstrip("#") for h in hashtags)
    return f"{title} {tags}".strip()

def tiktok_upload(video_path, caption, access_token):
    """Init + upload via TikTok Content Posting API (FILE_UPLOAD)."""
    size = os.path.getsize(video_path)
    init = urllib.request.Request(
        "https://open.tiktokapis.com/v2/post/publish/video/init/",
        data=json.dumps({
            "post_info": {"title": caption, "privacy_level": "PUBLIC_TO_EVERYONE"},
            "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                            "chunk_size": size, "total_chunk_count": 1},
        }).encode(),
        headers={"Authorization": f"Bearer {access_token}",
                 "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(init, timeout=60) as r:
        data = json.loads(r.read())["data"]
    upload_url, publish_id = data["upload_url"], data["publish_id"]
    put = urllib.request.Request(upload_url, data=Path(video_path).read_bytes(),
        method="PUT", headers={"Content-Type": "video/mp4",
        "Content-Range": f"bytes 0-{size-1}/{size}"})
    with urllib.request.urlopen(put, timeout=600) as r:
        r.read()
    return publish_id

def main():
    p = argparse.ArgumentParser(description="Cross-post your YouTube Shorts to TikTok.")
    p.add_argument("--config", default="config.json")
    p.add_argument("--once", action="store_true", help="Check once and exit")
    p.add_argument("--dry-run", action="store_true", help="Detect + print, do not upload")
    a = p.parse_args()
    cfg = json.loads(Path(a.config).read_text())
    ledger = Ledger(cfg.get("ledger", "seen.json"))
    token = os.environ.get("TIKTOK_ACCESS_TOKEN", "")
    while True:
        for client in cfg["clients"]:
            for ch in client["youtube_channels"]:
                for v in fetch_latest(ch):
                    if not ledger.claim(v["id"]):
                        continue
                    caption = build_caption(v["title"], client.get("hashtags", []))
                    print(f"[{client['name']}] NEW {v['title']} -> {caption}")
                    if a.dry_run:
                        continue
                    local = Path(client["download_dir"]) / f"{v['id']}.mp4"
                    if not local.exists():
                        print(f"  waiting for file: {local} (download your own video there)")
                        continue
                    if not token:
                        sys.exit("Set TIKTOK_ACCESS_TOKEN (see README)")
                    pid = tiktok_upload(str(local), caption, token)
                    print(f"  published, publish_id={pid}")
        if a.once:
            break
        time.sleep(cfg.get("poll_seconds", 60))

if __name__ == "__main__":
    main()
