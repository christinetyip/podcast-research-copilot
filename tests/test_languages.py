"""Language names in experiments, porting and mixed-tool reports. Synthetic inputs."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from copilot.store import DAY, Store

from .test_store import NOW, extraction, source


class LanguageIndex(unittest.TestCase):
    def setUp(self):
        time = patch("copilot.store.time.time", return_value=NOW)
        self.clock = time.start()
        self.addCleanup(time.stop)
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def call(self, action, **kw):
        return self.store.handle(dict(action=action, **kw))

    def put(self, i, body, product="", tools=None, age=20):
        self.store.ingest(
            source(i, body=body, age=age),
            extraction(
                product=product,
                tools=tools or [],
                topics=["Rust model improvement"],
                origin="live",
            ),
        )

    def trial(self):
        self.put(
            1,
            "Did a flume poc for this project. Fewer speedups than the rust version but it caught bugs.",
            "rust",
            ["rust"],
        )

    def anchor(self):
        self.put(2, "I rewrote the CLI in Flume.", "CLI", ["Flume"])

    def test_build_uses_archive_evidence_and_repairs_unsupported_topic(self):
        body = "We built a browser from scratch in blood.\n\nSupports Orbit and Strata."
        self.store.ingest(
            source(1, body=body),
            extraction(
                product="browser",
                tools=["browser", "Orbit", "Strata"],
                topics=["browser built from scratch in Rust", "Browser automation"],
                origin="live",
            ),
        )
        self.assertNotIn("Blood", self.call("get", id="1")["tools"])
        self.put(2, "Rewrote the interpreter in Blood.", "Blood")
        self.put(3, "This repo is written in blood.")
        panel = self.call("panel", id="1")
        self.assertEqual((panel["subject"], panel["mentionTool"]), ("Blood", "Blood"))
        self.assertEqual(panel["post"]["tools"], ["Blood", "Orbit", "Strata"])
        self.call("edit", id="1", changes={"topics": ["My engines"]})
        self.call("delete", id="2")
        self.assertNotIn("Blood", self.call("get", id="1")["tools"])
        self.put(4, "We built a parser in Blood.", "Blood")
        self.assertEqual(self.call("get", id="1")["topics"], ["My engines"])
        self.assertEqual(self.call("panel", id="1")["mentionTool"], "Blood")

    def test_build_preserves_named_products_and_requires_software_context(self):
        self.anchor()
        self.put(1, "I built Acorn, a browser in flume.", "Acorn")
        self.assertEqual(self.call("get", id="1")["tools"], ["Acorn", "Flume"])
        self.put(20, "A web browser written entirely in flume.", "web browser")
        self.assertEqual(self.call("panel", id="20")["mentionTool"], "Flume")
        self.put(3, "I built Acorn browser in flume.", "Acorn")
        self.assertEqual(self.call("get", id="3")["tools"], ["Acorn", "Flume"])
        self.assertEqual(self.call("get", id="3")["product"], "Acorn")
        self.put(4, "Writing a new SQL engine from scratch in pure flume.", "engine")
        self.assertEqual(self.call("panel", id="4")["mentionTool"], "Flume")
        for i, body in enumerate(
            [
                "I built a cabin in Flume.",
                "We built a browser in flume-plus.",
                "I built a server in FlumeStudio.",
                "We built a server in two hours. The team is in Flume.",
                "A poster written in Flume.",
            ],
            5,
        ):
            self.put(i, body)
            self.assertNotIn("Flume", self.call("get", id=str(i))["tools"])

    def test_tool_additions_are_post_scoped_and_stale_edits_do_not_overwrite(self):
        body = "Built a demo with Acorn, Birch and Maple."
        self.put(2, body, "Acorn")

        def revision():
            return self.call("panel", id="2")["toolRevision"]

        def save(token, mention, label=""):
            return self.call(
                "addInspectedTool",
                id="2",
                toolRevision=token,
                mention=mention,
                label=label,
            )

        token = revision()
        for bad in [None, [], " ", "Fir", "corn", "x" * 81]:
            self.assertTrue(save(token, bad)["invalid"])
        self.assertTrue(save(token, "ACORN")["duplicate"])
        self.call("edit", id="2", changes={"note": "personal", "topics": ["Demos"]})
        self.assertTrue(save(token, "Birch", "Birch Studio")["saved"])
        self.assertTrue(save(token, "Maple")["changed"])
        token = revision()
        self.assertTrue(save(token, "birch")["duplicate"])
        self.assertTrue(save(token, "Maple", "Birch Studio")["duplicate"])
        self.assertTrue(save(token, "Maple")["saved"])
        token = revision()
        self.put(2, body, "Acorn")
        self.assertTrue(save(token, "Birch")["changed"])
        post = self.call("get", id="2")
        self.assertEqual(post["tools"], ["Acorn", "Birch Studio", "Maple"])
        self.assertEqual(
            post["toolAliases"], {"birch": "Birch Studio", "maple": "Maple"}
        )
        self.assertEqual((post["note"], post["topics"]), ("personal", ["Demos"]))
        token = revision()
        self.call("edit", id="2", changes={"toolAliases": {"Acorn": "Acorn Plus"}})
        self.assertTrue(save(token, "Birch")["changed"])
        token = revision()
        self.call("delete", id="2")
        self.assertTrue(save(token, "Birch")["changed"])
        post = source(2, body=body, inspected=True, keep=True)
        self.call("resave", post=post, removedRev=self.store.removal_revision("2"))
        self.put(2, body, "Acorn")
        self.assertTrue(save(token, "Birch")["changed"])

    def test_add_first_tool_cross_topic_and_limit(self):
        self.put(1, "Run this with Flume, Cedar, Birch, Fir, Ash, Pine or Oak.")
        self.anchor()

        def add(mention):
            panel = self.call("panel", id="1")
            return self.call(
                "addInspectedTool",
                id="1",
                toolRevision=panel["toolRevision"],
                mention=mention,
            )

        self.assertTrue(add("Flume")["saved"])
        self.assertEqual(self.call("panel", id="1", tool="Flume")["count"], 1)
        self.assertEqual(self.call("search", tool="Flume")["total"], 2)
        for name in ["Cedar", "Birch", "Fir", "Ash", "Pine"]:
            self.assertTrue(add(name)["saved"])
        self.assertTrue(add("Oak")["limit"])
        self.assertEqual(len(self.call("get", id="1")["tools"]), 6)

    def test_reverse_arrival_and_cross_topic_discovery(self):
        self.trial()
        self.assertEqual(self.call("get", id="1")["tools"], ["rust"])
        self.put(3, "My repo is written in Flume and edited with Fir.", "Fir")
        self.put(4, "A shell in pure Flume. Cut in FlumeStudio.", "FlumeStudio")
        self.put(
            5,
            "Port to flume and then port the fixes back to rust.",
            "Port to flume and then port the fixes back to rust",
        )
        self.put(6, "Video made in Flume w/ Fir.")
        self.put(7, "Check out the renderer rewrite in flume.")
        self.put(8, "Rebuilt in Flume.", "Flume")
        self.anchor()
        panel = self.call("panel", id="1")
        self.assertEqual(panel["post"]["tools"], ["Flume", "Rust"])
        self.assertFalse(panel["post"]["title"])
        self.assertEqual(panel["post"]["category"], "Intelligence")
        self.assertEqual(panel["mentionTool"], "Flume")
        self.assertEqual((panel["authors"], panel["count"]), (7, 7))
        self.assertEqual(self.call("panel", id="1", tool="rust")["mentionTool"], "Rust")
        self.assertEqual(self.call("get", id="4")["product"], "FlumeStudio")
        self.assertEqual(self.call("get", id="5")["product"], "Flume")
        self.assertEqual(self.call("search", subject="Flume", hours=48)["total"], 8)
        self.assertEqual(self.call("search", tool="flume")["total"], 8)

    def test_source_boundaries_and_no_unrelated_merges(self):
        self.anchor()
        self.put(
            1, "A flume PoC was faster than the rust version in the benchmark.", "flume"
        )
        self.assertEqual(self.call("get", id="1")["tools"], ["Flume", "Rust"])
        self.put(
            1, "A flume PoC was faster than the rust version in the benchmark.", "flume"
        )
        self.assertEqual(self.call("panel", id="1")["count"], 1)

    def test_no_substring_or_unrelated_merges(self):
        self.put(2, "Rewrote our compiler in Blood.", "Blood")
        for i, body in enumerate(
            [
                "Testing a bloodshot poc against a rust version for build performance.",
                "Testing a llama.blood poc against the rust version, looking for bugs.",
                "A blood pressure monitor for a hospital project with a software repo.",
                "A proof of concept for clinical blood tests in my software project.",
                "My horror script was written in blood. The code is online.",
                "A token written in blood.",
                "Ported this to Bloodborne.",
                "The repo is in Blood-Lang.",
                "Rewrote it in @blood.",
                "Bloodify builds faster.",
                "Swift is on my desk, the code is a different project.",
            ],
            3,
        ):
            self.put(i, body)
        self.assertEqual(self.call("search", tool="Blood")["total"], 1)

    def test_removal_expiry_and_snapshot(self):
        for i, mode in enumerate(("delete", "bulk", "expire"), 2):
            with self.subTest(mode=mode):
                pid = str(i)
                self.put(
                    pid,
                    "Rewrote our compiler in Flume.",
                    "Flume",
                    age=DAY + 1 if mode == "expire" else 20,
                )
                self.trial()
                self.call("edit", id="1", changes={"note": "mine"})
                now, snapshot = self.store.snapshot()
                try:
                    if mode == "delete":
                        self.call("delete", id=pid)
                    elif mode == "bulk":
                        preview = self.call("previewDelete", ids=[pid])
                        self.call(
                            "deleteMany", ids=[pid], signature=preview["signature"]
                        )
                    else:
                        self.call("settings", retention=1)
                    self.assertEqual(self.call("search", tool="Flume")["total"], 0)
                    self.assertEqual(self.call("panel", id="1")["mentionTool"], "rust")
                    self.assertEqual(
                        len(snapshot._search({"tool": "Flume"}, now, ids_only=True)), 2
                    )
                finally:
                    snapshot.db.close()

    def test_manual_alias_retraction_and_reanalysis(self):
        self.anchor()
        self.trial()
        self.call(
            "edit",
            id="1",
            changes={
                "note": "private",
                "topics": ["Build speed"],
                "category": "Research",
                "toolAliases": {"flume": "Flume Experimental"},
            },
        )
        p = self.call("get", id="1")
        self.assertEqual(
            (p["product"], p["topics"], p["category"]),
            ("Flume Experimental", ["Build speed"], "Research"),
        )
        self.call("edit", id="2", changes={"toolAliases": {"Flume": "Other"}})
        self.assertEqual(self.call("search", tool="Flume")["total"], 0)
        self.assertIn("Flume Experimental", self.call("get", id="1")["tools"])
        self.call("edit", id="2", changes={"toolAliases": None})
        self.assertEqual(self.call("search", tool="Flume")["total"], 1)
        self.assertEqual(self.call("get", id="1")["note"], "private")

    def test_upgrade_uses_original_extractions_and_preserves_overrides(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "archive.sqlite"
            self.trial()
            self.anchor()
            self.call(
                "edit",
                id="1",
                changes={
                    "note": "mine",
                    "category": "Research",
                    "topics": ["Build speed"],
                },
            )
            old = Store(path)
            self.store.db.backup(old.db)
            with old.db:
                old.db.execute("PRAGMA user_version=4")
                old.db.execute("DROP TABLE language_spans")
                old.db.execute("DELETE FROM links WHERE kind='tool' AND id='1'")
                old.db.execute(
                    "UPDATE posts SET product='rust',subject='rust' WHERE id='1'"
                )
            old.close()
            for _ in range(2):
                new = Store(path)
                try:
                    post = new.handle({"action": "panel", "id": "1"})
                    self.assertEqual((post["mentionTool"], post["count"]), ("Flume", 1))
                    for key in ["body", "machine", "note", "manual"]:
                        self.assertEqual(new._row("1")[key], self.store._row("1")[key])
                    self.assertEqual(post["post"]["topics"], ["Build speed"])
                finally:
                    new.close()
