"""Private archive regression tests. No real posts or desktop required."""

import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch

from copilot.inference import Engine
from host import Archive

from .test_store import extraction, source


class HoverTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        self.engine.client = object()
        self.a = Archive(":memory:", False, self.engine)
        self.s = self.a.store
        self.addCleanup(self.s.close)
        self.s.handle(dict(action="settings", enabled=True))
        self.done = threading.Event()
        self.post = source(
            author="Ada",
            seen=int(time.time()),
            published=int(time.time()),
            keep=True,
            inspected=True,
        )
        self.p = self.a.preview

    def send(self, action="preview", token="a", **changes):
        return self.a.dispatch(
            dict(
                action=action,
                token=token,
                post=dict(self.post, **changes),
                receipt=True,
            )
        )

    def test_invalidated_preview_keeps_receipt(self):
        self.assertTrue(self.send())
        result = extraction()
        result.update(
            action="strengthens",
            target="1234",
            question="Should we test this?",
            evidence=self.post["body"],
            addition="Check the constraints.",
        )
        self.p.current.result = result
        self.assertTrue(self.send("capture")["saved"])
        self.assertEqual(self.s._row("1")["status"], "failed")
        self.assertFalse(self.s.handle(dict(action="overview"))["pitches"])

    def test_recapture_fences_old_work_answers_and_removal_reviews(self):
        self.send("capture")
        original = self.s.claim()
        review = self.s.handle(dict(action="previewDelete", ids=["1"]))
        self.s.handle(
            dict(action="deleteMany", ids=["1"], signature=review["signature"])
        )
        self.assertFalse(self.send())
        rejected = self.send("capture")
        self.assertFalse(rejected["saved"])
        self.assertIsNone(self.s._row("1"))
        retry = dict(action="resave", post=self.post, removedRev=rejected["removedRev"])
        self.assertTrue(self.a.dispatch(retry)["saved"])
        self.assertTrue(self.a.dispatch(retry)["previous"])
        self.assertTrue(
            self.s.handle(
                dict(action="deleteMany", ids=["1"], signature=review["signature"])
            )["changed"]
        )
        fresh = self.s.claim()
        self.assertFalse(self.s.finish(original, extraction()))
        self.assertTrue(self.s.finish(fresh, extraction()))
        ask = self.a.ask
        ask.run(
            ask.begin(dict(token="before", question="Atlas", scope=dict(tool="Atlas")))
        )
        self.assertTrue(ask.valid("before"))
        self.s.handle(dict(action="delete", id="1"))
        with self.assertRaises(ValueError):
            self.a.dispatch(retry)
        retry["removedRev"] = self.send("capture")["removedRev"]
        self.a.dispatch(retry)
        ask.save("before", "1.2s")
        self.assertEqual(
            self.s.handle(dict(action="savedAnswer", token="before"))["missing"], 1
        )
        self.assertFalse(ask.valid("before"))
        self.s.finish(self.s.claim(), extraction())
        ask.run(
            ask.begin(dict(token="after", question="Atlas", scope=dict(tool="Atlas")))
        )
        self.assertTrue(ask.valid("after"))

    def test_reanalyze_keeps_manual_changes_and_adds_secondary_tool(self):
        post = dict(self.post, body="Atlas works with Cedar.")
        self.s.ingest(post, extraction())
        self.s.handle(
            dict(
                action="edit",
                id="1",
                changes=dict(
                    note="mine", topics=["My topic"], toolAliases={"Atlas": "Atlas 4.0"}
                ),
            )
        )
        self.a.dispatch(dict(action="reanalyze", id="1"))
        job = self.s.claim()
        self.a.dispatch(dict(action="reanalyze", id="1"))
        self.assertIsNone(self.s.claim())
        self.assertTrue(self.s.finish(job, extraction(tools=["Atlas", "Cedar"])))
        result = self.s.handle(dict(action="get", id="1"))
        self.assertEqual(result["tools"], ["Atlas 4.0", "Cedar"])
        self.assertEqual(result["note"], "mine")
        self.assertEqual(result["topics"], ["My topic"])
        self.assertTrue(result["kept"])
        self.assertEqual(self.s.handle(dict(action="search", tool="Cedar"))["total"], 1)

    def test_isolated_and_cancelled(self):
        self.assertTrue(self.send())
        writes = self.s.db.total_changes
        with patch("copilot.preview.extract", return_value=extraction()):
            self.p.run(self.done)
        self.assertEqual(self.s.db.total_changes, writes)
        self.assertEqual(self.s.handle(dict(action="overview"))["total"], 0)
        self.assertEqual(self.s.handle(dict(action="search"))["posts"], [])
        self.assertFalse(self.s.pitch_candidates(self.post["body"]))
        now, view = self.s.snapshot()
        try:
            self.assertEqual(view._search({}, now)["total"], 0)
        finally:
            view.db.close()
        self.send("cancelPreview")
        self.assertIsNone(self.p.current)
        self.assertFalse(self.s.db.execute("select * from tombstones").fetchall())

    def test_late_reply_after_cancellation_cannot_attach_to_a_new_hover(self):
        self.assertTrue(self.send())
        writes = self.s.db.total_changes

        def reply_after_pointer_moves(*args):
            self.send("cancelPreview")
            self.send(token="b", id="2")
            return extraction()

        with patch(
            "copilot.preview.extract", side_effect=reply_after_pointer_moves
        ) as model:
            self.p.run(self.done)
            model.assert_called_once()

        self.assertEqual(self.s.db.total_changes, writes)
        self.assertEqual(self.p.current.token, "b")
        self.assertIsNone(self.p.current.result)
        self.assertTrue(self.send("capture", token="b", id="2")["saved"])
        self.assertEqual(self.s._row("2")["status"], "pending")
        self.assertIsNone(self.s._row("1"))

    def test_preserve_existing(self):
        self.s.ingest(self.post, extraction())
        self.s.handle(
            dict(action="edit", id="1", changes=dict(note="local", finding="fixed"))
        )
        before = dict(self.s._row("1"))
        self.assertFalse(self.send())
        self.send("cancelPreview")
        self.assertEqual(before, dict(self.s._row("1")))
        self.assertTrue(self.send("capture")["previous"])
        self.assertFalse(self.s.claim())

    def test_different_id_version_author_or_token_never_promoted(self):
        for changed in [
            dict(body="Other"),
            dict(handle="Other"),
            dict(id="2"),
            dict(token="b"),
            dict(published=1),
        ]:
            with self.subTest(changed=changed):
                self.send()
                with patch("copilot.preview.extract", return_value=extraction()):
                    self.p.run(self.done)
                self.send("capture", **changed)
                self.assertEqual(
                    self.s._row(changed.get("id", "1"))["status"], "pending"
                )
                self.s.db.execute("delete from posts")
                self.s.db.commit()
                self.p.cancel()

    def test_completed_promotion_and_duplicate_delivery(self):
        self.send()
        with patch("copilot.preview.extract", return_value=extraction()) as run:
            self.p.run(self.done)
            self.assertEqual(self.send("capture"), dict(saved=True, previous=False))
            self.assertTrue(self.send("capture")["previous"])
            self.assertFalse(self.p.run(self.done))
            self.assertEqual(run.call_count, 1)
        self.assertEqual(self.s._row("1")["status"], "ready")
        self.assertFalse(self.s.claim())

    def test_promote_running_inference_and_ignore_late_result_after_delete(self):
        for delete in (False, True):
            self.send()
            started, release = threading.Event(), threading.Event()

            def model(*args):
                started.set()
                release.wait(3)
                return extraction()

            with (
                patch("copilot.preview.extract", side_effect=model) as run,
                ThreadPoolExecutor(1) as pool,
            ):
                task = pool.submit(self.p.run, self.done)
                self.assertTrue(started.wait(2))
                self.assertTrue(self.send("capture")["saved"])
                self.assertFalse(self.s.claim())
                if delete:
                    self.a.dispatch(dict(action="delete", id="1"))
                release.set()
                task.result(timeout=3)
                self.assertEqual(run.call_count, 1)
            if delete:
                self.assertIsNone(self.s._row("1"))
                self.assertFalse(self.send("capture")["saved"])
            else:
                self.assertEqual(self.s._row("1")["status"], "ready")
                with self.s.db:
                    self.s.db.execute("delete from posts")

    def test_busy_ask_cold_and_queued(self):
        self.engine.client = None
        self.assertFalse(self.send())
        self.engine.client = object()
        self.a.ask.jobs["x"] = SimpleNamespace(published=False)
        self.assertFalse(self.send())
        self.a.ask.jobs.clear()
        self.assertTrue(self.send())
        self.send("capture", id="2")
        with patch("copilot.preview.extract") as run:
            self.p.run(self.done)
            run.assert_not_called()
        self.assertFalse(self.send())

    def test_expiry_and_rapid_retarget(self):
        self.send()
        self.send(token="b", id="2")
        self.send(token="c", id="3")
        self.send("cancelPreview", token="b")
        self.assertEqual(self.p.current.token, "c")
        self.p.current.expires = 0
        self.assertFalse(self.p.run(self.done))
        self.assertIsNone(self.p.current)

    def test_tool_scope_crosses_topics_without_inventing_evidence(self):
        target = "GPT-6.3 Astra"
        for i, (name, topic) in enumerate(
            [
                ("astra", "Recovery"),
                ("Astra 6.3", "Animation"),
                ("Other", "Cost"),
                ("Astra 7", "Animation"),
                ("NoTool", "Recovery"),
            ]
        ):
            text = name + (" compared with " + target if i == 2 else "")
            self.s.ingest(
                dict(self.post, id=str(i), body=text, handle="writer" + str(i)),
                extraction(product=name, topics=[topic], tools=[name, target]),
            )
            if i < 2:
                self.s.handle(
                    dict(
                        action="edit",
                        id=str(i),
                        changes=dict(toolAliases={name: target}),
                    )
                )
        panel = self.s.handle(dict(action="panel", id="0"))
        self.assertEqual(panel["count"], 2)
        self.assertEqual(panel["post"]["body"], "astra")
        self.assertEqual(panel["post"]["tools"], [target])
        self.assertEqual(self.s.handle(dict(action="search", tool=target))["total"], 3)
        self.assertEqual(
            self.s.handle(dict(action="search", originalOnly=True, q=target))["total"],
            1,
        )
        more = self.s.handle(dict(action="panel", id="2", tool=target))
        self.assertEqual(more["authors"], 2)
        self.assertEqual(more["subject"], "Other")
        self.assertIsNone(more["contextSource"])
        self.assertEqual(
            self.s.handle(dict(action="panel", id="4", tool=target))["count"], 0
        )
        self.s.handle(dict(action="delete", id="1"))
        self.assertEqual(self.s.handle(dict(action="panel", id="0"))["authors"], 1)

    def test_only_new_foreground_gesture_can_recreate_a_removed_post(self):
        self.send("capture")
        self.s.handle(dict(action="delete", id="1"))
        stamp = self.s.db.execute("SELECT removed_ms FROM tombstones").fetchone()[0]
        with patch("time.time", return_value=(stamp + 5000) / 1000):
            for start in [None, stamp - 1500, stamp, stamp + 5500]:
                receipt = self.a.dispatch(
                    dict(
                        action="capture", post=self.post, receipt=True, gestureMs=start
                    )
                )
                self.assertFalse(receipt["saved"])
            self.a.dispatch(dict(action="capture", post=self.post, gestureMs=stamp + 1))
            self.assertIsNone(self.s._row("1"))
            req = dict(
                action="capture", post=self.post, receipt=True, gestureMs=stamp + 1
            )
            self.assertTrue(self.a.dispatch(req)["saved"])
            self.s.handle(dict(action="delete", id="1"))
            self.assertFalse(self.a.dispatch(req)["saved"])
