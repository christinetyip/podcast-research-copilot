# What the models check

Start with [hover cancellation](hover/README.md). Flint can already be working when the pointer leaves a post. The [model](hover/hover.qnt) asks whether that work can leak into the archive. The [Python test](../../tests/test_preview.py) switches to a second post mid-request and checks the actual SQLite records. The [Chromium test](../../tests/hover_scroll.py) scrolls a card out from under a stationary pointer.

The distinction matters. A correct state machine can still receive the wrong input. On Trending, a missing route prevented the countdown from starting. The hover model assumed the post had already been recognized. The [recognition model](recognition/README.md) and [browser regressions](../../tests/timeline_regressions.py) now cover that earlier step.

## Capture release check

Run `python3 tests/check_capture.py` from the repository root after [browser setup](../../VERIFICATION.md#repeat-the-checks). The command uses temporary profiles and synthetic posts. It needs no model or X account.

| Question | Model and result | Implementation test |
|---|---|---|
| Can a protected or ambiguous card trigger work? | [Recognition](recognition/report.md) | [Privacy](../../tests/privacy.py) |
| Does the same post survive a route change or edit? | [Continuity](continuity/README.md) | [Seven views and reloads](../../tests/continuity.py) |
| What if one supported layout never runs? | [Coverage](coverage/README.md) | [Release runner](../../tests/check_capture.py) |
| Can a passing hover save a post? | [Hover](hover/report.md) | [Cancellation](../../tests/test_preview.py) |
| What if Chrome reconnects after a write but before the receipt? | [Capture](capture/report.md) | [Worker outbox](../../tests/worker.cjs) |
| Can a late reply replace a different post? | [Inspect](inspect/report.md) | [Panel and archive links](../../tests/podcast_panel.py) |
| Do edits survive new machine output? | [Evidence](evidence/report.md) | [Archive](../../tests/test_store.py) |
| What happens when Flint disconnects? | [Recovery](recovery/README.md) | [Launcher outages](../../tests/test_recovery.py) |
| What happens when the disk fills up? | [Storage](storage/README.md) | [Interrupted writes](../../tests/test_recovery.py) |
| Can a copied suggestion trigger unlimited retries? | [Proposal](proposal/README.md) | [Retry and deletion](../../tests/test_proposal.py) |
| Can a late live result overwrite a reset demo? | [Trial](trial/report.md) | [Reset during a claim](../../tests/test_store.py) |

The [editorial TLA+ specification](editorial/Editorial.tla) checks how two versioned sources contribute to a question and how changes affect an edited outline. It assumes the relationship between the sources is known. See [the TLC command and limits](../../VERIFICATION.md#model-checks).

## Ask Flint snapshots

An investigation freezes the scope, matching sources and versions when you press Proceed. It has one 60-second deadline. A new post cannot restart the investigation. A change of scope cancels it. Deleting a source invalidates work that depends on it. If you explicitly saved an answer earlier, the answer stays in history with a missing-source warning.

- [Current investigation](snapshot/mocks/index.html) · [Model](snapshot/snapshot.qnt) · [Report](snapshot/report.md) · [Graph](snapshot/full.svg) · [Implementation tests](../../tests/test_investigation.py) · [Deadline test](../../tests/deadline.cjs)
- [Saved answers](saved/README.md) · [Report](saved/report.md) · [Dashboard tests](../../tests/dashboard.py)

The model uses two sources, two versions of one source, a later arrival, two scopes and four clock ticks. A bookmark represents mutable eligibility. Time must advance independently of generation. A sleeping browser can repaint only when resumed, and deletion notifications can take time to reach another tab.

### Why keep the old designs?

The [original design](ask/report.md) fails three rules. It can cite a deleted source, read outside the selected scope or return an answer outside that scope. The [walkthrough](index.html) shows those failures and the alternatives we tried. The models for [manual retry](retry/report.md), [automatic refresh](refresh/report.md) and [bounded refresh](bounded/report.md) are historical comparisons. They use earlier UI labels. The original, manual retry and automatic refresh configurations each repeat the same rules so that each model can run independently. The bounded variant adds deadline checks.

Even the first snapshot design retained a deleted ID after a tool failure. The [four-step trace](snapshot/initial/report.md) and [diagram](snapshot/initial/snapshot.svg) show how. The current model clears that ID. The runtime drops unsuccessful requests and releases their read transaction.

## Recheck

Use [Flow Promises](https://github.com/bkase/plugins/blob/6f35f6ae6b3581c499bdfcae080932b4ffa7e281/pstack/skills/flow-promises/SKILL.md) with Quint 0.33.0, Node 22.21.1, Java 21, TLC 2.19 (tla2tools 1.7.4) and Python 3. Set SKILLS to the plugin checkout’s pstack/skills directory and TLA2TOOLS to the local tla2tools.jar. Put quint, node and java on PATH. First use may fetch Apalache and Pele. From the project root run

```sh
python3 docs/flows/check.py
python3 docs/flows/check_proposal_negative.py
python3 docs/flows/check_continuity_negative.py
python3 docs/flows/check_negative.py
python3 docs/flows/recognition/check_negative.py
```

[check.py](check.py) runs 17 Quint models. It requires the three specific failures in the original Ask model and a clean result for each other model. The remaining commands inject faults into disposable copies. Run them sequentially. The separate editorial TLA+ check uses [these instructions](../../VERIFICATION.md#model-checks).

Each Quint directory contains the state machine (`.qnt`), rules for TLC (`.cfg`), display labels (`view.mts`) and a report. The checker regenerates diagrams and reports in place. Use a disposable checkout to keep your working tree clean. The Mermaid source and SVG are two forms of the same chart. For large graphs, [merge.mjs](merge.mjs) groups transitions for display after verification. A diagram can show many fewer nodes than TLC explored.
