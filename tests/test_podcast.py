import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from copilot import migrate
from copilot.fixtures import examples
from copilot.store import Store
from host import Archive, Engine


class Podcast(unittest.TestCase):
    def setUp(self):
        self.app = Archive(":memory:", True, Engine())
        self.store = self.app.store
        self.addCleanup(self.store.close)

    def call(self, action, **kw):
        return self.app.dispatch(dict(action=action, **kw))

    def idea(self):
        return self.call("pitch", id="1001")

    def change(self, op, **kw):
        return self.call("pitchEdit", id="1001", rev=self.idea()["rev"], op=op, **kw)

    def test_recording(self):
        self.change("add")
        old = self.idea()
        self.change("segment", question="What would you rewrite?")
        self.change("notes", text="Keep this experiment")
        self.call("seed", id="1006")
        self.assertRaises(
            ValueError, self.call, "pitchEdit", id="1001", rev=old["rev"], op="dismiss"
        )
        item = self.idea()
        self.assertEqual(item["count"], 5)
        self.assertEqual(item["authors"], 4)
        self.assertTrue(item["outline"]["changed"])
        self.assertEqual(item["outline"]["text"], "Keep this experiment")
        self.assertEqual(item["outline"]["question"], "What would you rewrite?")
        self.assertNotIn("Keep this experiment", repr(self.call("panel", id="1001")))
        self.change("ack")
        self.assertFalse(self.idea()["outline"]["changed"])
        self.assertEqual(self.call("search", pitch="1001")["total"], 5)
        self.call("delete", id="1006")
        self.assertTrue(self.idea()["outline"]["changed"])
        self.assertNotIn("cold-cache", repr(self.idea()))

    def test_dupe_and_withdraw(self):
        self.change("dismiss")
        p = self.app.sample("1001")
        d = examples()[0]["result"]
        self.store.ingest(dict(p, id="900"), d)
        self.assertEqual(self.idea()["count"], 5)
        self.assertEqual(
            self.call("get", id="900")["editorial"]["action"], "background"
        )
        self.assertTrue(self.idea()["dismissed"])
        self.assertFalse(self.call("panel", id="900")["pitch"])
        self.assertEqual(len(self.call("overview")["pitches"]), 3)
        self.assertRaises(
            ValueError,
            self.store.ingest,
            dict(p, id="901"),
            dict(d, action="strengthens", target="999"),
        )
        self.assertFalse(self.call("get", id="901"))
        self.assertRaises(
            ValueError,
            self.store.ingest,
            dict(p, id="902"),
            dict(d, evidence="fabricated"),
        )
        self.assertFalse(self.call("get", id="902"))

    def test_no_generation_on_reads(self):
        with (
            patch("copilot.inference.complete", side_effect=AssertionError),
            patch("host.extract", side_effect=AssertionError),
        ):
            for tool in ["Rust", "Blood", ""]:
                self.call("panel", id="1002", tool=tool)
                self.call("overview")
                self.idea()
                self.call("search", pitch="1001")

    def test_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "old.db"
            dest = Path(tmp) / "studio"
            db = Store(base)
            now = int(time.time())
            for i in range(1, 5):
                db.handle(
                    dict(
                        action="capture",
                        post=dict(
                            id=str(i),
                            body=f"Tried Larch {i}",
                            handle="tester",
                            author="Tester",
                            seen=now,
                            published=now - 10 + i,
                            keep=True,
                            inspected=True,
                        ),
                    )
                )
            db.handle(
                dict(
                    action="edit",
                    id="1",
                    changes=dict(note="private", toolAliases={"Larch": "Larch Pro"}),
                )
            )
            with db.db:
                db.db.execute(
                    "UPDATE posts SET status='ready',machine=?,words='oldjunk'",
                    (
                        json.dumps(
                            dict(topics=["oldjunk"], techniques=[dict(name="oldjunk")])
                        ),
                    ),
                )
                db.db.execute(
                    "INSERT INTO answers VALUES ('key','question','{}','{}','1',123)"
                )
                db.db.execute("DROP TRIGGER edited_source")
                for t in ["pitch", "contribution"]:
                    db.db.execute("DROP TABLE " + t)
            db.close()
            src = migrate.readonly(base)
            migrate.prepare(src, dest, "v1")
            self.assertRaises(FileExistsError, migrate.prepare, src, dest, "v1")
            writer = sqlite3.connect(base)
            calls = []

            def assess(body, c):
                calls.append(body)
                if len(calls) == 2:
                    with writer:
                        writer.execute("DELETE FROM posts WHERE id='2'")
                        writer.execute("UPDATE posts SET note='keep' WHERE id='3'")
                    raise ConnectionError()
                if len(calls) == 3:
                    raise ValueError()
                return dict(action="background", tools=["Larch"], evidence=body)

            self.assertRaises(ConnectionError, migrate.run, src, dest, "v1", assess)
            self.assertRaises(ValueError, migrate.run, src, dest, "v2", assess)
            self.assertEqual(
                migrate.run(src, dest, "v1", assess)["status"]["failed"], 1
            )
            result = migrate.run(src, dest, "v1", assess, True)
            self.assertEqual(result["retained"], 3)
            self.assertEqual(result["answers"], 1)
            self.assertEqual(result["status"], {"ready": 3})
            self.assertEqual(migrate.run(src, dest, "v1", assess), result)
            self.assertEqual(calls.count("Tried Larch 1"), 1)
            self.assertEqual(
                src.execute(
                    'select count(*) from posts where words="oldjunk"'
                ).fetchone()[0],
                3,
            )
            copy = Store(dest / "archive.sqlite")
            self.assertEqual(
                copy.handle(dict(action="get", id="1"))["tools"], ["Larch Pro"]
            )
            self.assertEqual(
                copy.handle(dict(action="search", q="oldjunk"))["total"], 0
            )
            self.assertEqual(copy.handle(dict(action="get", id="3"))["note"], "keep")
            copy.close()
            writer.close()
            src.close()

    def test_deleting_original_also_retires_dependent_citation(self):
        post = self.app.sample("1006")
        cited = self.app.sample("1001")["body"]
        d = next(x for x in examples() if x["id"] == "1006")["result"]
        self.store.ingest(post, dict(d, origin="live", challenge=cited))
        self.assertEqual(self.call("get", id="1006")["caveat"], cited)
        self.call("delete", id="1001")
        self.assertNotIn(cited, repr(self.idea()))
        self.assertNotIn(cited.casefold(), self.store._row("1006")["words"])
        self.assertRaises(
            ValueError,
            self.store.ingest,
            dict(post, id="910"),
            dict(d, origin="live", challenge=cited),
        )

    def test_explicit_correction_links_only_unique_prior_report(self):
        from copilot import pitches

        self.assertEqual(
            pitches.evidence_kind("firsthand", "The new debugger is on sale."), "other"
        )
        self.assertEqual(
            pitches.evidence_kind("firsthand", "We tested it."), "firsthand"
        )
        self.assertEqual(
            pitches.evidence_kind("firsthand", "I heard that it is faster."), "other"
        )
        for i, handle in enumerate(("author", "unrelated", "author")):
            body = (
                "I replayed recorded payment responses. My handwritten mocks missed the expired-card regression."
                if not i
                else "Correction: I reran the expired-card regression with handwritten mocks. They caught it."
            )
            self.store.handle(
                dict(
                    action="capture",
                    post=dict(
                        id=str(6000 + i),
                        handle=handle,
                        body=body,
                        published=int(time.time()) - 10 + i,
                        keep=True,
                        inspected=True,
                    ),
                )
            )
            self.store.handle(dict(action="settings", enabled=True))
            self.store.finish(
                self.store.claim(str(6000 + i)),
                dict(
                    action="creates",
                    question=[
                        "When do API mocks miss a payment regression?",
                        "Should we test mock expiry?",
                        "Should we replay every request?",
                    ][i],
                    kind="correction" if i else "firsthand",
                    category="Verification",
                    addition="Try the same workload.",
                    evidence=body,
                ),
            )
        self.assertEqual(self.call("get", id="6001")["pitchId"], "6001")
        self.assertEqual(self.call("get", id="6002")["pitchId"], "6000")
        self.assertEqual(
            self.call("get", id="6002")["editorial"]["action"], "challenges"
        )
        self.assertEqual(
            self.call("panel", id="6000")["pitch"]["correction"]["id"], "6002"
        )
        self.call("delete", id="6002")
        self.assertNotIn("correction", self.call("panel", id="6000")["pitch"])

    def test_generic_nouns_do_not_become_tool_chips(self):
        from copilot.taxonomy import named_tools

        self.assertEqual(
            list(
                named_tools(
                    [
                        "Loon",
                        "payment responses",
                        "private databases",
                        "flume",
                        "T3 Code",
                    ]
                )
            ),
            ["Loon", "flume", "T3 Code"],
        )
