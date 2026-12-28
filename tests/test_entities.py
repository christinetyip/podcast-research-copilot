"""Cross-topic identity and changing evidence. All originals are synthetic."""

import unittest
from unittest.mock import patch

from copilot.store import DAY, Store

from .test_store import NOW, extraction, source


class Resolution(unittest.TestCase):
    def setUp(self):
        time = patch("copilot.store.time.time", return_value=NOW)
        self.clock = time.start()
        self.addCleanup(time.stop)
        self.store = Store(":memory:", demo=True)
        self.addCleanup(self.store.close)

    def call(self, action, **kw):
        return self.store.handle(dict(action=action, **kw))

    def put(
        self,
        i,
        name="Juniper 3.1",
        text=None,
        age=20,
        author=None,
        parent="",
        primary=None,
    ):
        body = text or f"I tested {name} on coding workload {i}."
        self.store.ingest(
            source(
                i, body=body, age=age, handle=author or f"author{i}", replyTo=parent
            ),
            extraction(
                product=primary or name,
                tools=[primary or name, name],
                topics=[f"topic {i}"],
            ),
        )

    def seed(self):
        self.put(1, text="We just released Juniper 3.1 for coding today.", age=60)
        self.put(2)
        self.put(3)

    def test_reverse_arrival_then_evidence_removed(self):
        self.put(4, "Juniper", age=1)
        self.put(2)
        self.put(3)
        self.assertFalse(self.call("get", id="4")["entityMatches"])
        self.put(1, text="We just released Juniper 3.1 for coding today.", age=60)
        panel = self.call("panel", id="4")
        self.assertEqual(panel["post"]["tools"], ["Juniper"])
        self.assertEqual(panel["mentionTool"], "Juniper 3.1")
        self.assertEqual(panel["authors"], 3)
        self.assertEqual(panel["post"]["entityMatches"][0]["certainty"], "likely")
        self.assertEqual(
            self.call("panel", id="2")["matchCounts"],
            dict(explicit=2, confirmed=0, likely=1),
        )
        self.assertEqual(
            self.call("search", tool="Juniper 3.1", limit=1)["matchCounts"]["likely"], 1
        )
        self.assertEqual(
            self.call("search", tool="Juniper 3.1", q="coding")["total"], 4
        )
        self.assertEqual(
            self.call("search", q="Juniper 3.1", originalOnly=True)["total"], 3
        )
        self.assertEqual(
            self.call("search", tool="Juniper 3.1")["matchCounts"]["likely"], 1
        )
        self.call("delete", id="1")
        self.assertFalse(self.call("get", id="4")["entityMatches"])
        self.assertEqual(self.call("search", tool="Juniper 3.1")["total"], 2)
        self.assertEqual(self.call("search", tool="Juniper")["total"], 1)

    def test_no_feedback_loop_competition_and_manual_override(self):
        self.seed()
        for i in range(10, 20):
            self.put(i, "Juniper", age=1)
        self.assertEqual(
            self.call("search", tool="Juniper 3.1")["matchCounts"]["likely"], 10
        )
        self.put(8, "Juniper 2.0", age=12)
        self.assertEqual(self.call("search", tool="Juniper")["total"], 10)
        self.call("edit", id="10", changes=dict(toolAliases={"Juniper": "Juniper 2.0"}))
        self.call("delete", id="8")
        self.assertEqual(self.call("get", id="10")["tools"], ["Juniper 2.0"])
        self.assertEqual(
            self.call("search", tool="Juniper 2.0")["matchCounts"]["confirmed"], 1
        )
        self.assertEqual(self.call("search", tool="Juniper")["total"], 9)

    def test_namesake_and_before_release(self):
        self.seed()
        self.put(4, "Juniper", age=120)
        for i, text in enumerate(
            [
                "Juniper is a clothing brand.",
                "Juniper 4.0 works in my IDE.",
                "Juniper rocks!",
                "Still using the old Juniper model.",
            ],
            5,
        ):
            self.put(i, "Juniper", text, age=1)
        for i in range(4, 9):
            self.assertFalse(self.call("get", id=str(i))["entityMatches"])

    def test_reply_and_author_do_not_override_conflicts(self):
        self.seed()
        self.call("delete", id="3")
        self.put(4, "Juniper", age=2, parent="1")
        self.put(5, "Juniper", age=2, author="author2")
        self.put(6, "Juniper", age=2)
        self.assertEqual(
            self.call("search", tool="Juniper 3.1")["matchCounts"]["likely"], 2
        )
        self.put(7, "Juniper 1.0", age=3, author="author2")
        self.assertFalse(self.call("get", id="5")["entityMatches"])

    def test_versioned_alias_reuse_does_not_transfer_bare_shortcut(self):
        self.put(1, "Sorrel 6.3")
        self.put(2, "Sorrel 6.3")
        self.put(3, "Sorrel")
        self.put(4, "Sorrel")
        self.put(5, "Sorrel 6.4")
        for i, name in [("1", "Sorrel 6.3"), ("3", "Sorrel")]:
            self.call("edit", id=i, changes=dict(toolAliases={name: "ABC-6.3 Sorrel"}))
        self.assertEqual(self.call("search", tool="ABC-6.3 Sorrel")["total"], 3)
        self.assertEqual(self.call("search", tool="Sorrel")["total"], 1)
        self.assertEqual(self.call("search", tool="Sorrel 6.4")["total"], 1)
        self.call("delete", id="1")
        self.assertEqual(self.call("search", tool="Sorrel 6.3")["total"], 1)
        self.assertEqual(self.call("search", tool="ABC-6.3 Sorrel")["total"], 1)

    def test_secondary_scope_and_snapshot(self):
        self.seed()
        self.put(4, "Juniper", "Used Reed with Juniper in my IDE.", 1, primary="Reed")
        self.assertEqual(
            self.call("panel", id="4", tool="Juniper")["mentionTool"], "Juniper 3.1"
        )
        panel = self.call("panel", id="4")
        self.assertEqual(
            (panel["subject"], panel["mentionTool"]), ("Reed", "Juniper 3.1")
        )
        self.assertEqual(panel["authors"], 3)
        self.assertEqual(self.call("panel", id="4", tool="Reed")["mentionTool"], "Reed")
        now, view = self.store.snapshot()
        try:
            self.call("delete", id="1")
            self.assertEqual(
                len(view._search(dict(tool="Juniper 3.1"), now, ids_only=True)), 4
            )
        finally:
            view.db.close()

    def test_panel_defaults_to_most_other_authors_then_posts_then_source_order(self):
        self.put(1, "Birch", "Tried Reed with Birch.", primary="Reed", author="writer")
        self.assertEqual(self.call("panel", id="1")["mentionTool"], "Reed")
        for i in range(2, 5):
            self.put(i, "Reed", author="tester")
        self.put(5, "Reed", author="WRITER")
        self.put(6, "Reed", age=2 * DAY + 1)
        self.put(7, "Birch", age=2 * DAY)
        self.put(8, "Birch")
        panel = self.call("panel", id="1")
        self.assertEqual(
            (panel["mentionTool"], panel["authors"], panel["count"]), ("Birch", 2, 2)
        )
        self.assertEqual(self.call("panel", id="1", tool="Reed")["authors"], 1)
        self.put(9, "Reed")
        self.assertEqual(self.call("panel", id="1")["mentionTool"], "Reed")
        for i in (10, 11):
            self.put(i, "Birch", author="author8")
        self.assertEqual(self.call("panel", id="1")["mentionTool"], "Reed")
        self.put(12, "Birch", author="author8")
        self.assertEqual(self.call("panel", id="1")["mentionTool"], "Birch")

    def test_syndication_and_expiry(self):
        self.put(1, text="We just released Juniper 3.1 for coding today.", age=60)
        self.put(2)
        for i in [3, 4, 5]:
            self.put(i, text="I tested Juniper 3.1 on coding workload 2.")
        self.put(6, "Juniper", age=2)
        self.assertFalse(self.call("get", id="6")["entityMatches"])
        self.put(7)
        self.assertTrue(self.call("get", id="6")["entityMatches"])
        self.clock.return_value += DAY - 40
        self.call("settings", retention=1)
        self.assertFalse(self.call("get", id="6")["entityMatches"])

    def test_prefixed_release_and_unrelated_older_version(self):
        for i, text in enumerate(
            [
                "We just shipped ABC-6.3 Sorrel for coding today.",
                "I tested ABC-6.3 Sorrel in an IDE.",
                "My code now compiles with ABC-6.3 Sorrel.",
            ],
            1,
        ):
            self.put(i, "ABC-6.3 Sorrel", text, age=20 - i)
        self.put(5, "Sorrel", "I used Sorrel for coding.", age=1)
        self.put(6, "Sorrel", "My model is ABC-6.2 Sorrel.", age=1)
        self.put(7, "Sorrel", "I used Sorrel for coding.", age=19)
        self.assertEqual(self.call("panel", id="5")["mentionTool"], "ABC-6.3 Sorrel")
        self.assertFalse(self.call("get", id="6")["entityMatches"])
        self.assertFalse(self.call("get", id="7")["entityMatches"])
        self.assertEqual(
            self.call("search", q="ABC-6.3 Sorrel", originalOnly=True)["total"], 3
        )

    def test_investigation_qualifies_version_evidence(self):
        from copilot.investigation import Investigations

        self.seed()
        self.put(4, "Juniper", age=1)
        jobs = Investigations(self.store)
        job = jobs.begin(
            dict(
                token="run",
                question="What did they test?",
                scope=dict(tool="Juniper 3.1"),
            )
        )
        seen = {}

        def answer(question, evidence, cancelled):
            seen.update({p["id"]: p for p in evidence})
            return "Testing [1]", "Conditions unknown"

        result = jobs.run(job, answer)
        self.assertEqual(result["matches"], 4)
        self.assertNotIn("matchBasis", seen["2"])
        self.assertIn("Juniper 3.1 (likely)", seen["4"]["matchBasis"])
        self.assertNotIn("3.1", seen["4"]["body"])

    def test_do_not_treat_predictions_as_launch_evidence(self):
        self.put(2)
        self.put(3)
        self.put(4, "Juniper", age=1)
        self.store.ingest(
            source(1, body="We just released Juniper 3.1 for coding today.", age=60),
            extraction(product="Juniper 3.1", kind="prediction"),
        )
        self.assertFalse(self.call("get", id="4")["entityMatches"])

    def test_five_mentions_four_authors_without_saved_announcement(self):
        # Invented tools and posts, deliberately different primary products and topics.
        target = "ABC-4.2 Pinevale"
        self.put(
            1,
            target,
            "The Quill model and ABC-4.2 Pinevale handle code.",
            age=600,
            primary="Quill",
        )
        self.put(
            4,
            "Pinevale",
            "I used Relay with Pinevale for coding.",
            age=400,
            primary="Relay",
            author="fourth",
        )
        self.put(
            5,
            "Pinevale",
            "Relay and Pinevale edited a video in my code editor.",
            age=300,
            primary="Relay",
            author="fourth",
        )
        unresolved = self.call(
            "search", subject=target, subjectType="product", hours=48
        )
        self.assertEqual(unresolved["total"], 1)
        self.assertEqual(
            unresolved["relatedTools"],
            [dict(name="Pinevale", count=2, authors=1, unresolved=1)],
        )
        self.assertEqual(
            self.call("panel", id="1", tool=target)["relatedTools"],
            unresolved["relatedTools"],
        )
        for i, name in [(2, "Pinevale"), (3, "Pinevale 4.2")]:
            self.put(i, name, f"I ran the {name} model on workload {i}", age=100 - i)
            self.call("edit", id=str(i), changes=dict(toolAliases={name: target}))
        for scope in (dict(tool=target), dict(subject=target, subjectType="product")):
            found = self.call("search", hours=48, **scope)
            self.assertEqual(
                found["matchCounts"], dict(explicit=1, confirmed=2, likely=2)
            )
            self.assertEqual(found["total"], 5)
            self.assertFalse(found["relatedTools"])
        panel = self.call("panel", id="4", tool="Pinevale")
        self.assertEqual(
            (panel["mentionTool"], panel["authors"], panel["count"]), (target, 3, 3)
        )
        self.assertEqual(self.call("get", id="4")["entityMatches"][0]["release_id"], "")
        self.call("delete", id="1")
        self.assertFalse(self.call("get", id="4")["entityMatches"])
        self.assertEqual(self.call("get", id="2")["product"], target)
        self.assertEqual(
            self.call("search", tool=target, hours=48)["relatedTools"][0]["count"], 2
        )

    def test_seven_day_context_does_not_expand_display(self):
        self.put(1, age=DAY * 4)
        self.put(2, age=DAY * 3)
        self.put(3, age=DAY)
        self.put(4, "Juniper", age=10)
        self.assertEqual(self.call("search", tool="Juniper 3.1", hours=48)["total"], 2)
        self.assertEqual(self.call("panel", id="4")["authors"], 1)
        self.assertEqual(self.call("search", tool="Juniper 3.1")["total"], 4)
        self.put(5, "Juniper", age=DAY * 8)
        self.assertFalse(self.call("get", id="5")["entityMatches"])

    def test_explicit_version_typography_across_subjects_and_secondary_mentions(self):
        target = "GPT-6.3 Astra"
        raw = "gpt 6.3 astra"
        self.put(1, target)
        self.put(2, raw, f"{raw} can caption a video.")
        self.put(3, "GPT‑6.3 ASTRA", "Used Reed with GPT‑6.3 ASTRA.", primary="Reed")
        for i, variant in enumerate(
            [
                "GPT-6.4 Astra",
                "GPT-6.30 Astra",
                "GPT-6.3 Astra Mini",
                "ABC-6.3 Astra",
                "Astra",
                "Astra 6.3",
            ],
            4,
        ):
            self.put(i, variant)
        p = self.call("panel", id="2")
        self.assertEqual(
            (p["subject"], p["mentionTool"], p["post"]["tools"]),
            (target, target, [target]),
        )
        self.assertEqual(p["matchCounts"], dict(explicit=2, confirmed=0, likely=0))
        self.assertEqual(p["authors"], 2)
        self.assertEqual(self.call("panel", id="3", tool=raw)["authors"], 2)
        self.assertEqual(self.call("get", id="2")["sourceTools"], [raw])
        self.assertEqual(self.call("search", q=raw, originalOnly=True)["total"], 1)
        for k in ("subject", "tool"):
            for name in (target, raw):
                self.assertEqual(self.call("search", **{k: name})["total"], 3)

    def test_existing_spelling_migration_keeps_original_and_corrections(self):
        import tempfile
        from pathlib import Path

        from copilot import entities

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.sqlite"
            old = Store(path, demo=True)
            raw = "gpt 6.3 astra"
            with patch.object(entities, "spelling", side_effect=lambda n: n):
                for i in ("1", "2", "3"):
                    old.ingest(
                        source(i, body=f"I tried {raw}."), extraction(product=raw)
                    )
                old.handle(
                    dict(
                        action="edit",
                        id="2",
                        changes=dict(
                            note="Test note",
                            topics=["Captions"],
                            toolAliases={raw: "Personal label"},
                        ),
                    )
                )
                old.handle(
                    dict(action="edit", id="3", changes=dict(toolAliases={raw: raw}))
                )
                old.db.execute("PRAGMA user_version=2")
                original = old._row("1")["machine"]
                self.assertEqual(old._row("1")["subject"], raw)
            old.close()
            db = Store(path, demo=True)
            try:
                self.assertEqual(db._row("1")["machine"], original)
                self.assertEqual(db._row("1")["subject"], "GPT-6.3 Astra")
                self.assertEqual(
                    db.handle(dict(action="panel", id="1"))["mentionTool"],
                    "GPT-6.3 Astra",
                )
                p = db.handle(dict(action="get", id="2"))
                self.assertEqual(
                    (p["note"], p["topics"], p["tools"]),
                    ("Test note", ["Captions"], ["Personal label"]),
                )
                self.assertEqual(db._row("3")["subject"], raw)
            finally:
                db.close()

    def test_secondary_pull_request_shorthand_without_product_specific_rule(self):
        self.put(1, "ABC-3.1 Juniper", age=140)
        self.put(2, "ABC-3.1 Juniper", age=20)
        self.put(3, "ABC-3.1 Juniper", age=15)
        self.put(
            4,
            "Juniper",
            "Have Orchid implement it. Ask Juniper to review before making a PR.",
            age=50,
            primary="Orchid",
        )
        panel = self.call("panel", id="4", tool="Juniper")
        self.assertEqual((panel["mentionTool"], panel["count"]), ("ABC-3.1 Juniper", 3))
        self.assertEqual(panel["post"]["entityMatches"][0]["certainty"], "likely")
        self.put(5, "Juniper", "Juniper leads PR for the fashion brand.", age=5)
        self.assertFalse(self.call("get", id="5")["entityMatches"])
        self.assertEqual(self.call("search", tool="ABC-3.1 Juniper")["total"], 4)

    def test_profile_photo_scope(self):
        self.put(1)
        self.put(2)

        def photo():
            return self.call("panel", id="1")["others"][0].get("photo")

        for value in (
            "https://example.com/tracker.png",
            "1/../../unknown.jpg",
            "1/path.jpg?text=abc",
            "21/profile_normal.jpg",
        ):
            self.store.ingest(
                source(
                    2,
                    handle="author2",
                    body="I tested Juniper 3.1 on coding workload 2.",
                    photo=value,
                )
            )
            self.assertIsNone(photo())  # Raw image paths never leave the archive.
        self.assertNotIn("photo", self.call("get", id="2"))
        self.call("delete", id="2")
        self.assertFalse(self.call("panel", id="1")["others"])
