# ask

TLC reached 794 states, more than the chart budget of 500, so the chart draws only the bug paths: 7 states and 9 arrows.

## NoDeletedCitation breaks
The shortest path has 5 steps:
0. Collection
1. you open ask: Question
2. you ask: Searching
3. flint reads maya: Original examined
4. another tab deletes maya: Original examined
5. the reply arrives: Deleted source shown

## ScopeAtRead breaks
The shortest path has 5 steps:
0. Collection
1. you open ask: Question
2. you widen scope: Question
3. you ask: Searching
4. you narrow scope: Question
5. flint reads leo: Out-of-scope read

## ScopeAtAnswer breaks
The shortest path has 5 steps:
0. Collection
1. you open ask: Question
2. you ask: Searching
3. flint reads maya: Original examined
4. another tab unbookmarks maya: Original examined
5. the reply arrives: Unsaved source shown

## Rules that hold
HonestCoverage, NoDeadlock
