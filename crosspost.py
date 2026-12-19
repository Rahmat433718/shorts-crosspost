#!/usr/bin/env python3
"""ShortsCrosspost: watch your own YouTube channels and cross-post new Shorts
to your own TikTok account via the official TikTok Content Posting API.

- Polls YouTube channel RSS feeds (no API key needed)
- Duplicate ledger: a video is marked only AFTER a successful publish,
  so dry runs, missing files and failed uploads never lose a video
- First run seeds the ledger with existing videos instead of posting them
- Per-client config: channels, caption hashtags, privacy level
- Uploads through TikTok's official Content Posting API (your own OAuth token)

You must own (or have permission for) both the YouTube channel and the
TikTok account. See README for TikTok app setup.
"""
import argparse, json, math, os, sys, time, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
CHUNK = 10 * 1024 * 1024  # TikTok requires 5-64 MB chunks (last one may be smaller)


def fetch_latest(channel_id, limit=5):
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "ShortsCrosspost/0.1"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    out = []
    for e in root.findall("a:entry", NS)[:limit]:
        vid = e.findtext("yt:videoId", namespaces=NS)
        title = e.findtext("a:title", namespaces=NS)
        if vid:
            out.append({"id": vid, "title": title or "",
                        "url": f"https://www.youtube.com/shorts/{vid}"})
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def is_short(video_id):
    """True if youtube.com/shorts/<id> serves the Shorts player (no redirect
    to /watch). Returns None when the check itself fails (retry next poll)."""
    req = urllib.request.Request(
        f"https://www.youtube.com/shorts/{video_id}",
        headers={"User-Agent": "ShortsCrosspost/0.1"}, method="HEAD")
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=15) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            return False
        return None
    except Exception:
        return None


class Ledger:
    """Seen-video ledger. mark() is called only after a verified publish
    (or when seeding), never before an upload attempt."""

    def __init__(self, path):
        self.path = Path(path)
        self.existed = self.path.exists()
        self.seen = set(json.loads(self.path.read_text())) if self.existed else set()

    def __contains__(self, vid):
        return vid in self.seen

    def mark(self, vid):
        self.seen.add(vid)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(sorted(self.seen), indent=1))
        tmp.replace(self.path)


def build_caption(title, hashtags):
    tags = " ".join("#" + h.lstrip("#") for h in hashtags)
    return f"{title} {tags}".strip()


def tiktok_upload(video_path, caption, access_token, privacy="SELF_ONLY"):
    """Init + chunked upload via TikTok Content Posting API (FILE_UPLOAD).

    privacy: SELF_ONLY works for unaudited developer apps; use
    PUBLIC_TO_EVERYONE only after TikTok audits your app.
    """
    size = os.path.getsize(video_path)
    total_chunks = max(1, math.ceil(size / CHUNK))
    chunk_size = size if total_chunks == 1 else CHUNK
    init = urllib.request.Request(
        "https://open.tiktokapis.com/v2/post/publish/video/init/",
        data=json.dumps({
            "post_info": {"title": caption, "privacy_level": privacy},
            "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                            "chunk_size": chunk_size,
                            "total_chunk_count": total_chunks},
        }).encode(),
        headers={"Authorization": f"Bearer {access_token}",
                 "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(init, timeout=60) as r:
        data = json.loads(r.read())["data"]
    upload_url, publish_id = data["upload_url"], data["publish_id"]
    with open(video_path, "rb") as f:
        offset = 0
        while offset < size:
            chunk = f.read(chunk_size)
            put = urllib.request.Request(
                upload_url, data=chunk, method="PUT",
                headers={"Content-Type": "video/mp4",
                         "Content-Range": f"bytes {offset}-{offset + len(chunk) - 1}/{size}"})
            with urllib.request.urlopen(put, timeout=600) as r:
                r.read()
            offset += len(chunk)
    return publish_id


def process_once(cfg, ledger, token, dry_run=False, seed=False, log=print):
    """One poll across all clients. Returns number published (or, in dry-run,
    number that would publish). Videos are marked seen only after publish."""
    published = 0
    for client in cfg["clients"]:
        for ch in client["youtube_channels"]:
            try:
                videos = fetch_latest(ch)
            except Exception as e:  # one bad channel must not kill the loop
                log(f"[{client['name']}] feed error for {ch}: {e}")
                continue
            for v in videos:
                if v["id"] in ledger:
                    continue
                if seed:
                    ledger.mark(v["id"])
                    log(f"[{client['name']}] seeded existing: {v['title']}")
                    continue
                if client.get("only_shorts", True):
                    short = is_short(v["id"])
                    if short is None:
                        log(f"[{client['name']}] could not verify Short, retry next poll: {v['title']}")
                        continue
                    if not short:
                        ledger.mark(v["id"])  # long video: never reconsider
                        log(f"[{client['name']}] skipped non-Short: {v['title']}")
                        continue
                caption = build_caption(v["title"], client.get("hashtags", []))
                log(f"[{client['name']}] NEW {v['title']} -> {caption}")
                if dry_run:
                    published += 1
                    continue  # dry-run must NOT mark the ledger
                local = Path(client["download_dir"]) / f"{v['id']}.mp4"
                if not local.exists():
                    log(f"  waiting for file: {local} (download your own video there)")
                    continue  # not marked: retried next poll
                if not token:
                    raise SystemExit("Set TIKTOK_ACCESS_TOKEN (see README)")
                try:
                    pid = tiktok_upload(str(local), caption, token,
                                        client.get("privacy_level", "SELF_ONLY"))
                except Exception as e:
                    log(f"  upload failed, will retry next poll: {e}")
                    continue  # not marked: retried next poll
                ledger.mark(v["id"])  # only now is it done
                published += 1
                log(f"  published, publish_id={pid}")
    return published


def main():
    p = argparse.ArgumentParser(description="Cross-post your YouTube Shorts to TikTok.")
    p.add_argument("--config", default="config.json")
    p.add_argument("--once", action="store_true", help="Check once and exit")
    p.add_argument("--dry-run", action="store_true", help="Detect + print, do not upload or mark")
    p.add_argument("--no-seed", action="store_true",
                   help="On first run, post existing videos instead of seeding them as seen")
    a = p.parse_args()
    cfg = json.loads(Path(a.config).read_text())
    ledger = Ledger(cfg.get("ledger", "seen.json"))
    token = os.environ.get("TIKTOK_ACCESS_TOKEN", "")
    seed = not ledger.existed and not a.no_seed and not a.dry_run
    if seed:
        print("First run: seeding ledger with existing videos (use --no-seed to post them).")
    while True:
        process_once(cfg, ledger, token, dry_run=a.dry_run, seed=seed)
        seed = False
        if a.once:
            break
        time.sleep(cfg.get("poll_seconds", 60))


if __name__ == "__main__":
    main()
