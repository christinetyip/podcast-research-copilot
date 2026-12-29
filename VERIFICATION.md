# Verification notes

[Recompute the response-time medians](evaluations/README.md#information-panel-comparison) · [Run automated checks](#repeat-the-checks) · [Recheck Quint and TLA+](#model-checks)

## What the real model did

The [matched extractor experiment](evaluations/README.md) alternated the old and new paths on twelve synthetic cases. The new path made 12 generations versus 16, with median summed server time of 730 ms versus 763 ms. Both paths had failures. The new prompt produced 8/12 correct decisions on the initial blind run and 10/12 on a later pass over the same examples. There is no evidence here of a speed advantage at equal quality.

## Checking the interaction

The [browser harness](tests/hover_live.py) exercises the installed extension against intercepted synthetic pages and a temporary archive. It separates a cold shortcut, intentional hovers, cancellation and a cached revisit. The clock starts at the gesture. Panel observations come from Chromium’s accessibility tree, so they can’t establish the precise time a user sees a pixel change.

The [offline replay](docs/setup.md#no-installation) lets you follow an opening report and a correction into the same brief. It reuses recorded interpretations and runs no inference. Its 1.5-second countdown matches the live gesture and measures no inference time. For live performance testing, separate warm and cold sessions, account for work discarded on cancellation and check proposed questions against the original reports.

## Repeat the checks

On macOS with uv, Python and Node, first populate the caches. The release checker intentionally uses offline mode, isolated data and a disposable Chromium profile. It unsets the launcher.

```sh
uv run --python 3.13 --with pillow==13.0.0 python -m unittest -q
uv run --with playwright==1.56.0 playwright install chromium
```

Use the setup helper to cache the native host, then run the checks.

```sh
python3 -c 'import install; install.prepare()'
python3 tests/check_capture.py
```

For a live trial, follow [the llama.cpp setup](docs/setup.md#live-inference-with-llamacpp) and run `uv run tests/hover_live.py` in the same terminal with `FLINT_LAUNCHER` exported. Pause personal analysis first. The test visits only intercepted synthetic documents. I tested the adapter from macOS over a private tunnel to Flint 1.1 NVFP4 on an RTX 4090. The correction linked back to the original pitch, and repeating the original hover reused the saved result.

Run `python3 -B -m evaluations.compare` separately to compare the [bundled baseline](evaluations/baseline/inference.py). Use one server at a time.

| Test | What to look for |
|---|---|
| [llama.cpp adapter](tests/test_llama_cpp.py) | A local test server exercises model selection, credentials, redirects, incomplete answers and recovery after an outage. These tests run without weights. |
| [Worker](tests/worker.cjs) | Pending saves survive a reconnect. Only the inspected document can confirm a removal. |
| [Panel](tests/podcast_panel.py) | A tool link opens matching posts. A pitch link opens the brief. The same test exercises four viewport sizes in [light](docs/screenshots/podcast-panel-light.png) and [dark](docs/screenshots/podcast-panel-dark.png) themes using synthetic examples. |
| [Navigation](tests/continuity.py) | The same post appears on seven views. The tab retries an interrupted settings request. A late reply cannot override a newer pause. Refreshing after an extension update restores capture. |
| [Privacy](tests/privacy.py) | Private routes and ambiguous cards stay out of the archive. This test enables automatic capture in a disposable profile to exercise the parser on every visible card. The settings screen enables intentional saves only. |
| [Dashboard](tests/dashboard.py) | Edit the outline, remove a source and inspect the saved answer warning. Includes a 200-idea archive and widths down to 390 px. |

The [standalone replay test](tests/replay.py) runs separately. [Build the HTML and test it offline](docs/setup.md#no-installation) with a mouse, keyboard and touch.

## Storage recovery · December 28

The [storage model](docs/flows/storage/README.md) passed across 220 states and 687 transitions. Each of five deliberate regressions produced its expected counterexample. An isolated SQLite page limit reproduced a full disk at both the analysis commit and the vector write. The workers recovered without a second generation or embedding. See [recovery tests](tests/test_recovery.py). This guarantee begins at a confirmed save and assumes the disk becomes writable and processing remains available.

## Proposal recovery

The [proposal model](docs/flows/proposal/README.md) explored 60 states and 121 transitions. It checks a single retry after Flint copies a suggested question. All eight [injected failures](docs/flows/proposal/counterexamples.txt) yielded counterexamples. The model assumes a validator can classify the reply. [Worker tests](tests/test_proposal.py) exercise the implementation.

The [full recheck](docs/flows/README.md#recheck) covered 17 Quint models plus the editorial TLA+ model. The only rule violations came from the deliberately obsolete Ask model. TLC reproduced its three known failures involving a deleted citation, reading outside the selected scope and answering outside that scope. The current snapshot model passed. Historical alternatives are included for regression coverage only.

## Model checks

[Editorial.tla](docs/flows/editorial/Editorial.tla) explored 3,418 distinct states and 33,628 generated states with no invariant or temporal errors. The model represents two sources with two possible versions, a single equivalent idea, dismissal, outline edits and late results. It assumes semantic equivalence is already known. TLC cannot verify whether two reports really support the same question.

```sh
cd docs/flows/editorial
java -cp "$TLA2TOOLS" tlc2.TLC -workers 2 -metadir "$(mktemp -d)" Editorial
```

The [model index](docs/flows/README.md) pairs each behavior with a regression test. Follow the [recheck instructions](docs/flows/README.md#recheck) to run all 17 Quint models and the separate fault injections.

## Import safeguards

The isolated migration test interrupts inference, mutates the source, removes a post, rejects a version mismatch, retries failures and repeats completion. It checks manual tools, notes, saved answers, omission of old search labels and refusal to overwrite an existing destination. Production handoff counts stay outside Git. The prepared profile needs no import command at startup. For an interrupted, specifically authorized run only, use the same source, destination, prompt and catalogue with `python3 -m copilot.migrate SOURCE DESTINATION run` to continue pending rows or `retry` for rejected rows. Stop before changing prompt versions. Keep the source backup private.
