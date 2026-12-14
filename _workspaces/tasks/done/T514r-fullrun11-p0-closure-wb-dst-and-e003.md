---
id: T514r
title: Fullrun-11 P0 fix — closure write-back destination precision in rv_type_has_mut_view_container (T514n) and stale pre-NLL test e003.ax (T514o)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514n, T514o]
priority: 0
status: done
attempts: 1
paths: [compiler/own/init.ax, tests/conformance/stress/e003.ax, tests/ui/cap_store_via_mut_view, tests/run/cap_store_via_mut_view]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md]
covers: [REQ-CAP-049, REQ-CAP-026, REQ-CAP-042, REQ-CAP-040]
started: 2026-12-14 08:28:21
finished: 2026-12-14 09:22:33
---
# T514r — Fullrun-11 P0 fix: closure write-back destination precision & stale `e003.ax`

## Goal
Resolve both root-cause regressions (3 failing test IDs) found by periodic Tier-1 sweep `fullrun-11` (`_workspaces/reports/fullrun-11.md`, triaged in `_workspaces/reports/fullrun-11-triage.md`):

1. **Compiler regression (`T514n`, `compiler/own/init.ax`)** breaking `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (all 3 legs: `interp`, `native`, `native-O1`) and cascading into `tests/link/dll/gnu_ld_run.test` (1/1361 failures):
   - In `disjoint_struct_fields_and_slices.ax` lines 58–76, `let mut s_lo = ms0[0..2]; let mut s_hi = ms0[2..4];` (and `sp_lo`/`sp_hi`) are captured by two 0-argument closures `|| -> i32 { ... }` passed to `par_join(left, right)`. Because `s_lo`/`s_hi` are `let mut` locals of type `mut_view<[i32]>`, each closure captures `mut_view<mut_view<[i32]>>`.
   - `rv_type_has_mut_view_container` (`compiler/own/init.ax:1764–1776`) classifies every `TY_CLOSURE` whose captured environment contains a `mut_view<C>` as a write-back destination (`CAP_PLACE_WB_DST`), ignoring the closure's call signature.
   - `own_mark_returned_view_calls` therefore marks both `left` and `right` as `CAP_PLACE_WB_DST | CAP_PLACE_WB_SRC`. `cap_fast_apply_writeback` writes `right`'s capability (`s_hi`, higher local index) into `left`'s captured `s_lo` (lower local index), triggering `cap_store_outlives(s_lo, s_hi)` -> spurious `AX_CAP_OUTLIVES_OWNER` at lines 62 and 73.
   - Because Axiom closures are opaque environments (a callee can only interact with a closure by invoking it with arguments matching `param_types` and inspecting `ret_type`), a closure passed to a call cannot receive a write-back from another argument unless it can either accept a view-containing argument or return a `mut_view<C>` container.

2. **Stale pre-NLL test (`tests/conformance/stress/e003.ax`, exposed by `T514o`)**:
   - `e003.ax` (written in `T052` before `SPEC-11 AXS-CAP-009` last-use liveness) declares `let b = Buffer { x: 1 };` (missing `mut`), creates `let v = view(b);`, ends `v`'s live range at `read(v);` (line 8), and expects `//~ ERROR AX_CAP_CONFLICT_MUT` on `mutate(mut_view(b));` (line 9).
   - Under `AXS-CAP-009` (enforced by `T514o`), `v` is dead after line 8, so there is legitimately no `AX_CAP_CONFLICT_MUT` at line 9; compilation then reaches `verify_mir_cap`, which rejects `mut_view(b)` on immutable `let b` with `AX_VERIFY_TYPE_MISMATCH: mutable borrow of immutable local in MIR`.

## Scope
1. **`compiler/own/init.ax` (`rv_type_has_mut_view_container`)**:
   - In the `k == TY_CLOSURE` branch (`compiler/own/init.ax:1764–1776`), first check whether any captured field contains a `mut_view<C>` (existing capture loop). If none does, return `false`.
   - If a captured field does contain a `mut_view<C>`, return `true` **only if** the closure's signature can transfer a view into that captured container:
     - At least one entry in `(*ty).param_types` (`0..(*ty).param_count`) contains a view under `rv_type_has_view_ext(thir, pty_v, false, true, depth + 1)` OR has kind `TY_PARAM` (conservative for unmonomorphized generic bodies); **OR**
     - `(*ty).ret_type.v` satisfies `rv_type_has_mut_view_container(thir, ret_v, depth + 1)` OR has kind `TY_PARAM` (covers 0-arg closures such as `|| -> mut_view<Holder> { mut_view(h) }` whose returned `mut_view<C>` could receive a store from a higher-order callee).
   - Do **not** alter `rv_type_has_view_ext` for `TY_CLOSURE`: closures capturing views must remain `CAP_PLACE_WB_SRC` so storing a closure into a container (e.g., `vec_push(mut_view(v), f)`) still roots the closure's captured owners in `v`.
   - Keep ADR-0059 A4 (`SPEC-11 AXS-CAP-010`) fully sound for all direct `mut_view<C>` arguments, closure callees taking view arguments, higher-order calls passing view-accepting or `mut_view<C>`-returning closures, and `Vec<Closure>` pushes.

2. **`tests/conformance/stress/e003.ax`**:
   - Change `let b = Buffer { x: 1 };` to `let mut b = Buffer { x: 1 };` so `mut_view(b)` is well-formed on a mutable local.
   - Move `read(v);` **after** `mutate(mut_view(b)); //~ ERROR AX_CAP_CONFLICT_MUT` so `v` is genuinely live across `mut_view(b)` under `SPEC-11 AXS-CAP-009` and triggers `AX_CAP_CONFLICT_MUT` as intended.

3. **Regression tests**:
   - In `tests/ui/cap_store_via_mut_view/`:
     - Add a negative test where a closure capturing `mut_view(h)` with a view parameter (`|x: view<u32>| { h.v = x }`) is passed to a higher-order function `apply(f, view(y))` with shorter-lived `y` → must still report `AX_CAP_OUTLIVES_OWNER`.
     - Add a negative test where a 0-arg closure capturing `mut_view(h)` returning `mut_view<Holder>` (`|| -> mut_view<Holder> { mut_view(h) }`) is passed to `apply_ret(f, view(y))` with shorter-lived `y` → must still report `AX_CAP_OUTLIVES_OWNER`.
   - In `tests/run/cap_store_via_mut_view/`:
     - Add a positive run test (or verify alongside `disjoint_struct_fields_and_slices.ax`) exercising two 0-arg closures capturing disjoint `let mut` `mut_view<[i32]>` sub-slices passed to a higher-order join function, with exact `stdout:`.

## Acceptance
- [ ] `python tools/build_axiomc.py --out build --stage 3` reaches `FIXED-POINT (O1) OK` and `STAGE0-GUARD OK`.
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v conformance/stress/e003.ax` passes (`TOTAL 1 PASS 1 FAIL 0`).
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` passes in all 3 modes (`interp`, `native`, `native-O1`, `WEAK-NATIVE 0`).
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v link/dll/gnu_ld_run.test` passes cleanly (0 failures across all cross-linked tests, including `concurrency/disjoint/disjoint_struct_fields_and_slices.ax`).
- [ ] `tests/ui/cap_store_via_mut_view/`, `tests/run/cap_store_via_mut_view/`, `tests/ui/cap*`, `tests/run/cap*`, `tests/conformance/stress/`, and `--smoke` pass with 0 failures (`WEAK-NATIVE 0` on new/touched run tests).
- [ ] `python tools/archcheck.py` exits 0, `python .claude/skills/axiom-tasks/scripts/harness_check.py` prints `HARNESS OK`, and `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514r` exits 0.
- [ ] Report `_workspaces/reports/T514r-report.md` lists exact `## Files changed` and test results.

## Out of scope
- Any changes to `compiler/own/cap.ax`, `compiler/verify/`, or `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax`.
- Relaxing ADR-0059 A4 (`SPEC-11 AXS-CAP-010`) or `AXS-CAP-009` liveness semantics.
- Touching `perf/build_scaling/build_scaling.test` (already confirmed transient under `-j 2` load and PASS standalone).

## Log
- 2026-12-14 created by axiom-architect (P0 triage of `fullrun-11`; see `_workspaces/reports/fullrun-11-triage.md`)
- 2026-12-14 08:28:21 started (attempt 1) T514r-impl
- 2026-12-14 09:22:33 accepted by QA -> done
