# Saved answers

The [design study](mocks/index.html) and [state diagram](saved.svg) describe one investigation and one examined source. TLC explored [70 states and 320 steps](report.md) in the revised [model](saved.qnt).

- Only an explicit save creates history.
- Saving neither creates duplicate entries nor starts another investigation.
- Success requires a confirmed write. Failed or uncertain saves offer recovery.
- Deleting or expiring an examined source preserves the saved answer and flags the missing reference, including when removal races the write.
- A late response cannot reopen a closed window.

Run `quint typecheck saved.qnt`, then `"$SKILLS/flow-promises/scripts/check" saved.qnt --view view.mts --config saved.cfg --out "$(mktemp -d)"` from this directory with the Flow Promises scripts, Quint, Java and TLA2TOOLS configured.

The finite model checks state transitions. It does not prove browser behavior, persistence, concurrent SQLite transactions or answer accuracy. Run `python3 -m unittest -q` and `uv run tests/history_bulk.py` from the project root for the implementation checks.
