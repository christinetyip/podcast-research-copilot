# Reference layout coverage

[Walkthrough](mocks/index.html) · [TLC report](report.md) · [Quint](coverage.qnt) · [Release check](../../../tests/check_capture.py)

**7. Every known layout must pass its reference inspection before a build passes the local capture check.** TLC passed across 257 states and 961 steps. Letting six successful views through produces a seven-step failure ending at Finish. The chart groups all partially covered sets as Checking, and all incomplete or failed runs as Blocked.

The seven required views are enumerated independently from the parser. [The test](../../../tests/continuity.py) moves the mouse over predetermined text in each view, waits through the full countdown, and checks panel, outgoing source and local row count. The other suites cover layout variants, private and ambiguous cases, remounts, photos, and three injected Trending regressions. Add a reference fixture and expectation for each new layout. No local test can predict future X markup. The local command exits on failure. There is no remote release pipeline or browser installation hook.

[Run the checks](../README.md#capture-release-check)
