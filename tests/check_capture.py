"""One local release check for hover, recognition, recovery and replay safety."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITES = (
    "continuity",
    "timeline_regressions",
    "podcast_panel",
    "dashboard",
    "deadline",
    "repost",
    "hover_scroll",
    "privacy",
    "hover",
    "smoke",
)


def check():
    env = os.environ.copy()
    env.pop("FLINT_LAUNCHER", None)
    env.pop("PYTHONOPTIMIZE", None)
    env["UV_OFFLINE"] = "1"

    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=ROOT, env=env)

    run(
        "uv",
        "run",
        "--python",
        "3.13",
        "--with",
        "pillow==13.0.0",
        "python",
        "-m",
        "unittest",
        "-q",
    )
    run("node", "tests/worker.cjs")
    for suite in SUITES:
        print("Checking", suite, flush=True)
        run("uv", "run", f"tests/{suite}.py")
    run("uv", "run", "tests/hover_live.py", "--replay")
    print("PASS capture checks", flush=True)


if __name__ == "__main__":
    check()
