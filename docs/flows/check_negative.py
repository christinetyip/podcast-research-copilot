"""Inject snapshot policy regressions into disposable copies. Each must be detected."""

import os
from pathlib import Path
import subprocess
import tempfile

base = Path(__file__).resolve().parent / "snapshot"
source = (base / "snapshot.qnt").read_text()
scripts = Path(os.environ["SKILLS"]).resolve() / "flow-promises/scripts"


def reject(action, edits, rule):
    start = source.index("  action " + action)
    end = source.index("\n  }", start)
    body = source[start:end]
    for before, after in edits:
        assert before in body
        body = body.replace(before, after)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        spec = work / "snapshot.qnt"
        spec.write_text(source[:start] + body + source[end:])
        (work / "snapshot.cfg").write_text(
            f"INIT q_init\nNEXT q_step\nINVARIANT {rule}\n"
        )
        result = subprocess.run(
            [
                scripts / "check",
                spec,
                "--view",
                base / "view.mts",
                "--out",
                work / "output",
            ],
            cwd=work,
            capture_output=True,
            text=True,
        )
        report = work / "output" / "report.md"
        if (
            result.returncode != 1
            or not report.exists()
            or f"## {rule} breaks" not in report.read_text()
        ):
            raise AssertionError(
                f"Expected {rule} violation. {result.stdout[-350:]} {result.stderr[-350:]}"
            )
        print("Detected", action, rule, flush=True)


if __name__ == "__main__":
    reject(
        "ReadMaya",
        [("readVersion' = (selected)", "readVersion' = (version)")],
        "SnapshotScope",
    )
    reject(
        "MayaBookmarkChanges",
        [("selected' = (selected)", "selected' = (0)")],
        "SnapshotScope",
    )
    reject(
        "LeoArrives",
        [("includeLeo' = (includeLeo)", "includeLeo' = (true)")],
        "SnapshotScope",
    )
    reject(
        "MayaCorrection",
        [("restarts' = (restarts)", "restarts' = (if (active) 1 else restarts)")],
        "NoRestart",
    )
    reject(
        "MayaCorrection",
        [
            (
                "remaining' = (remaining)",
                "remaining' = (if (active) budget else remaining)",
            )
        ],
        "OriginalDeadline",
    )
    reject("DeleteMaya", [("if (selected != 0)", "if (false)")], "NoDeletedCitation")
    reject(
        "YouNarrowScope",
        [("screen' = (Question)", "screen' = (screen)")],
        "SnapshotScope",
    )
