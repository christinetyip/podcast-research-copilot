# The same post across views

[Walkthrough](mocks/index.html) · [TLC report](report.md) · [Quint](continuity.qnt) · [Browser test](../../../tests/continuity.py)

TLC passed four promises across 238 states and 4,403 steps.

| # | Promise | Detection and fix |
|---|---|---|
| 6 | The same public post works wherever it appears. | Pass. A synthetic source appears in Home, Following, Trending, search, a profile, a standalone view and a quote. Each real hover must send the expected ID, author and text. A single archive row must remain. Choosing the outer author in the model fails on the first hover. |
| 8 | Back and Forward restore hover without a reload. | Pass. Clear dismissal state on navigation. Back or Forward followed by movement must show a fresh cue, even when the previous page had an open panel. Test a newly rendered public card. Stale private cards stay excluded. |
| 9 | When the same post changes under the pointer the full countdown restarts against the new body. | Fixed. The earlier browser path went from hover to text edit to no timer. Restart at zero when author, permalink, publication, reply context, DOM target and pointer still match. Discard old work. A different source or replaced node cancels instead. |
| 12 | After an extension update, an existing tab either works or explains how to recover. | Fixed. An invalidated script now displays a refresh instruction on the next interaction. Reload the unpacked extension in a temporary profile, try a hover and Option + X, refresh the page, then check the new cue. |

The diagram groups histories, pages, body versions, old tabs and source targets by visible stage. Preview and Countdown show the same cue with different elapsed time. The model abstracts the two timer boundaries, assumes a verified public source and stops at handoff. A supported page can contain ambiguous or ineligible cards. See [recognition](../recognition/README.md). The browser test requires the updated script to be present before the extension is invalidated. An older copy already in a tab cannot acquire this behavior until refreshed.

[Run the checks](../README.md#capture-release-check)
