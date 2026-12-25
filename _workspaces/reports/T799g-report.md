# T799g report — method calls do not walk all impls

State: code and tests written; first single-pass compile running. Next: compare build over all tests, identity checks, full build, gates.
Scratch: C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T799g (`refresh.sh` makes new.ax/dbg.ax bundles, `b1.sh NAME` compiles
one with seed.exe, `locked.sh 2500 CMD` runs under the build lock; old.ax = bundle of HEAD 998051fc; dbg.ax = old and new lookup compared).

Tests: impl_choice_* / impl_ambiguous_* pass with the compiler before the change (seed.exe, 8/8). typeck_scaling fails on the compiler before
T799e (`scratchpad/T799/base.exe`): paths 55.95 > 12, impls 23.77 > 8.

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
