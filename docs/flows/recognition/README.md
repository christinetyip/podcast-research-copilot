# Before a post is saved

[Four screens and chart](mocks/index.html) · [TLC report](report.md) · [Quint](recognition.qnt) · [Full size chart](recognition.svg)

## What would have caught the Trending incident?

A known public card on Trending must show the expected author's countdown on fresh pointer movement. The previous [hover check](../hover/hover.qnt) started with a target already selected. If a parser rejected every card it could pass all downstream checks.

Here the expected page and card combinations are defined separately from the detector. The [browser fixture](../../../tests/timelines.py) specifies its own URLs, markup, author, text and status ID. It moves to a predetermined element without asking Flint which cards it found. It requires a visible cue and then the right archived source. Zero detections is a failure.

## Results

TLC passed all five rules and found no deadlock across 672 reachable states and 12,780 transitions. The report refers to the inline chart limit. The [renderer](../merge.mjs) groups the full graph by visible screen only, combining page, layout, author, timer, invalidation and outgoing message variants. Steps with the same endpoints share an arrow, including self-loops. No states are removed from the check.

| Selected promise | Result | Implementation evidence |
|---|---|---|
| Moving onto eligible post text starts a countdown on every supported view. | Pass | [Timeline](../../../tests/timelines.py) exercises initial Trending, 19 navigation cases including query and trailing slash variants, and Back. |
| A repost targets the original author and a quote targets the quoted author. | Pass | [Repost](../../../tests/repost.py) and [hover](../../../tests/hover.py) check the actual source, including a quote within a repost. |
| Scrolling, switching pages or replacing a card cancels stale work. | Pass | [Scroll and remount](../../../tests/hover_scroll.py), timeline route change and a stale private card after Back. |
| Private, protected and ambiguous content never reaches preview or save. | Pass after parser fix | The timeline test observes preview and capture messages in the isolated worker. [Privacy](../../../tests/privacy.py) also checks the database. |
| Option + X on an unsupported page or unverified post explains the failure without saving. | Pass | Two separate hint assertions, no inspection panel, no new source. |

## Counterexamples and repairs

- In each of three [disposable copies of the extension](../../../tests/timeline_regressions.py), moving onto Trending text left the user on Feed. Each copy restored one failure condition independently. The route was omitted, a full-card link looked like an embedded post, or a text ID was required off the standalone page. All three triggered the missing-countdown assertion. The current extension passes the same case.
- A new synthetic quote had one permalink and two visible body candidates. Moving onto the quote started a countdown and sent a preview after the preview timer fired. The first model treated ambiguous inputs as rejected and could not detect the parser error. The parser now requires an unambiguous body, and the test checks messages before persistence. A valid nested quote still previews or saves under its own author. Duplicate visible marked bodies on ordinary cards are also rejected.
- The [TLC sensitivity checks](check_negative.py) separately inject the three countdown failures, wrong repost and quote authors, missed scroll cancellation, stale delivery, protected content, a double-body quote and silent shortcut refusal. Each run must produce the named counterexample. Compiler failures and unexpected errors fail the test.

## Scope

A gesture begins over rendered, observable text in an active opted-in foreground tab, outside editing and dismissal states. Browse represents other supported public routes. The model represents one current card and an arbitrary obsolete callback. It checks the handoff to preview or save, with timer order abstracted. The [next flow](../hover/README.md) checks persistence. Successful handoff returns to Feed in this diagram because the subsequent panel belongs to that next flow.

TLC checks the model. Chromium tests exercise the extension on synthetic X layouts in temporary profiles, with a temporary archive, network interception and no live inference. Neither check guarantees recognition of future markup, privacy signals X does not expose, or the behavior of an already-open signed-in tab.

## Repeat from the project root

Use the [Flow Promises environment](../README.md#recheck) and [browser setup](../../../VERIFICATION.md#repeat-the-checks). Run compiler jobs sequentially.

```sh
python3 docs/flows/check.py
python3 docs/flows/recognition/check_negative.py
uv run tests/timeline_regressions.py
uv run tests/repost.py
uv run tests/hover_scroll.py
uv run tests/privacy.py
uv run tests/hover.py
uv run tests/smoke.py
node tests/worker.cjs
```
