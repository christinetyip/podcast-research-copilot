"""Replay proposal-model paths using the real worker and isolated stores."""

import contextlib
import json
import unittest
from unittest.mock import patch

from host import monitor

from . import test_preview


class Proposal(unittest.TestCase):
    setUp = test_preview.HoverTests.setUp
    send = test_preview.HoverTests.send
    candidate = {
        "id": "900",
        "question": "Should teams split animation work across multiple models?",
        "category": "Orchestration",
        "examples": ["We split animation between tools."],
        "tools": ["Violet"],
    }
    fresh = dict(
        action="creates",
        target="",
        line=1,
        category="Orchestration",
        kind="firsthand",
        tools=["Violet", "Indigo", "Quartz"],
        question="Can different models handle texturing and sound in one game?",
        addition="The author assigns each production task to a different tool.",
        experiment="Compare one tool and three on the same game.",
    )
    echo = dict(fresh, question=candidate["question"], target="1")

    def run_path(self, second, *, preview=None, first=None, delete=False):
        self.engine.session = contextlib.nullcontext()
        self.post["body"] = (
            "I split game production between Violet for sound, Indigo for texturing and Quartz for lighting."
        )
        calls = []

        def generate(client, prompt, data, fields, limit):
            calls.append(bool(data["existing"]))
            self.assertLessEqual(len(calls), 2)
            if len(calls) == 1:
                if preview == "promoted":
                    self.assertTrue(self.send("capture")["saved"])
                return dict(first or self.echo)
            if delete:
                self.a.dispatch(dict(action="delete", id="1"))
            return dict(second)

        def stop(seconds):
            if seconds < 1:
                self.done.set()

        with (
            patch.object(self.s, "pitch_candidates", return_value=[self.candidate]),
            patch("copilot.editorial.complete", side_effect=generate),
            patch.object(self.done, "wait", stop),
        ):
            if preview:
                self.assertTrue(self.send())
                self.assertTrue(self.p.run(self.done))
                if preview != "promoted":
                    self.assertFalse(self.p.run(self.done))
                    self.assertIsNone(self.s._row("1"))
                    self.assertEqual(calls, [True])
                if preview == "cancel":
                    self.p.cancel()
                    self.assertIsNone(self.p.echoed_revision)
                    return
            if preview != "promoted":
                self.assertTrue(self.send("capture")["saved"])
            monitor([self.a], self.engine, self.done)
        self.assertEqual(calls, [True] if first else [True, False])
        row = self.s._row("1")
        if delete:
            self.assertIsNone(row)
            return
        self.assertEqual(row["body"], self.post["body"])
        return row["status"], json.loads(row["machine"])

    def test_echo_then_valid(self):
        state, result = self.run_path(self.fresh)
        self.assertEqual(state, "ready")
        self.assertEqual(result["question"], self.fresh["question"])
        self.assertEqual(result["tools"], self.fresh["tools"])
        self.assertEqual(
            self.s.db.execute("SELECT COUNT(*) FROM contribution").fetchone()[0], 1
        )

    def test_valid_background_never_forces_a_pitch(self):
        state, result = self.run_path(None, first=dict(self.fresh, action="background"))
        self.assertEqual((state, result["action"]), ("ready", "background"))

    def test_repair_can_also_choose_background(self):
        state, result = self.run_path(dict(self.fresh, action="background"))
        self.assertEqual((state, result["action"]), ("ready", "background"))

    def test_expanded_post_does_not_inherit_the_repair(self):
        self.send("capture")
        self.p.echoed_revision = ("1", self.s._row("1")["rev"])
        longer = self.post["body"] + " Additional measurements and conditions."
        self.send("capture", body=longer)
        job, repair = self.p.claim()
        self.assertEqual(job["body"], longer)
        self.assertFalse(repair)
        self.assertIsNone(self.p.echoed_revision)

    def test_repeated_echo_is_never_published(self):
        self.assertEqual(self.run_path(dict(self.echo, target="")), ("failed", {}))
        self.assertFalse(self.s.handle(dict(action="overview"))["pitches"])

    def test_unsupported_number_on_retry_is_rejected(self):
        self.assertEqual(
            self.run_path(dict(self.fresh, addition="Produced assets 80% faster.")),
            ("failed", {}),
        )

    def test_early_preview_waits_for_save(self):
        self.assertEqual(self.run_path(self.fresh, preview="early")[0], "ready")

    def test_promoted_preview_skips_repeating_bad_prompt(self):
        self.assertEqual(self.run_path(self.fresh, preview="promoted")[0], "ready")

    def test_cancelled_preview_never_retries(self):
        self.run_path(None, preview="cancel")

    def test_removal_during_repair_wins(self):
        self.run_path(self.fresh, delete=True)
        self.assertFalse(self.s.handle(dict(action="overview"))["pitches"])
