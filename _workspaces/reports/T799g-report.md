# T799g report — method calls do not walk all impls

State (10:30): third version compiling (`b_new4.log`); side-by-side debug build `dbg3.exe` runs over all tests (`cmp_all3.log`).
Next: scale measurement with old.exe/new3.exe, identity of the bundle (-O0, -O1), full build in the snapshot, taskgate, memgate.
Scratch: C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T799g (`refresh.sh` makes new.ax/dbg.ax bundles, `b1.sh NAME` compiles
one with seed.exe, `locked.sh 2500 CMD` runs under the build lock; old.ax/old.exe = HEAD 998051fc; dbg = old and new lookup compared, crash
on a difference; `cmpall.py OLD NEW ROOT PATTERN...` compares `check`).

Second version: typeck of scale_4x 19.98 s -> 2.75 s; dbg1 on tests/ui + tests/verify: 873 files, 0 differ.
typeck_scaling fails on the compiler before T799e (`scratchpad/T799/base.exe`): paths 55.95 > 12, impls 23.77 > 8.

## Files changed
- compiler/traits/mono.ax
- compiler/traits/solver.ax
- compiler/types/check/calls.ax
- compiler/types/check/items.ax
- compiler/types/check/patterns.ax
- tests/perf/typeck_growth/typeck_growth.py
- tests/perf/typeck_growth/typeck_growth.test
- tests/perf/typeck_scaling/impl_ambiguous_blanket_first_ui.ax
- tests/perf/typeck_scaling/impl_ambiguous_specific_first_ui.ax
- tests/perf/typeck_scaling/impl_choice_blanket_first_run.ax
- tests/perf/typeck_scaling/impl_choice_specific_first_run.ax
- tests/perf/typeck_scaling/same_name_run/axiom.toml
- tests/perf/typeck_scaling/same_name_run/src/a.ax
- tests/perf/typeck_scaling/same_name_run/src/b.ax
- tests/perf/typeck_scaling/same_name_run/src/main.ax
- tests/perf/typeck_scaling/same_name_ui/axiom.toml
- tests/perf/typeck_scaling/same_name_ui/src/a.ax
- tests/perf/typeck_scaling/same_name_ui/src/b.ax
- tests/perf/typeck_scaling/same_name_ui/src/main.ax
- tests/perf/typeck_scaling/typeck_scaling.py
- tests/perf/typeck_scaling/typeck_scaling.test

STATUS: BLOCKED work in progress
