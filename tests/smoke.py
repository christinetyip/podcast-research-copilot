# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.56.0"]
# ///
"""Run with uv run tests/smoke.py after installing the matching Playwright Chromium.

Uses a new profile, a temporary native messaging registration and synthetic X markup.
No sign-in, personal extension, GPU or network access is required for the run.
"""

import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from install import extension_id, prepare, register

ROOT = Path(__file__).resolve().parents[1]


def exercise(context):
    page = context.new_page()
    page.goto(f"chrome-extension://{extension_id()}/index.html?demo=1")
    page.locator(".lead h2").wait_for(timeout=5000)
    assert page.evaluate("()=>api({action:'overview',demo:false})").get("total") == 0
    print("PASS isolated native bridge and separate demo")


def main(run=exercise, *, live=False):
    if not live:
        os.environ.pop("FLINT_LAUNCHER", None)
    prepare(offline=True)
    with (
        tempfile.TemporaryDirectory(prefix="flint-bridge-test-") as temp,
        sync_playwright() as pw,
    ):
        profile = Path(temp) / "browser"
        archive = Path(temp) / "test archive"
        register(profile / "NativeMessagingHosts", archive)
        extension = ROOT / "extension"
        context = pw.chromium.launch_persistent_context(
            str(profile),
            channel="chromium",
            headless=True,
            args=[
                f"--disable-extensions-except={extension}",
                f"--load-extension={extension}",
                "--no-first-run",
                "--disable-background-networking",
            ],
        )
        try:
            context.route("https://**/*", lambda route: route.abort())
            run(context)
            assert any(p.name != "chrome-bridge" for p in archive.iterdir()), (
                "Missing isolated host data"
            )
        finally:
            context.close()


if __name__ == "__main__":
    main()
