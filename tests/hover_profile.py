# /// script
# requires-python = ">=3.13,<3.14"
# dependencies = ["onnxruntime==1.23.2","tokenizers==0.22.2","pillow==13.0.0"]
# ///
"""Disposable native host for tests/hover_live.py. No production instrumentation."""

import contextlib
import json
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import host
from copilot import inference
from copilot import preview
from copilot.store import Store


def instrument(path, replay):
    def record(stage, start, end):
        # Skip unrelated background embedding of seeded demo rows.
        if stage == "embedding" and "(index)" in threading.current_thread().name:
            return
        with path.open("a") as out:
            print(json.dumps([stage, start, end]), file=out)

    def wrap(owner, attr, stage):
        original = getattr(owner, attr)

        def measured(*args, **kwargs):
            start = time.time_ns()
            value = original(*args, **kwargs)
            record(
                "offer_skipped" if stage == "offer" and not value else stage,
                start,
                time.time_ns(),
            )
            return value

        setattr(owner, attr, measured)

    session = inference.session

    @contextlib.contextmanager
    def load():
        start = time.time_ns()
        with contextlib.nullcontext(object()) if replay else session() as client:
            record("startup", start, time.time_ns())
            yield client

    inference.session = load
    if replay:
        # Settings require a configured launcher. This stub has no network path.
        os.environ["FLINT_LAUNCHER"] = "isolated-stub"

        def extract(client, body, candidates):
            time.sleep(1.37 if "WestKit" in body else 0.18)
            return dict(
                tools=[next(w for w in body.split() if w.endswith(("Kit", "Nest")))],
                action="creates",
                question="Can we reproduce this startup time?",
                addition="Measure first-run performance.",
                evidence=body,
                topics=["App startup"],
                category="Speed",
                title="Launch time",
                finding=body,
                kind="other",
            )

        host.extract = preview.extract = extract
    wrap(host.Archive, "vector", "embedding")
    wrap(Store, "pitch_candidates", "lookup")
    wrap(preview.Preview, "offer", "offer")
    wrap(preview.Preview, "capture", "capture")
    wrap(Store, "finish", "publish")
    from copilot import editorial

    wrap(editorial, "complete", "model_call")
    for module in (host, preview):
        wrap(module, "extract", "extraction")


if __name__ == "__main__":
    home = Path(os.environ["PODCAST_HOME"]).resolve()
    # Only the smoke harness registers this host, never the personal profile.
    if home.name != "test archive" or not home.parent.name.startswith(
        "flint-bridge-test-"
    ):
        raise SystemExit("Requires a temporary smoke-test profile")
    instrument(home / "timing.jsonl", sys.argv[1] == "replay")
    host.main()
