"""Adversarial interleavings against SQLite and the production investigation controller."""

import threading
import time
import unittest

from copilot.investigation import Investigations, Stopped
from copilot.store import Store


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:", demo=True)
        self.addCleanup(self.store.close)
        self.api = Investigations(self.store)
        self.seed("1", "Fjord Mini fits at 2k.", True)
        self.seed("2", "Fjord Mini failed at 32k.", False)

    def seed(self, pid, body, saved=False):
        self.store.ingest(
            dict(
                id=pid,
                handle="p" + pid,
                body=body,
                published=int(time.time()),
                bookmarked=saved,
                note="private text",
            ),
            dict(
                action="background",
                category="Intelligence",
                tools=["Fjord Mini"] if "Fjord" in body else [],
                evidence=body,
                origin="authored",
            ),
        )

    def edit(self, pid, **changes):
        return self.store.handle(dict(action="edit", id=pid, changes=changes))

    def start(self, **kwargs):
        return self.api.begin(
            dict(
                dict(
                    question="Fjord",
                    token="q",
                    scope={"subject": "Fjord Mini"},
                    remainingMs=3000,
                ),
                **kwargs,
            )
        )

    def test_explicit_history_idempotent_retry_and_expiry(self):
        run = self.api.run(self.start(), lambda *_: ("Check the limit [1]", ""))
        first = run["reports"][0]["post"]["id"]

        def history():
            return self.store.handle(dict(action="savedAnswers"))["items"]

        def read():
            return self.store.handle(dict(action="savedAnswer", token="q"))

        self.assertFalse(history())
        self.api.save("q", "3.4s")
        self.edit(first, bookmarked=False, note="")
        self.store.db.execute("UPDATE posts SET seen=0 WHERE id=?", (first,))
        self.store.next_prune = 0
        self.api.save("q", "8.0s")
        self.assertEqual(len(history()), 1)
        self.assertEqual(history()[0]["missing"], 1)
        self.seed(first, "Fjord Mini replacement")
        self.api.cancel("q")
        self.assertIsNone(read()["reports"][0]["post"])
        self.assertEqual(read()["duration"], "3.4s")
        self.assertEqual(read()["take"], run["take"])
        self.store.handle(dict(action="removeAnswer", token="q"))
        self.assertFalse(history())
        self.assertIsNotNone(self.store._row(first))

    def test_bulk_review_stale_then_commit_with_saved_answer(self):
        self.api.run(self.start())
        ids = ["2", "1"]

        def preview():
            return self.store.handle(dict(action="previewDelete", ids=ids))

        def remove(selection):
            return self.store.handle(
                dict(action="deleteMany", ids=ids, signature=selection["signature"])
            )

        before = preview()
        self.edit("2", note="not in history")
        self.assertTrue(remove(before)["changed"])
        self.assertTrue(self.store._row("1"))
        before = preview()
        self.api.save("q", "1.2s")
        self.assertTrue(remove(before)["changed"])
        after = preview()
        self.assertEqual(
            (after["bookmarks"], after["notes"], after["answers"]), (1, 2, 1)
        )
        self.assertEqual(remove(after)["removed"], 2)
        self.assertFalse(self.api.valid("q"))
        saved = self.store.handle(dict(action="savedAnswer", token="q"))
        self.assertNotIn("not in history", str(saved))
        self.assertEqual(saved["missing"], 2)
        self.seed("1", "Fjord Mini accidental recapture")
        self.assertIsNone(self.store._row("1"))
        for invalid in [[], ["1", "1"], ["1", "bad-id"], list(map(str, range(31)))]:
            with self.assertRaises(ValueError):
                self.store.handle(dict(action="previewDelete", ids=invalid))

    def test_missing_at_commit_is_tagged(self):
        self.api.run(self.start())
        self.store.handle(dict(action="delete", id="1"))
        self.api.save("q", "1.0s")
        saved = self.store.handle(dict(action="savedAnswer", token="q"))
        self.assertEqual(saved["missing"], 1)
        self.assertEqual(len(saved["reports"]), 2)
        self.store.reset()
        self.assertIsNone(self.store.handle(dict(action="savedAnswer", token="q")))

    def test_irrelevant_changes_and_saved_toggle_do_not_consume_retry(self):
        def generate(question, rows, cancelled):
            self.seed("3", "New camera lens.")
            self.edit("2", bookmarked=True, note="private")
            self.assertNotIn("private", repr(rows))
            return "OK", ""

        result = self.api.run(self.start(), generate)
        self.assertEqual((result["restarts"], result["take"]), (0, "OK"))
        self.assertTrue(self.api.valid("q"))
        self.edit("2", finding="Corrected")
        self.assertTrue(self.api.valid("q"))

    def test_frozen_bookmarks_and_versions_before_first_read(self):
        job = self.start(scope={"filter": "bookmarked"})
        self.edit("1", bookmarked=False, finding="New finding", category="Changed")
        self.edit("2", bookmarked=True)
        old = self.api.run(job)
        self.assertEqual(old["asOf"], job.as_of)
        self.assertEqual(old["matches"], 1)
        self.assertEqual(old["reports"][0]["text"], "Fjord Mini fits at 2k.")
        self.assertTrue(old["reports"][0]["post"]["bookmarked"])
        self.assertEqual(old["reports"][0]["post"]["category"], "Intelligence")
        fresh = self.api.run(self.start(token="next", scope={"filter": "bookmarked"}))
        self.assertEqual([r["post"]["id"] for r in fresh["reports"]], ["2"])
        self.assertTrue(self.api.valid("q"))

    def test_file_backed_snapshot_allows_concurrent_updates(self):
        import tempfile

        with tempfile.TemporaryDirectory() as home:
            self.store = Store(home + "/demo.sqlite", demo=True)
            self.api = Investigations(self.store)
            self.seed("1", "Fjord Mini original")
            job = self.start()
            self.edit("1", finding="Revised")
            self.seed("2", "Fjord Mini addition")
            result = self.api.run(job)
            self.assertIsNone(job.view)
            self.assertEqual(
                [r["text"] for r in result["reports"]], ["Fjord Mini original"]
            )
            self.assertEqual(self.api.run(self.start(token="fresh"))["matches"], 2)
            self.store.close()

    def test_ordinary_events_during_generation(self):
        calls = []

        def generate(q, rows, cancelled):
            calls.append(rows)
            self.seed("3", "Fjord Mini update")
            for n in range(10):
                self.edit("1", finding=f"Correction {n}", bookmarked=False)
            self.assertFalse(cancelled())
            return "OK", ""

        result = self.api.run(self.start(), generate)
        self.assertEqual(
            (len(calls), result["restarts"], result["matches"], result["take"]),
            (1, 0, 2, "OK"),
        )
        self.assertTrue(self.api.valid("q"))

    def test_explicit_delete_before_first_read(self):
        job = self.start()
        self.store.handle(dict(action="delete", id="1"))
        with self.assertRaisesRegex(Stopped, "deleted"):
            self.api.run(job)
        self.assertIsNone(job.view)
        self.assertNotIn(job.token, self.api.jobs)

    def test_retired_worker_cannot_overwrite_or_cite_deleted_source(self):
        gate, returned = threading.Event(), threading.Event()
        self.addCleanup(gate.set)

        def generate(q, rows, cancelled):
            self.store.handle(dict(action="delete", id="1"))
            gate.wait(2)
            if cancelled():
                returned.set()
            return "obsolete", ""

        with self.assertRaisesRegex(Stopped, "deleted"):
            self.api.run(self.start(), generate)
        fresh = self.api.run(self.start(token="fresh"))
        gate.set()
        self.assertTrue(returned.wait(1))
        self.assertIsNone(self.api.valid("q"))
        self.assertEqual([r["post"]["id"] for r in fresh["reports"]], ["2"])
        self.assertTrue(self.api.valid("fresh"))

    def test_fixed_deadline_during_hung_worker(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        job = self.start(remainingMs=500)
        original = job.deadline

        def generate(q, rows, cancelled):
            self.edit("1", finding="Correction")
            gate.wait(2)
            return "too late", ""

        result = self.api.run(job, generate)
        self.assertEqual(job.deadline, original)
        self.assertLess(time.monotonic() - original, 0.25)
        self.assertTrue(result["partial"])
        self.assertEqual(
            (result["restarts"], result["examined"], result["matches"]), (0, 2, 2)
        )
        self.assertIn("Time ran out", result["reason"])
        self.assertNotIn("too late", repr(result))

    def test_expired_before_retrieval(self):
        with self.assertRaisesRegex(Stopped, "Narrow"):
            self.api.run(self.start(remainingMs=0))

    def test_tool_failure_discards_unreliable_synthesis(self):
        def fail(*_):
            raise ValueError("invalid citation")

        result = self.api.run(self.start(), fail)
        self.assertTrue(result["partial"])
        self.assertEqual(result["origin"], "sources")
        self.assertIn("try again", result["reason"])

    def test_cancel_before_read(self):
        job = self.start()
        self.api.cancel(job.token)
        with self.assertRaisesRegex(Stopped, "cancelled"):
            self.api.run(job)
        self.assertFalse(job.reviewed)

    def test_update_after_answer(self):
        result = self.api.run(self.start())
        self.assertEqual(result["examined"], 2)
        self.seed("3", "Fjord Mini now fits.")
        self.store.handle(dict(action="delete", id="3"))
        self.assertTrue(self.api.valid("q"))
        self.store.handle(dict(action="delete", id="2"))
        self.assertFalse(self.api.valid("q"))

    def test_failure_then_delete_releases_snapshot(self):
        job = self.start()

        def fail(*args, **kwargs):
            raise RuntimeError("Search unavailable")

        job.view._search = fail
        with self.assertRaises(RuntimeError):
            self.api.run(job)
        self.store.handle(dict(action="delete", id="1"))
        self.assertIsNone(self.api.valid(job.token))
        self.assertIsNone(job.view)
        self.assertFalse(job.members)

    def test_cancel_during_ranking_never_reaches_originals(self):
        job = self.start()
        rank = job.view._search

        def cancel_then_return(*args, **kwargs):
            ranked = rank(*args, **kwargs)
            self.api.cancel(job.token)
            return ranked

        job.view._search = cancel_then_return
        job.view._post = lambda *_args, **_kwargs: self.fail("read after cancellation")
        with self.assertRaisesRegex(Stopped, "cancelled"):
            self.api.run(job)
        self.assertIsNone(job.view)

    def test_no_matches_explains_next_step(self):
        job = self.start(scope={"subject": "Not present"})
        with self.assertRaisesRegex(Stopped, "Widen"):
            self.api.run(job)
        self.assertNotIn(job.token, self.api.jobs)

    def test_limit_has_honest_coverage(self):
        for i in range(3, 17):
            self.seed(str(i), f"Fjord Mini experiment {i}")
        result = self.api.run(self.start(), lambda *_: ("Limited inference", ""))
        self.assertEqual((result["matches"], result["examined"]), (16, 12))
        self.assertTrue(result["partial"])
        self.assertIn("limit", result["reason"])
        self.assertTrue(self.api.valid("q"))
        examined = {r["post"]["id"] for r in result["reports"]}
        unseen = next(pid for pid in self.api.jobs["q"].ids if pid not in examined)
        self.store.handle(dict(action="delete", id=unseen))
        self.assertFalse(self.api.valid("q"))

    def test_late_validity_check_forgetful_host(self):
        self.assertIsNone(self.api.valid("unknown"))


if __name__ == "__main__":
    unittest.main()
