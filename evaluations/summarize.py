"""Recompute the panel response-time medians offline."""

import csv
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def panels():
    with (ROOT / "panel.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    print("Panel generation   Prompt    Median (ms)")
    for model in dict.fromkeys(r["model"] for r in rows):
        for prompt in ("layout", "plain"):
            group = [r for r in rows if r["model"] == model and r["prompt"] == prompt]
            trials = {(int(r["post_index"]), int(r["repeat"])) for r in group}
            if len(group) != 30 or trials != {
                (i, j) for i in range(10) for j in range(3)
            }:
                raise ValueError(f"Incomplete or duplicated rows for {model} {prompt}")
            ms = median(float(r["done_ms"]) for r in group)
            print(f"{model:18} {prompt:8} {ms:10.1f}")


if __name__ == "__main__":
    panels()
