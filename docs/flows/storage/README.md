# Recovery after a full disk

[Check results](report.md) · [Flow](mocks/index.html) · [Quint](storage.qnt) · [Implementation tests](../../../tests/test_recovery.py)

**Once Copilot confirms a save, a temporary storage failure must not strand that post.** When writes work again and processing is available, both analysis and search indexing catch up without another hover or a manual restart. Removing or replacing the post invalidates older work.

The original [recovery model](../recovery/README.md) covered a dropped connection to the desktop. It assumed the local queue kept running. A healthy inference server therefore did not rule out a stalled archive.

| Check | What it protects |
| --- | --- |
| Retained | A storage failure alone cannot undo a confirmed save. |
| CurrentOnly | Neither worker can publish an old revision after a change or deletion. |
| CatchesUp | After storage stabilizes, both workers eventually finish the retained revision. |
| NoDeadlock | Every reachable state has a possible next step. |

## Model boundary

One confirmed post, one updated version, removal, independent workers, a shared disk and repeated failures. Failure can happen before a claim or at the final write. Retries abstract elapsed time. The model assumes a running host, enabled processing, scheduler progress, a usable encoder and successful model computation. It promises no completion time and cannot make progress on a permanently full disk. It excludes failures before SQLite confirms the original save. Chrome delivery and interrupted network calls have separate models.

## Runtime checks

The Mac retries SQLite operational errors after 1, 2, 4, 8, 16 and then 30 seconds between attempts. Waiting releases the archive lock. A blocked analysis commit retains the completed result in memory. An interrupted promoted hover can requeue the same saved revision. A process restart may require fresh inference. Every durable update checks the revision.

The synthetic tests use SQLite page limits on a disposable database. A trigger forces a real SQLITE_FULL during publication, after the update begins. The test checks rollback, one model call, one successful write and the retained original. A separate indexing case checks the vector is computed once. Other tests cover interrupted reads, failed claims, superseded versions, removal and disconnection.

## What the regression checks caught

TLC rejected all five disposable changes. The first two reproduce the symptom of a healthy desktop with a stuck local queue.

| Deliberately broken behavior | Counterexample |
| --- | --- |
| Analysis worker exits on storage error | Storage recovers and indexing finishes. Analysis stays pending forever. |
| Indexer exits on storage error | Storage recovers and analysis finishes. The search vector never arrives. |
| Publish an old model result | Claim version 1, update the post, publish version 1. |
| Publish an old search vector | Read version 1, update the post, store the old vector. |
| Clear the saved flag on a write failure | Fill the disk, fail a write and lose the confirmation. |

[Generated traces](counterexamples.txt) · [Fault injection](../check_continuity_negative.py)

## Reproduce

Use the [local toolchain](../README.md#recheck) and run these sequentially from the repository root.

```sh
out=$(mktemp -d)
"$SKILLS/flow-promises/scripts/check" docs/flows/storage/storage.qnt --view docs/flows/storage/view.mts --out "$out"
python3 docs/flows/check_continuity_negative.py
uv run --python 3.13 --with pillow==13.0.0 python -m unittest -q tests.test_recovery
```
