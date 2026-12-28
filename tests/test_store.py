"""Contract and ordering checks. All data is synthetic and isolated."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from copilot.store import DAY, Store

NOW = 1777777777


def source(pid="1", *, age=1, **fields):
    return dict(
        {
            "id": str(pid),
            "handle": f"reader{pid}",
            "body": "Atlas now works on laptop GPUs.",
            "published": NOW - age,
            "seen": NOW - age,
        },
        **fields,
    )


def extraction(**fields):
    tools = fields.get("tools", [])
    return dict(
        action="background",
        category="Intelligence",
        kind=fields.get("kind", "other"),
        take="",
        tools=list(dict.fromkeys([fields.get("product", "Atlas"), *tools])),
        origin=fields.get("origin", "authored"),
    )


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        clock = patch("copilot.store.time.time", return_value=NOW)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.store = Store(":memory:", demo=True)
        self.addCleanup(self.store.close)

    def call(self, action, **kw):
        return self.store.handle(dict(action=action, **kw))

    def test_capture_is_idempotent_even_when_receipt_is_lost(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "personal.db"
            db = Store(path)
            event = {"action": "capture", "post": source()}
            db.handle(event)
            db.close()
            with self.assertRaises(ValueError):
                Store(path, demo=True)
            db = Store(path)
            try:
                with self.assertRaises(PermissionError):
                    db.reset()
                db.handle(event)
                self.assertEqual(db.handle({"action": "overview"})["total"], 1)
                self.assertEqual(
                    db.handle({"action": "get", "id": "1"})["status"], "offline"
                )
                db.handle({"action": "settings", "enabled": True})
                job = db.claim()
                db.close()
                db = Store(path)
                restart = db.claim()
                self.assertNotEqual(job["rev"], restart["rev"])
                self.assertFalse(db.finish(job, extraction()))
                self.assertTrue(db.finish(restart, extraction()))
            finally:
                db.close()

    def test_dashboard_counts_completed_saved_posts_once(self):
        def analyzed():
            return self.call("overview")["analyzed"]

        self.assertEqual(analyzed(), 0)
        self.call("settings", enabled=True)
        self.store.ingest(source(), extraction())
        self.call("capture", post=source())
        self.call("capture", post=source("2"))
        self.assertEqual(analyzed(), 1)
        job = self.store.claim()
        self.assertEqual(analyzed(), 1)
        self.store.fail(job, "GPU offline")
        self.assertEqual(analyzed(), 1)
        self.store.retry()
        self.store.finish(self.store.claim(), extraction())
        self.assertEqual(analyzed(), 2)
        self.call("delete", id="1")
        self.assertEqual(analyzed(), 1)

    def test_manual_correction_during_expansion_and_retry(self):
        self.call("settings", enabled=True)
        self.call("capture", post=source(body="Atlas…"))
        stale = self.store.claim()
        self.call(
            "edit", id="1", changes={"finding": "Correction", "topics": ["My topic"]}
        )
        self.call("capture", post=source())
        self.assertFalse(self.store.finish(stale, extraction()))
        next_job = self.store.claim()
        self.assertTrue(self.store.fail(next_job, "GPU offline"))
        self.assertEqual(self.call("overview")["failed"], 1)
        self.store.retry()
        job = self.store.claim()
        self.assertFalse(self.store.finish(next_job, extraction()))
        self.assertTrue(self.store.finish(job, extraction()))
        p = self.call("get", id="1")
        self.assertEqual(
            (p["finding"], p["topics"], p["take"]), ("Correction", ["My topic"], "")
        )
        self.assertEqual(self.call("search", q="Correction")["total"], 1)
        self.assertFalse(
            self.store.db.execute(
                "SELECT 1 FROM links WHERE kind IN ('topic','technique')"
            ).fetchone()
        )
        self.assertEqual(
            self.call("edit", id="1", changes={"finding": None})["take"],
            extraction()["take"],
        )

    def test_delete_while_working_tombstones_replay_and_revokes_derivatives(self):
        self.call("settings", enabled=True)
        self.store.ingest(source(), extraction())
        self.call("edit", id="1", changes={"note": "private", "bookmarked": True})
        self.assertTrue(self.store.add_vector(self.store.unindexed(), [1, 0]))
        self.call("delete", id="1")
        self.assertEqual(self.call("overview")["pitches"], [])
        self.assertEqual(self.call("search", q="private")["total"], 0)
        self.assertEqual(self.store.pitch_candidates("Atlas"), [])
        self.call("capture", post=source("2"))
        job = self.store.claim()
        self.call("delete", id="2")
        self.assertFalse(self.store.finish(job, extraction()))
        self.assertFalse(self.store.add_vector(job, [1, 0]))
        self.assertFalse(self.store.fail(job, "late failure"))
        self.call("capture", post=source("2", xbookmark=True))
        self.assertEqual(self.call("overview")["total"], 0)
        self.assertIsNone(self.call("panel", id="2")["post"])

    def test_retry_reset_and_settings_invalidate_stale_jobs(self):
        self.call("settings", enabled=True)
        for i in range(1, 4):
            self.call("capture", post=source(i, xbookmark=i == 2))
        self.call("panel", id="3")
        inspected = self.store.claim()
        self.assertEqual(inspected["id"], "3")
        self.assertEqual(self.store.claim()["id"], "2")
        self.call("settings", enabled=False)
        self.assertIsNone(self.store.claim())
        self.assertFalse(self.store.finish(inspected, extraction()))
        self.store.reset()
        self.call("settings", enabled=True)
        self.call("capture", post=source(3))
        new = self.store.claim()
        self.assertFalse(self.store.finish(inspected, extraction()))
        with self.assertRaises(ValueError):
            self.store.finish(new, {"action": "invalid"})
        self.assertEqual(self.call("search", q="laptop")["total"], 1)
        self.assertTrue(self.store.finish(new, extraction()))

    def test_panel_counts_before_limiting_and_does_not_expose_notes(self):
        self.store.ingest(source(note="private"), extraction())
        for i in range(2, 12):
            self.store.ingest(source(i, age=i, note="private"), extraction())
        self.store.ingest(source(12, handle="Reader2", age=2 * DAY), extraction())
        self.store.ingest(source(13, handle="READER1"), extraction())
        self.store.ingest(source(14, age=2 * DAY + 1), extraction())
        self.store.ingest(source(15, age=-1), extraction())
        self.store.ingest(
            source(16, body="AtlasPlus is different"), extraction(product="AtlasPlus")
        )
        result = self.call("panel", id="1")
        self.assertEqual(
            (result["count"], result["authors"], len(result["others"])), (11, 10, 8)
        )
        self.assertEqual(result["others"][0]["id"], "2")
        self.assertNotIn("private", repr(result))
        self.assertTrue(result["post"]["inspected"])

    def test_hybrid_search_filters_and_private_notes(self):
        self.store.ingest(source(1, note="sensitive", bookmarked=True), extraction())
        self.store.add_vector(self.store.unindexed(), [1, 0])
        self.store.ingest(
            source(2, body="Another device", age=3 * DAY), extraction(product="Device")
        )
        self.store.add_vector(self.store.unindexed(), [0, 1])
        self.assertEqual(self.call("search", q="sensitive")["total"], 1)
        self.assertEqual(
            self.call("search", q="sensitive", excludeNotes=True)["total"], 0
        )
        match = self.call(
            "search",
            q="portable",
            vector=[1, 0],
            excludeNotes=True,
            author="@READER1",
            filter="bookmarked",
            category="Intelligence",
            subject="atlas",
            hours=48,
        )
        self.assertEqual(match["total"], 1)
        self.assertEqual(match["posts"][0]["note"], "")
        self.assertEqual(self.call("search", hours=48)["total"], 1)
        self.assertEqual(self.call("search", limit=1, offset=1)["posts"][0]["id"], "2")

    def test_encounter_date_and_exact_text_are_independent_of_publication(self):
        self.store.ingest(
            source(1, age=20 * DAY, seen=NOW - 30, bookmarked=True), extraction()
        )
        self.store.ingest(
            source(
                2, age=30, body="Unrelated", bookmarked=True, note="Atlas now works"
            ),
            extraction(title="Atlas now works"),
        )
        args = dict(hours=24, filter="bookmarked", q="ATLAS NOW", originalOnly=True)
        self.assertEqual(self.call("search", **args)["total"], 0)
        hits = self.call("search", lastSeen=True, **args)["posts"]
        self.assertEqual([p["id"] for p in hits], ["1"])
        self.assertEqual(self.call("panel", id="2")["count"], 0)
        self.assertEqual(self.call("search", q="Atlas now")["total"], 2)

    def test_retention_and_unbookmark_are_distinct(self):
        self.store.ingest(source(1, age=5 * DAY, bookmarked=True))
        self.store.ingest(source(2, age=5 * DAY, note="keep"))
        self.store.ingest(source(3, age=5 * DAY))
        self.call("settings", retention=2)
        self.assertEqual(self.call("overview")["total"], 2)
        self.call("edit", id="1", changes={"bookmarked": False})
        self.assertEqual(self.call("search", filter="bookmarked")["total"], 0)
        self.assertTrue(self.call("get", id="1"))
        self.call("capture", post=source(1, xbookmark=True))
        self.assertFalse(self.call("get", id="1")["bookmarked"])
        self.clock.return_value += 3 * DAY
        self.assertEqual(self.call("overview")["total"], 1)
        self.assertEqual(self.call("search", filter="annotated")["total"], 1)

    def test_concurrent_replays(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(
                pool.map(
                    lambda i: self.call("capture", post=source(i % 10, read=i >= 10)),
                    range(100),
                )
            )
        self.assertEqual(self.call("search", filter="read")["total"], 10)


if __name__ == "__main__":
    unittest.main()
