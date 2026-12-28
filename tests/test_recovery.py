"""Outage and version races through the real worker, store and private adapter."""

import contextlib
import sqlite3
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from copilot.inference import Engine
from host import Archive, index_posts, monitor

from .test_store import extraction, source


class Recovery(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        self.a = Archive(":memory:", False, self.engine)
        self.s = self.a.store
        self.addCleanup(self.s.close)
        self.addCleanup(self.engine.release, True)
        self.s.handle({"action": "settings", "enabled": True})
        self.done = threading.Event()
        self.post = source(
            author="Ada",
            published=int(time.time()),
            seen=int(time.time()),
            keep=True,
            inspected=True,
        )
        self.a.preview.capture(None, self.post)

    def test_warm_hour_resets_on_use_and_shutdown_releases_early(self):
        releases = []

        @contextlib.contextmanager
        def launcher():
            try:
                yield object()
            finally:
                releases.append(True)

        with (
            patch("copilot.inference.session", side_effect=launcher) as start,
            patch("copilot.inference.time.monotonic", return_value=100) as clock,
        ):
            self.assertIsNone(self.engine.warm_preview(id, lambda: False))
            start.assert_not_called()
            first = self.engine.use(id)
            clock.return_value += 3599
            self.engine.release()
            self.assertEqual(self.engine.warm_preview(id, lambda: False), first)
            clock.return_value += 3599
            self.engine.release()
            self.assertFalse(releases)
            start.assert_called_once()
            clock.return_value += 1
            self.engine.release()
            self.assertIsNone(self.engine.client)
            self.assertEqual(releases, [True])
            self.engine.use(id)
            self.engine.release(force=True)
            self.assertEqual(releases, [True, True])

    def test_full_database_does_not_stop_indexing(self):
        db = self.s.db
        pages = db.execute("PRAGMA page_count").fetchone()[0]
        db.execute(f"PRAGMA max_page_count={pages}")
        waits = []

        def wait(seconds):
            waits.append(seconds)
            if seconds < 1:
                self.done.set()
                return
            self.assertEqual(len(waits), 1)
            self.assertIsNone(self.s._row("1")["vector"])
            db.execute(f"PRAGMA max_page_count={pages + 100}")

        with (
            patch.object(self.a, "vector", return_value=[1.0] * 8192) as encode,
            patch.object(self.done, "wait", wait),
        ):
            index_posts([self.a], self.done)
        self.assertEqual(waits, [1, 0.35])
        encode.assert_called_once()
        self.assertIsNotNone(self.s._row("1")["vector"])

    def test_disk_full_during_analysis_commit_resumes_without_second_generation(self):
        self.engine.client = object()
        self.engine.session = contextlib.nullcontext()
        db = self.s.db
        # Force an actual SQLITE_FULL partway through the same transaction
        # that changes the post to ready, without filling the machine's disk.
        db.executescript("""
            CREATE TABLE test_growth(data BLOB);
            CREATE TRIGGER consume_space AFTER UPDATE OF machine ON posts
              BEGIN INSERT INTO test_growth VALUES(zeroblob(131072)); END;
        """)
        pages = db.execute("PRAGMA page_count").fetchone()[0]
        db.execute(f"PRAGMA max_page_count={pages}")
        waits = []

        def wait(seconds):
            waits.append(seconds)
            if seconds < 1:
                self.done.set()
                return
            self.assertEqual(len(waits), 1)
            row = self.s._row("1")
            self.assertEqual(row["status"], "running")
            self.assertEqual(row["machine"], "{}")
            self.assertEqual(row["body"], self.post["body"])
            db.execute(f"PRAGMA max_page_count={pages + 100}")

        with (
            patch("host.extract", return_value=extraction()) as generate,
            patch.object(self.done, "wait", wait),
        ):
            monitor([self.a], self.engine, self.done)
        self.assertEqual(waits, [1, 0.06])
        generate.assert_called_once()
        self.assertEqual(self.s._row("1")["status"], "ready")
        self.assertEqual(
            db.execute("SELECT COUNT(*) FROM test_growth").fetchone()[0], 1
        )

    def test_interrupted_revision_read_yields_slot_before_retry(self):
        self.engine.client = object()
        self.engine.session = contextlib.nullcontext()
        original = self.s._row
        waits = []

        def read(post_id):
            if not waits:
                raise sqlite3.OperationalError("temporary I/O failure")
            return original(post_id)

        def wait(seconds):
            waits.append(seconds)
            if seconds < 1:
                self.done.set()
                return
            self.assertEqual(len(waits), 1)
            self.assertEqual(original("1")["status"], "pending")

        with (
            patch.object(self.s, "_row", read),
            patch("host.extract", return_value=extraction()) as generate,
            patch.object(self.done, "wait", wait),
        ):
            monitor([self.a], self.engine, self.done)
        self.assertEqual(waits, [2, 0.06])
        generate.assert_called_once()
        self.assertEqual(self.s._row("1")["status"], "ready")

    def test_interrupted_claim_and_commit_do_not_repeat_generation(self):
        self.engine.client = object()
        self.engine.session = contextlib.nullcontext()
        waits = []

        def wait(seconds):
            waits.append(seconds)
            if seconds < 1:
                self.done.set()
            self.assertLess(len(waits), 6)

        claim, finish = self.s.claim, self.s.finish

        def reclaim():
            if not waits:
                raise sqlite3.OperationalError("disk is full")
            return claim()

        def commit(job, result):
            if len(waits) < 3:
                raise sqlite3.OperationalError("disk is full")
            return finish(job, result)

        with (
            patch.object(self.s, "claim", reclaim),
            patch.object(self.s, "finish", commit),
            patch("host.extract", return_value=extraction()) as generate,
            patch.object(self.done, "wait", wait),
        ):
            monitor([self.a], self.engine, self.done)
        generate.assert_called_once()
        self.assertEqual(waits, [1, 1, 2, 0.06])
        self.assertEqual(self.s._row("1")["status"], "ready")

    def test_preview_commit_failure_requeues_only_the_matching_revision(self):
        job = self.s.claim()
        with patch.object(
            self.s, "finish", side_effect=sqlite3.OperationalError("full")
        ):
            self.a.preview.publish(job, extraction())
            self.a.preview.recover()
            job = self.s.claim()
            self.assertIsNotNone(job)
            self.a.preview.publish(job, extraction())
        self.s.handle({"action": "delete", "id": "1"})
        self.a.preview.recover()
        self.assertIsNone(self.s._row("1"))

    def test_disconnect_then_recover(self):
        waits, launches = [], []

        @contextlib.contextmanager
        def launcher():
            launches.append(True)
            if len(launches) == 1:
                raise RuntimeError("Flint failed to start. Synthetic outage")
            yield object()

        def wait(seconds):
            waits.append(seconds)
            if seconds < 1:
                self.done.set()
                return
            self.assertLess(len(waits), 9)
            self.assertEqual(self.s._row("1")["status"], "pending")
            if len(waits) == 1:
                receipt = self.a.preview.capture(None, dict(self.post, id="2"))
                self.assertTrue(receipt["saved"])
                self.assertEqual(
                    self.s.handle({"action": "search", "q": "Atlas"})["total"], 2
                )

        replies = [
            ConnectionResetError(),
            TimeoutError(),
            HTTPError("local", 503, "offline", None, None),
        ] + [ConnectionError()] * 3
        with (
            patch("copilot.inference.session", launcher),
            patch("host.extract", side_effect=replies + [extraction(), extraction()]),
            patch.object(self.done, "wait", wait),
        ):
            monitor([self.a], self.engine, self.done)
        self.assertEqual(waits[:-1], [2, 4, 8, 16, 32, 60, 60])
        self.assertEqual([self.s._row(i)["status"] for i in ("1", "2")], ["ready"] * 2)

    def test_invalid_result_does_not_block_queue(self):
        self.a.preview.capture(None, dict(self.post, id="2"))
        self.engine.client = object()
        self.engine.session = contextlib.nullcontext()

        def wait(seconds):
            if seconds < 1:
                self.done.set()

        with (
            patch(
                "host.extract", side_effect=[ValueError("Invalid output"), extraction()]
            ),
            patch.object(self.done, "wait", wait),
        ):
            monitor([self.a], self.engine, self.done)
        self.assertEqual(self.s._row("1")["status"], "failed")
        self.assertEqual(self.s._row("2")["status"], "ready")

    def test_recapture_during_outage(self):
        first = self.s.claim()
        self.s.handle({"action": "delete", "id": "1"})
        with patch("copilot.preview.time.time", return_value=time.time() + 2):
            self.assertTrue(
                self.a.preview.capture(None, self.post, int(time.time() * 1000))[
                    "saved"
                ]
            )
        current = self.s.claim()
        self.assertFalse(self.s.defer(first))
        self.assertFalse(self.s.finish(first, extraction()))
        self.assertTrue(self.s.defer(current))
        self.s.handle({"action": "settings", "enabled": False})
        self.assertIsNone(self.s.claim())
        self.s.handle({"action": "settings", "enabled": True})
        fresh = self.s.claim()
        self.assertFalse(self.s.finish(current, extraction()))
        self.assertTrue(self.s.finish(fresh, extraction()))

    def test_expanded_text_survives_late_short_delivery(self):
        old = self.s.claim()
        longer = dict(self.post, body=self.post["body"] + " Extended results.")
        self.s.handle({"action": "capture", "post": longer})
        self.s.handle({"action": "capture", "post": self.post})
        self.assertFalse(self.s.defer(old))
        self.assertFalse(self.s.finish(old, extraction()))
        self.assertEqual(self.s.claim()["body"], longer["body"])
