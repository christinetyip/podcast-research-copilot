"""One disposable counterexample per accepted guarantee, including temporal recovery."""

import os
import subprocess
import tempfile
from pathlib import Path


def detect(name, rule, before, after):
    base = Path(__file__).resolve().parent / name
    model = (base / (name + ".qnt")).read_text()
    if model.count(before) != 1:
        raise ValueError(f"Stale mutation for {rule}")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        spec = work / (name + ".qnt")
        spec.write_text(model.replace(before, after))
        (line,) = [
            entry
            for entry in (base / (name + ".cfg")).read_text().splitlines()
            if entry.endswith(" " + rule)
        ]
        spec.with_suffix(".cfg").write_text(f"INIT q_init\nNEXT q_step\n{line}\n")
        result = subprocess.run(
            [
                Path(os.environ["SKILLS"]) / "flow-promises/scripts/check",
                spec,
                "--view",
                base / "view.mts",
                "--out",
                work / "out",
            ],
            check=False,
            cwd=work,
            capture_output=True,
            text=True,
        )
        report = work / "out/report.md"
        if (
            result.returncode != 1
            or not report.is_file()
            or f"## {rule} breaks" not in report.read_text()
        ):
            raise AssertionError(
                f"Missing counterexample {rule} {result.stdout[-700:]} {result.stderr[-700:]}"
            )
        print(
            rule,
            report.read_text().split(f"## {rule} breaks")[1].split("##")[0].strip(),
            flush=True,
        )


if __name__ == "__main__":
    detect(
        "continuity",
        "SamePost",
        'if(p=="Embedded") "Inner"',
        'if(p=="Embedded") "Outer"',
    )
    detect("coverage", "AllLayouts", "passed==required", "passed.size()>=6")
    detect(
        "continuity",
        "HistoryRestores",
        'if(s.oldTab) "Refresh this tab" else "Countdown"',
        'if(s.oldTab or s.history) "Refresh this tab" else "Countdown"',
    )
    detect("continuity", "RestartOnEdit", "observed:not(s.edited)", "observed:s.edited")
    detect(
        "recovery",
        "LongestBody",
        "body:if(expand) observed else s.body",
        "body:observed",
    )
    detect("recovery", "FreshResults", "if(s.claim==s.rev) {...s", "if(s.body>0) {...s")
    detect(
        "continuity",
        "RefreshGuidance",
        'oldTab) "Refresh this tab" else "Countdown"',
        'oldTab) "Feed" else "Countdown"',
    )
    detect(
        "recovery",
        "Resumes",
        'if(s.claim==s.rev) "Waiting"',
        'if(s.claim==s.rev) "Failed"',
    )
    # Losing either worker after a full disk used to leave a confirmed post
    # pending indefinitely, even with a healthy desktop.
    for worker in ("analysis", "indexer"):
        detect("storage", "CatchesUp", f'{worker}:"retry"', f'{worker}:"stopped"')
    detect("storage", "CurrentOnly", "if(s.rev==s.claim)", "if(true)")
    detect("storage", "CurrentOnly", "if(s.rev==s.vector)", "if(true)")
    detect("storage", "Retained", 'analysis:"retry"', 'analysis:"retry",saved:false')
