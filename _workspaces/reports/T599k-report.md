# T599k — A type that grows through an associated type hangs when another generic function stands between

## Cause of the missing limit (measured)

Reproduced with the pre-fix compiler (snapshot T678 `axiomc`, `check`, Linux):

- direct `count<Cons<Cons<Nil>>>()`: `AX_TYPE_INSTANTIATION_DEPTH` in 0.10 s;
- `outer<X: List>() { count<X>() }` with `outer<Cons<Cons<Nil>>>()`: still running at the 15 s
  timeout (also at 60 s in the review); the two-function form the same;
- a shrinking list of 126 levels through the same `outer` checks in 0.03 s, so depth is not
  the cost.

Two things together hid the growth:

1. `inst_depth` judged an associated-type projection only for a direct recursion
   (`caller == callee`, same parameter) whose impl a root (concrete) call selected itself.
   Through `outer`, the root call selects `outer`'s parameter, never `count`'s, so no growing
   edge was added and `check` reported nothing.
2. The growth then instantiated without end in MIR lowering: sampling the hung process
   (ptrace, 60 samples) put it in `mir_drain_mono_worklist` → `mb_build_control_or_call_expr`
   → `mb_static_trait_call_target` / `mb_mono_find_or_create` / `type_contains_param`.
   `mb_mono_find_or_create` (`compiler/mir/lower/mono.ax`, outside this task's paths) is a
   second implementation of instance creation without the depth check that
   `mono_find_or_create_inst` (`compiler/traits/mono.ax`) has, so the 128 limit was never
   consulted on that path; each new instance also lengthens the item/instance lists the next
   one scans, which is why it looks like a hang rather than a slow refusal (RSS grew only
   15 MB → 24 MB in 8 s while spinning).

Fixing (2) in the MIR path is outside `paths:`; the fix here closes (1), so the program is
refused at `check` like the direct form. The estimate in `inst_depth` was not widened: a step
is still reported only when it is certain.

## Fix

`compiler/types/check/inst_depth.ax`:

- A call argument that is exactly the caller's parameter (`count<X>()`) is marked an identity
  edge: the concrete type, and the impl it selects, pass through unchanged.
- An associated-type projection in a call argument (`ping<L.Tail>()`) is recorded as a
  candidate instead of being judged in the pass (which only saw direct recursion).
- After both passes, candidates are judged with the whole graph known. A candidate is a step
  from the caller's parameter to the callee's: a concrete head `H` reaching the caller (from a
  root call, through identity calls, or landed there by an earlier step) selects the impl for
  `H`; the step lands on a known head (the associated type's head, or the argument's head when
  the projection sits inside it) and certainly grows or not (`id_assoc_step_grows`, unchanged).
  Steps are computed to a fixed point, so a type that grows once into a growing type
  (`Grow` → `Cons<Cons<T>>` → …) is followed.
- A growing step is added to the graph (weight 1) only when the same (parameter, head) is
  reached again through identity calls and such steps, so the growth provably repeats. A cycle
  that changes the head and does not come back, a shrinking step, and an impl nobody reaches
  are not reported — the four `assoc_*_ok` programs, `assoc_type_recursion_ok`, and a new
  shrinking two-function program still pass.

## Tests

- `tests/ui/compiler_ends/assoc_growing_indirect_err.ax` (new): the task's program, error at
  the recursive call in `count`.
- `tests/ui/compiler_ends/assoc_growing_mutual_err.ax` (new): `count` → `ping<L.Tail>()`,
  `ping<X>() { count<X>() }`, error at the `ping` call.
- `tests/run/checker_limits/assoc_mutual_ok.ax` (new): the same two-function shape with a
  shrinking `Tail = T` runs and prints 3.

No old test was changed; no golden, baseline, threshold, or `tests/windows-only.list` change.

## Verification (snapshot `build-snap-T599k`, Linux, `-j2`)

- `python3 tools/build_axiomc.py --root . --out build --stage 3`: FIXED-POINT (O1) OK,
  sha256 `451f757d85a8b5fc…` (seed A, stage 2, stage 3 identical). The new analysis runs on
  the compiler itself in that build without refusing it.
- Before/after on the task's programs (`check`): direct 0.10 s error → 0.01 s; `outer`
  >15 s hang → 0.02 s `AX_TYPE_INSTANTIATION_DEPTH`; two-function >15 s hang → 0.01 s, same
  error. Also checked by hand: both functions stepping through `Tail`, and grow-once-then-grow
  through `outer`, both end in 0.01 s with the same error.
- `python3 tools/axtest.py -j2 --no-cache ui/compiler_ends run/checker_limits`:
  TOTAL 48 PASS 48 FAIL 0 SKIP 0, WEAK-NATIVE 0. This includes `assoc_growing_err`, the two
  new ui tests, `assoc_{zip,wrap,indirect,once}_ok`, `assoc_type_recursion_ok`, and the new
  `assoc_mutual_ok`.
- `python3 tools/axtest.py -j2 --smoke`: TOTAL 57 PASS 52 FAIL 0 SKIP 5 (windows-only skips,
  not PASS).
- `python3 tools/archcheck.py`: 526 files scanned, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T599k`: AXIOM0-PARSE OK.

Not verified: the Windows leg (CI decides); full taskgate/memgate (QA runs them in the clean
snapshot). Known remaining hole, outside this task's paths: `mb_mono_find_or_create` still has
no depth check, so a growth this analysis cannot prove certain (for example a concrete head
reaching the recursive parameter through a non-identity argument such as `count<Cons<X>>()`
from a generic caller) can still instantiate without end in MIR lowering instead of ending
with the depth message.

## Files changed

- compiler/types/check/inst_depth.ax
- tests/ui/compiler_ends/assoc_growing_indirect_err.ax
- tests/ui/compiler_ends/assoc_growing_mutual_err.ax
- tests/run/checker_limits/assoc_mutual_ok.ax
- _workspaces/reports/T599k-report.md

STATUS: COMPLETE round=0
