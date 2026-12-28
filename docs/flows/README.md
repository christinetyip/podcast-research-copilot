# Formal design review

[Recognition before saving](recognition/README.md) · [Intentional hover and early analysis](hover/README.md) · [Saved answers](saved/README.md)

## Copied pitch suggestions

[Validate a model reply before publishing it](proposal/README.md) covers an online worker receiving an unusable answer. The [connection model](recovery/recovery.qnt) assumes that an online reply succeeds. The [editorial model](editorial/Editorial.tla) begins with a decision already made. The proposal check covers the gap between them.

## Temporary storage outages

[Automatic recovery after a failed local write](storage/README.md) covers confirmed posts awaiting analysis or search indexing. A lost desktop connection and a blocked local database are independent failures. The new check exercises both workers, including writes that arrive after an edit or removal.

## Capture release check

The eight follow-up promises passed across 541 states and 5,558 transitions in three additional models. Each injected regression produced its expected counterexample. These results are separate from the earlier recognition check.

- [Across views, navigation, edits and updates](continuity/README.md) covers 6, 8, 9 and 12.
- [Required layout coverage](coverage/README.md) covers 7.
- [Expansion, removal and offline recovery](recovery/README.md) covers 10, 11 and 13.

Before a local release, use `python3 tests/check_capture.py` from the project root after [browser setup](../../VERIFICATION.md#repeat-the-checks). It requires cached uv dependencies, runs offline with isolated archives and exits on the first failure. To reproduce the formal checks, use [the toolchain below](#recheck) with `python3 docs/flows/check.py` followed by `python3 docs/flows/check_continuity_negative.py`. Run compilers sequentially.

## December 28 trial recheck

The seven previously retained models passed across 4,851 states. The new recognition model passed five promises over 672 additional states. The negative checks detected all seven injected snapshot errors. The test run used disposable copies. Their generated reports match the linked reports.

The standard command now covers the [hover](hover/report.md) and [saved answer](saved/report.md) checks as well. The original Ask model deliberately violates three rules. Its failures must remain detectable. Retry, refresh and bounded are historical alternatives. The snapshot model covers an active investigation. The saved model separately covers explicit history, where the answer survives removal of a source with an unavailable citation.

The hover model assumes the browser already identified a source. The [recognition model](recognition/README.md) checks the earlier step. Verify the step before that with [timeline tests](../../tests/timelines.py), [repost tests](../../tests/repost.py), [photo and scroll tests](../../tests/hover_scroll.py) and [privacy tests](../../tests/privacy.py). Use [recapture tests](../../tests/test_preview.py) for removal followed by a fresh intentional save. The hover model itself stops at deletion. Bookmark actions and some panel labels in historical diagrams predate the current UI.

## Ask Flint snapshots

**28 December 2026 · Current decision** · Each submission gets one snapshot and one 60-second deadline. There are no automatic restarts. [Walk through the current design](snapshot/mocks/index.html) · [Model](snapshot/snapshot.qnt) · [TLC report](snapshot/report.md) · [Full graph](snapshot/full.svg).

**7** · Ask Flint uses the scope, matching sources and versions from when you press Proceed. Deleting a source invalidates affected work and unsaved answers. An explicitly saved answer keeps a missing-source warning. Changing scope cancels the investigation and requires a new submission.

**9** · An investigation can never restart indefinitely. Within its overall time budget, the user receives an answer, a clearly identified partial answer, or an actionable explanation of why the investigation could not finish.

The X popover and archive remain live. New posts, recategorization, unbookmarking, and corrected extraction do not change the selected versions, coverage or clock of the current answer. Display the selection time. Revoke a deleted source even if the active answer is already visible. Keep separately saved history with an unavailable citation. Stop with an explanation and keep the draft. A new explicit submission reads the updated archive.

## Results and acceptance tests

| # | Promise | Selected design | How to test |
|---|---|---|---|
| 1 | A successfully captured post is never silently lost or duplicated. | [Pass](capture/report.md) | Interrupt after SQLite commit but before the receipt, reopen Chrome and retry. Expect one source ID. Interrupt before commit and check the queue still holds the event. |
| 2 | The popover always shows information for the correct post. | [Pass](inspect/report.md) | Inspect Theo then Nina. Release both replies in either order. The panel and archive link must still target Nina. |
| 3 | Background processing never overrides your navigation. | [Pass](inspect/report.md) | Close the panel or follow its archive link while a request is pending. Deliver success and failure separately. Stay at the chosen destination. |
| 4 | Your manual corrections always take precedence. | [Pass](evidence/report.md) | Edit the finding during extraction, expand the source and retry. Keep the edit and clear the superseded summary. |
| 5 | Deleting a post removes its contribution to the archive. | [Pass in storage](evidence/report.md), [pass](snapshot/report.md) | Delete with a worker, capture replay and question pending. Check source, search, counts, derived records, answers and citations after all callbacks. |
| 6 | Historical UI · Removing a bookmark preserves the original archived post. | [Pass](evidence/report.md) | Unbookmark and verify the source is retrievable in the full archive. Retention expiry is separate. |
| 7 | Ask Flint uses the scope, matching sources and versions from when you press Proceed. Deleting a source invalidates affected work and unsaved answers. An explicitly saved answer keeps a missing-source warning. Changing scope cancels the investigation and requires a new submission. | [Pass](snapshot/report.md) | Remove a bookmark, edit a finding and add a post before the first read. Verify the old selection. Change scope and release an old reply. Only a new submission can read the new scope. |
| 8 | Ask Flint accurately discloses how much evidence it examined. | [Pass](snapshot/report.md) | Stop after zero, one and two of two originals. Compare the count and partial flag to actual per-request read logs. Include zero matches. |
| 9 | Bounded investigation and explicit outcome, as worded above. | [Pass](snapshot/report.md) | Hang every tool, correct at the last tick, change again, inject unrelated updates, then release obsolete replies. Verify elapsed time, coverage, scope and recovery. |

## What changed in the counterexamples

1. **Delete Maya after a read** · Discard the answer, including a late callback. This is still a failure in the [original design](ask/report.md).
2. **Remove Maya’s bookmark after Proceed** · The previous scope check flagged this. Under the revised promise, her frozen original remains eligible even if unbookmarked before the first read. The next Bookmarked submission excludes it.
3. **Narrow the scope before reading Leo** · Cancel the old investigation. No further original can be fetched on its behalf. Keep the question for review.
4. **Tool failure then deletion** · The [first snapshot check](snapshot/initial/report.md) found that an empty stopped result retained a selected ID after deletion. The model now clears it even on that path. The runtime drops unsuccessful requests and releases their read transaction.

The [historical walkthrough](index.html) shows the former live-membership rule. The [bounded retry design](bounded/report.md) is superseded. The historical models and three original failures remain regression fixtures.

## Recheck

Use [Flow Promises](https://github.com/bkase/plugins/blob/6f35f6ae6b3581c499bdfcae080932b4ffa7e281/pstack/skills/flow-promises/SKILL.md) with Quint 0.33.0, Node 22.21.1, Java 21, TLC 2.19 (tla2tools 1.7.4) and Python 3. Set SKILLS to the plugin checkout’s pstack/skills directory and TLA2TOOLS to the local tla2tools.jar. Put quint, node and java on PATH. First use may fetch Apalache and Pele. From the project root run

```sh
python3 docs/flows/check.py
python3 docs/flows/check_proposal_negative.py
```

[check.py](check.py) invokes Flow Promises separately for all listed models, including recognition, hover and saved answers, in fresh output directories. It expects exactly the three known failing Ask rules, requires both candidates and the other models to pass and regenerates the reports and charts. Expected failures are preserved as regression fixtures. The model checks run locally without X, the personal archive or GPU. The only notation change needed was an ASCII ellipsis in the removal control for TLA+ parsing.



After the main run finishes, run `python3 docs/flows/check_negative.py` with the same environment. Run the compilers sequentially. Seven disposable regressions must fail. They substitute a newer version, remove a frozen bookmark, add a new arrival, restart on correction, reset time, retain a deleted post or ignore a scope change.

Run `python3 docs/flows/recognition/check_negative.py` for ten recognition regressions, then `uv run tests/timeline_regressions.py` to replay the three Trending failures in temporary Chromium profiles.

## Graph and limits

| Model | States | Transitions | Artifacts |
|---|---:|---:|---|
| Proposal validation | 60 | 121 | [Report](proposal/report.md) · [Failure examples](proposal/counterexamples.txt) · [SVG](proposal/proposal.svg) |
| Local storage | 220 | 687 | [Report](storage/report.md) · [States](storage/mocks/index.html) · [SVG](storage/storage.svg) |
| Recognition | 672 | 12,780 | [Report](recognition/report.md) · [Screens](recognition/mocks/index.html) · [SVG](recognition/recognition.svg) |
| Capture | 46 | 136 | [Report](capture/report.md) · [SVG](capture/capture.svg) · [Mermaid](capture/capture.mmd) |
| Inspect | 136 | 784 | [Report](inspect/report.md) · [SVG](inspect/inspect.svg) · [Mermaid](inspect/inspect.mmd) |
| Evidence | 454 | 2,812 | [Report](evidence/report.md) · [SVG](evidence/evidence.svg) · [Mermaid](evidence/evidence.mmd) |
| Ask · original | 794 | 2,906 | [Report](ask/report.md) · [Failure paths](ask/ask.svg) · [Mermaid](ask/ask.mmd) · [Full graph](ask/full.svg) · [Full Mermaid](ask/full.mmd) |
| A · [Retry](retry/retry.qnt) | 462 | 1,727 | [Report](retry/report.md) · [SVG](retry/retry.svg) · [Mermaid](retry/retry.mmd) |
| B · [Refresh](refresh/refresh.qnt) | 456 | 1,704 | [Report](refresh/report.md) · [SVG](refresh/refresh.svg) · [Mermaid](refresh/refresh.mmd) |
| **Historical B · [Bounded](bounded/bounded.qnt)** | 1,376 | 10,908 | [Report](bounded/report.md) · [SVG](bounded/full.svg) · [Mermaid](bounded/full.mmd) |
| **Snapshot** | 3,672 | 27,660 | [Report](snapshot/report.md) · [SVG](snapshot/full.svg) · [Mermaid](snapshot/full.mmd) |
| Live and replay isolation | 7 | 22 | [Report](trial/report.md) · [SVG](trial/trial.svg) · [Model](trial/trial.qnt) |

The trial model checks mode honesty and reset while a reply is outstanding. It abstracts the database revision as current or obsolete for one reused ID, with one worker. A failed request can be retried explicitly. Replay cannot silently replace a failed live result. See [the standalone replay checks](../../tests/replay.py) for the current offline experience.

The [render-only merge](merge.mjs) groups the full snapshot graph into eight labels and 36 arrows. Collection and Question combine differing scopes and source versions. Waiting splits before and after the first original. Answer splits by completeness. Stopped distinguishes deletion from other explanations. Steps with the same source and destination share an arrow, including self-loops. The original Ask graph uses ten labels, the historical bounded graph seven. No grouping affects verification.

The model has two potential sources, two versions of Maya’s finding, a later arrival, two scopes and four clock ticks. A bookmark represents mutable eligibility. Time must advance independently of the model. The user may cancel or leave. TLC checks model behavior, not real-time scheduling, semantic correctness or distributed atomicity. A sleeping browser can repaint only when resumed. A deletion can briefly precede notification in another tab. The [implementation tests](../../tests/test_investigation.py), [native smoke test](../../tests/smoke.py) and [browser clock test](../../tests/deadline.cjs) cover these contracts separately. See [running the checks](../../README.md).
