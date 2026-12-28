# Hover to inspect

[Design study](mocks/index.html) · [Transition chart](hover.svg) · [Model](hover.qnt) · [TLC report](report.md)

In intentional capture mode the 1.5-second ring is a save decision. With analysis enabled, a warm, idle Flint session can get a head start at 300 ms. The host sends visible text to the configured server. The provisional job never uses the durable Chrome outbox or a temporary archive row. Cancelling withdraws the job and discards results. A model call already running may finish. A disconnected candidate expires after three seconds when the worker checks it. An in-flight job that was promoted to a real save uses the ordinary version and deletion checks.

## Eight safety checks

TLC passed all eight invariants across 466 states and 2,151 transitions. Each line names its invariant in the [configuration](hover.cfg).

1. **Cancelled** — leaving early creates no entry.
2. **Preserved** — cancellation preserves a previous save, note and correction.
3. **Isolated** — provisional analysis never appears in the shared archive. Implementation tests also check search, counts, candidate suggestions and the Ask snapshot.
4. **Identity** — only the committed source version receives the result.
5. **Single** — a shortcut promotes the current attempt without duplicating its save or analysis. One logical analysis can contain a [bounded repair](../proposal/README.md) after validation rejects a copied suggestion. The hover model counts starts of logical jobs. Proposal counts individual calls within a job.
6. **Removed** — a late reply cannot restore a deleted source.
7. **Confirmed** — the saved state requires an acknowledged archive write. A timeout can mean the write succeeded but the reply was lost. Retry is idempotent.
8. **Priority** — waiting confirmed work prevents a speculative start. This is an admission rule. An existing GPU call may still delay a new request.

The finite model covers one commitment, up to three successive targets or source versions, a previous save, a single inference slot, delayed delivery and possible failure. Cancel, blur, loss of eligibility and scrolling share a transition. A busy flag represents deliberate work. The model checks safety, not timing, liveness, model quality, Chrome storage behavior or GPU preemption. The implementation uses a document-bound token and compares ID, handle, author, text and publication time. The content script checks the actual hit target again before both timers fire. Saved results are reused. The cold path waits for commitment.

## Reproduce

Use the toolchain in the [parent guide](../README.md). From this directory run

```sh
"$SKILLS/flow-promises/scripts/check" hover.qnt --view view.mts --config hover.cfg --out "$(mktemp -d)"
```

After [browser setup](../../../VERIFICATION.md#repeat-the-checks), run `python3 tests/check_capture.py` from the project root. This includes the simulated hover timing check and uses isolated archives. The [live browser trial](../../../tests/hover_live.py) uses the [configured Flint server](../../setup.md#live-inference-with-llamacpp).

## Measurement plan

The user controls both the browser and the inference server. Local inference allows analysis to start before a save decision without sending incidental hovers to a third-party model provider. A remote provider would change that privacy analysis. The trade-offs are discarded work, electricity, contention and the time a deliberate request spends waiting. The bridge releases its session on shutdown or after an idle hour. A user-managed llama-server stays up until its operator stops it. An incidental hover never starts a cold session.

To measure the effect of speculative inference, compare the same fresh synthetic posts with and without early start. Randomize the order and reset the isolated archive between conditions. Separate cold launches, warm idle sessions, contention and cached revisits. Track the full time from gesture to useful evidence, work discarded on cancellation, queue growth and the impact on deliberate requests.

For the simulated path, run `uv run --offline tests/hover_live.py --replay` after [setup](../../../VERIFICATION.md#repeat-the-checks). The test exercises a slow result and checks that cancellation creates no entry. The [live harness](../../../tests/hover_live.py) uses the same inference settings as the live extension. Keep timing traces separate from personal data.
