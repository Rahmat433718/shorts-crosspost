#!/usr/bin/env python3
"""Tests for crosspost.py — run: python3 -m unittest test_crosspost -v"""
import json, tempfile, unittest
from pathlib import Path
from unittest import mock

import crosspost


def cfg(download_dir):
    return {"clients": [{"name": "c", "youtube_channels": ["UC1"],
                         "hashtags": ["fyp"], "download_dir": str(download_dir)}]}


VID = {"id": "abc123", "title": "Hello", "url": "https://www.youtube.com/shorts/abc123"}


class LedgerSafety(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.ledger = crosspost.Ledger(self.dir / "seen.json")
        patcher = mock.patch.object(crosspost, "fetch_latest", return_value=[VID])
        patcher.start(); self.addCleanup(patcher.stop)
        patcher = mock.patch.object(crosspost, "is_short", return_value=True)
        patcher.start(); self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def test_dry_run_does_not_mark(self):
        n = crosspost.process_once(cfg(self.dir), self.ledger, "", dry_run=True, log=lambda *a: None)
        self.assertEqual(n, 1)
        self.assertNotIn("abc123", self.ledger)

    def test_missing_file_does_not_mark(self):
        crosspost.process_once(cfg(self.dir), self.ledger, "tok", log=lambda *a: None)
        self.assertNotIn("abc123", self.ledger)

    def test_failed_upload_does_not_mark(self):
        (self.dir / "abc123.mp4").write_bytes(b"x")
        with mock.patch.object(crosspost, "tiktok_upload", side_effect=RuntimeError("boom")):
            crosspost.process_once(cfg(self.dir), self.ledger, "tok", log=lambda *a: None)
        self.assertNotIn("abc123", self.ledger)

    def test_success_marks_and_duplicate_skipped(self):
        (self.dir / "abc123.mp4").write_bytes(b"x")
        with mock.patch.object(crosspost, "tiktok_upload", return_value="pid1") as up:
            n1 = crosspost.process_once(cfg(self.dir), self.ledger, "tok", log=lambda *a: None)
            n2 = crosspost.process_once(cfg(self.dir), self.ledger, "tok", log=lambda *a: None)
        self.assertEqual((n1, n2), (1, 0))
        self.assertEqual(up.call_count, 1)
        self.assertIn("abc123", self.ledger)
        # ledger persisted to disk
        self.assertEqual(json.loads((self.dir / "seen.json").read_text()), ["abc123"])

    def test_seed_marks_existing_without_upload(self):
        with mock.patch.object(crosspost, "tiktok_upload") as up:
            n = crosspost.process_once(cfg(self.dir), self.ledger, "tok", seed=True, log=lambda *a: None)
        self.assertEqual(n, 0)
        up.assert_not_called()
        self.assertIn("abc123", self.ledger)

    def test_non_short_skipped_and_marked(self):
        with mock.patch.object(crosspost, "is_short", return_value=False):
            crosspost.process_once(cfg(self.dir), self.ledger, "tok", log=lambda *a: None)
        self.assertIn("abc123", self.ledger)

    def test_feed_error_does_not_crash(self):
        with mock.patch.object(crosspost, "fetch_latest", side_effect=OSError("503")):
            n = crosspost.process_once(cfg(self.dir), self.ledger, "tok", log=lambda *a: None)
        self.assertEqual(n, 0)


if __name__ == "__main__":
    unittest.main()
