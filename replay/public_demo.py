"""Build the shareable HTML replay from the synthetic browser trial, without a DB."""

import json
import sys
from pathlib import Path

from build import ROOT, bundle

from copilot.pitches import WEIGHT

# Fixed display metadata. The first card qualifies an already saved report.
CASES = {
    10: ("Alex", "Verification"),
    1: ("Alex", "Verification"),
    5: ("Robin", "Local AI"),
    7: ("Drew", "Speed"),
    3: ("Sam", "Intelligence"),
    6: ("Kim", "Intent"),
    0: ("Jo", "Intent"),
    4: ("Eli", "Orchestration"),
}


def samples():
    inputs = json.loads((ROOT / "evaluations/hover-inputs.json").read_text())
    proposals = json.loads(Path(__file__).with_name("proposals.json").read_text())
    notes = json.loads(Path(__file__).with_name("host-notes.json").read_text())
    results = {r["case"]: r for r in proposals}
    for i, (name, category) in CASES.items():
        r = results[i]
        if not r["question"] or r["pitch"] != str(951 if i == 10 else 950 + i):
            raise ValueError(f"Check the source and pitch mapping for case {i}")
        yield {
            "id": str(950 + i),
            "author": name,
            "handle": f"example_{name.lower()}",
            "published": 1798459200 + i * 3600,
            "body": inputs[i],
            "status": "ready",
            "origin": "recorded",
            "hostNotes": notes[str(i)],
            "kind": r["kind"],
            "weight": WEIGHT[r["kind"]],
            "pitchId": r["pitch"],
            "finding": inputs[i],
            "tools": r["tools"],
            "editorial": {
                "category": category,
                "action": r["action"],
                "kind": r["kind"],
                "question": r["question"],
                "addition": r["angle"],
            },
        }


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if path.suffix != ".html":
        raise SystemExit("Supply a new .html output path")
    with path.open("x", encoding="utf-8") as output:
        output.write(bundle(list(samples()), synthetic=True))
