# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Regression sensitivity. Exercise the same synthetic card in disposable extensions."""

from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import smoke
import timelines


def replay(label, filename, current, broken):
    with tempfile.TemporaryDirectory(prefix="flint-regression-") as tmp:
        root = Path(tmp)
        shutil.copytree(smoke.ROOT / "extension", root / "extension")
        path = root / "extension" / filename
        source = path.read_text()
        if source.count(current) != 1:
            raise RuntimeError(f"Update the regression injection for {label}")
        path.write_text(source.replace(current, broken))
        with patch.object(smoke, "ROOT", root):
            try:
                smoke.main(timelines.exercise)
            except AssertionError as error:
                if str(error) != "no countdown on the Trending text":
                    raise
                print(f"Detected {label} — {error}", flush=True)
            else:
                raise AssertionError(f"Missed regression for {label}")


if __name__ == "__main__":
    # A broken harness or a universally failing test is not a regression detector.
    smoke.main(timelines.exercise)
    replay("route omitted", "routes.js", "lists|trending|events", "lists|events")
    replay(
        "outer link treated as embedded",
        "capture.js",
        "if (boundary === row) return true;",
        "if (!boundary) return true;",
    )
    replay(
        "missing text ID outside standalone",
        "capture.js",
        "if (!text) {\n        // Compact cards",
        "if (!text && location.pathname.includes('/status/')) {\n        // Compact cards",
    )
