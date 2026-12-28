# snapshot

TLC reached 4,012 states, more than the chart budget of 500, so the chart draws only the bug paths: 4 states and 4 arrows.

## NoDeletedCitation breaks
The shortest path has 4 steps:
0. Collection
1. open: Question
2. proceed: Investigating
3. tool fails: Explanation and next step
4. delete: Explanation and next step

## Rules that hold
SnapshotScope, HonestCoverage, NoRestart, OriginalDeadline, ClearOutcome, NoDeadlock, InvestigationEnds
