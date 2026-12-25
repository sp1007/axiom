# T799g report — method calls do not walk all impls

State: design done, implementing. HEAD 998051fc, snapshot build-snap-T799g exists.
Design: an index of the impls (`ImplIndex`, compiler/traits/solver.ax) in the THIR arena, found in `thir.expr_methods` under `hir address | 1`
(same scheme as `mb_item_cache`). Buckets by head of the self type return a SUPERSET in item order; the old predicate decides.

## Files changed
- compiler/traits/solver.ax
- compiler/types/check/items.ax
- compiler/types/check/patterns.ax

STATUS: BLOCKED in progress
