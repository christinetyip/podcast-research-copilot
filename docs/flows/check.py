"""Reproduce the flow checks. No application, credentials, or archive required."""

import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
SCRIPTS = Path(os.environ["SKILLS"]).resolve() / "flow-promises/scripts"
MODELS = (
    "proposal",
    "storage",
    "continuity",
    "coverage",
    "recovery",
    "recognition",
    "hover",
    "saved",
    "capture",
    "inspect",
    "evidence",
    "snapshot",
    "trial",
    "ask",
    "retry",
    "refresh",
    "bounded",
)


def full_dump(work, name):
    # This additional run is for rendering only. Stop-on-violation would truncate
    # the graph. Use the same Init and Next, without changing any transitions.
    src = HERE / name
    with (work / f"{name}.tla").open("w") as out:
        sp.run(
            [
                "quint",
                "compile",
                "--target",
                "tlaplus",
                "--main",
                name,
                src / f"{name}.qnt",
            ],
            cwd=work,
            stdout=out,
            check=True,
        )
    dist = Path(os.getenv("QUINT_HOME", Path.home() / ".quint"))
    with zipfile.ZipFile(
        sorted(dist.glob("apalache-dist-*/apalache/lib/apalache.jar"))[-1]
    ) as z:
        for module in ("Apalache.tla", "Variants.tla"):
            (work / module).write_bytes(z.read("tla2sany/StandardModules/" + module))
    (work / "graph.cfg").write_text("INIT q_init\nNEXT q_step\n")
    sp.run(
        [
            "java",
            "-XX:+UseParallelGC",
            "-cp",
            os.environ["TLA2TOOLS"],
            "tlc2.TLC",
            "-workers",
            "1",
            "-config",
            "graph.cfg",
            "-dump",
            "dot,actionlabels",
            f"{name}.dot",
            f"{name}.tla",
        ],
        cwd=work,
        check=True,
    )
    sp.run(
        ["node", HERE / "merge.mjs", work / f"{name}.dot", name], cwd=src, check=True
    )
    chart = "recognition" if name == "recognition" else "full"
    sp.run(
        ["node", SCRIPTS / "render.mjs", chart + ".mmd", chart + ".svg"],
        cwd=src,
        check=True,
    )


def check():
    with tempfile.TemporaryDirectory(prefix="flint-verification-") as tmp:
        work = Path(tmp)
        for name in MODELS:
            base = HERE / name
            result = sp.run(
                [
                    SCRIPTS / "check",
                    base / (name + ".qnt"),
                    "--view",
                    base / "view.mts",
                    "--out",
                    work / name,
                ],
                cwd=work,
            )
            # Original design is a regression fixture with known failures.
            expected = 1 if name == "ask" else 0
            if result.returncode != expected:
                raise RuntimeError(f"Unexpected result for {name}: {result.returncode}")
            report = work / name / "report.md"
            if name == "ask":
                breaks = {
                    line.split()[1]
                    for line in report.read_text().splitlines()
                    if line.startswith("## ") and line.endswith(" breaks")
                }
                if breaks != {"NoDeletedCitation", "ScopeAtRead", "ScopeAtAnswer"}:
                    raise RuntimeError("The original traces changed")
            if "Rules not checked" in report.read_text():
                raise RuntimeError(f"Incomplete verification for {name}")
            shutil.copyfile(report, base / "report.md")
        for name in ("ask", "bounded", "snapshot", "recognition"):
            full_dump(work, name)


if __name__ == "__main__":
    check()
