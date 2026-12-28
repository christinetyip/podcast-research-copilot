"""Warm, matched inference comparison. Only fixed synthetic inputs. Use python3 -B -m evaluations.compare."""

import json
import time
from pathlib import Path

from copilot import editorial, inference
from evaluations.baseline import inference as old

DATA = Path(__file__).resolve().parent


class Count:
    def __init__(self, c):
        self.client = c
        self.calls = []

    def complete(self, *a, **kw):
        answer = self.client.complete(*a, **kw)
        t = answer["timings"]
        self.calls.append(
            [
                answer["usage"]["prompt_tokens"],
                answer["usage"]["completion_tokens"],
                round(t["prompt_ms"] + t["predicted_ms"], 2),
            ]
        )
        return answer


def run(session=inference.session):
    pitches = json.loads((DATA / "candidates.json").read_text())
    rows = []
    with session() as c:
        for i, (expected, link, ep, body) in enumerate(
            json.loads((DATA / "heldout.json").read_text())
        ):
            candidates = pitches if i in (1, 2, 3, 6, 7, 8, 10) else []
            row = {"case": i + 1}
            for m in ["archive", "podcast"][:: (-1) ** i]:
                meter = Count(c)
                t = time.perf_counter()
                try:
                    if m == "podcast":
                        r = editorial.extract(meter, body, candidates)
                        row["proposal"] = r
                        row["decision"] = r["action"] == expected
                        row["link"] = r["target"] == link
                        row["episode"] = (r.get("episode") or {}).get("id", "") == ep
                    else:
                        old.extract(meter, body, {})
                except (ValueError, TypeError, KeyError, IndexError) as err:
                    row[m + "_error"] = (
                        type(err).__name__ if m == "archive" else str(err)[:100]
                    )
                row[m + "_wall_ms"] = round((time.perf_counter() - t) * 1000, 1)
                row[m] = meter.calls
            rows.append(row)
            print(
                i + 1,
                row.get("proposal", {}).get("action"),
                row.get("podcast_error", ""),
                flush=True,
            )
            (DATA / "rerun.json").write_text(
                json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
            )


if __name__ == "__main__":
    run()
