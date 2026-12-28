"""Run TLC against disposable regressions. Only the expected counterexample counts."""

from pathlib import Path
import os
import subprocess
import tempfile

BASE = Path(__file__).resolve().parent
CHECK = Path(os.environ["SKILLS"]) / "flow-promises/scripts/check"
MODEL = (BASE / "recognition.qnt").read_text()


def detect(label, rule, before, after):
    if MODEL.count(before) != 1:
        raise ValueError(f"Update regression injection for {label}")
    with tempfile.TemporaryDirectory(prefix="flint-recognition-") as tmp:
        work = Path(tmp)
        spec = work / "recognition.qnt"
        spec.write_text(MODEL.replace(before, after))
        spec.with_suffix(".cfg").write_text(
            f"INIT q_init\nNEXT q_step\nINVARIANT {rule}\n"
        )
        result = subprocess.run(
            [CHECK, spec, "--view", BASE / "view.mts", "--out", work / "out"],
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
            raise RuntimeError(
                f"{label} missing {rule} violation\n{result.stdout[-700:]} {result.stderr[-700:]}"
            )
        print(
            label,
            report.read_text().split(f"## {rule} breaks")[1].split("##")[0].strip(),
            flush=True,
        )


if __name__ == "__main__":
    detect("Trending omitted", "CountdownStarts", ' or p=="Trending"', "")
    detect("Full row rejected", "CountdownStarts", "or rowVerified(c)", "or false")
    detect(
        "Text ID required outside standalone",
        "CountdownStarts",
        "or uniqueBody(p,c)",
        'or (p=="Standalone" and uniqueBody(p,c))',
    )
    detect(
        "Social label chosen",
        "RightAuthor",
        'if(c=="Repost") "Original" else if',
        'if(c=="Repost") "Sharer" else if',
    )
    detect(
        "Outer author chosen",
        "RightAuthor",
        'else if(c=="Quote") "Inner"',
        'else if(c=="Quote") "Author"',
    )
    detect("Scroll ignored", "StaleWorkCancelled", "running,s'=stopped", "running,s'=s")
    detect(
        "Late work escapes",
        "StaleWorkCancelled",
        'event:"Obsolete",sent:"None"',
        'event:"Obsolete",sent:"Old"',
    )
    detect("Protected card accepted", "PrivateStaysPrivate", 'and c!="Protected"', "")
    detect(
        "First of two quote bodies accepted",
        "PrivateStaysPrivate",
        'and c!="DuplicateQuote"',
        "",
    )
    detect(
        "Silent refusal",
        "ExplainRefusal",
        'else "Unsupported page"\n    all',
        'else "Feed"\n    all',
    )
