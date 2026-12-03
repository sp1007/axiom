---
id: T454a
title: Fix — an empty struct marked `@derive(Copy)` is moved by its first use (AX_VERIFY_USE_AFTER_MOVE)
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T454]
priority: 150
status: done
attempts: 1
paths: [tests/std/num/empty_copy_xfail.ax, tests/std/num/empty_copy.ax, tests/std/num/empty_no_copy_moved.ax]
locks: [compiler/mir/drop.ax, tests/std/num/gen_num.py, std/core/convert.ax]
spec: [spec/SPEC-03-core-semantics.md, spec/SPEC-40-integers.md, spec/decisions/ADR-0046-t423-fiber-followups-and-tracked-xfail.md]
covers: [REQ-SIMD-211]
started: 2026-12-03 12:29:40
unblocks: 1
finished: 2026-12-03 21:08:47
---
# T454a — empty `@derive(Copy)` struct is Copy

## Goal
`tests/std/num/empty_copy_xfail.ax` (written by T454) shows that a zero-field struct with `@derive(Copy)` is treated as
a move type: the second use reports `AX_VERIFY_USE_AFTER_MOVE`. A `Copy` type is never moved (SPEC-03). T454 worked
around it (`TryFromIntError` is not an empty Copy struct). The test's `// xfail: T454` names a task that is done,
which ADR-0046 D1 does not allow (found at the P11 gate T311); this task owns the repro and removes the line.

## Scope
- Root cause (attempt 1, `_workspaces/reports/T454a-report.md`): drop elaboration, not typeck/traits/own.
  `mir_type_needs_drop_cached` (`compiler/mir/drop.ax`, TY_STRUCT branch) applies the fieldless-resource rule
  ("a struct with no fields always needs drop") before any Copy check, so `drop(_1)` follows the first `copy _1`.
  Fix order in the TY_STRUCT branch: (1) user lang `impl Drop` -> needs drop; (2) `type_is_copy` -> no drop;
  (3) fieldless -> needs drop (kept for non-Copy empty structs; the drop goldens rely on it); (4) fields.
  axiom0 (frozen after T087) is not changed.
- `git mv tests/std/num/empty_copy_xfail.ax tests/std/num/empty_copy.ax` and remove the `// xfail: T454` line
  (the file is not referenced by `gen_tests.py`). The test covers `@derive(Copy)` empty struct, empty generic
  struct, and fieldless enums (one and two variants), each value read three times and passed by value.
- New `tests/std/num/empty_no_copy_moved.ax` (ui): an empty struct without `@derive(Copy)` is still moved.
- Stale comment above `TryFromIntError`: edit it in the generator `tests/std/num/gen_num.py`, then regenerate
  `std/core/convert.ax` with the generator (it is a gen_num.py output, not a harness selfhost bundle; never edit it
  by hand) and confirm `python tests/std/num/gen_num.py --check`.

## Acceptance
- [ ] `std/num/empty_copy.ax` PASS in interp, native, native-O1 with no `xfail:` line; exact `stdout:` check.
- [ ] `std/num/empty_no_copy_moved.ax` (ui): an empty struct **without** `@derive(Copy)` is still moved; the
  expected code is `AX_MOVE_USE_AFTER_MOVE` (the ownership pass rejects first, as in
  `tests/ui/array_copy/noncopy_elem_bind_twice.ax`; the verifier never runs).
- [ ] `grep -rn "xfail: T454" tests std` does not list this file. `python tests/std/num/gen_num.py --check` passes.
- [ ] Drop regressions unchanged: `run/drop`, `ui/drop`, `selfhost/drop/` groups PASS (fieldless non-Copy structs
  still drop). Selfhost groups covering `compiler/mir/drop.ax` PASS.

## Out of scope
- Generic-trait dispatch (T454b).
- Rejecting `@derive(Copy)` together with `impl Drop` (T454c).

## Resume note (attempt 2)
The patch for `compiler/mir/drop.ax` and both test files are verified in `build-snap-T454a` (431/436 PASS, 0 FAIL,
BASELINE OK; see `_workspaces/reports/T454a-report.md` "Patch, verified"). Apply that patch as-is, do the rename,
add the negative test, update the generator comment and regenerate `std/core/convert.ax`; then run the gate tests.

## Notes
- Source: `_workspaces/reports/T454-qa.md` (F2, follow-ups), `_workspaces/reports/T311-qa.md`.

## Log
- 2026-12-03 created by architect (T311 gate review; xfail naming a done task, ADR-0046 D1)
- 2026-12-03 11:10:20 started (attempt 1) T454a-impl
- 2026-12-03 12:24:13 block: fix is in compiler/mir/drop.ax (mir_type_needs_drop_cached: no-fields rule before Copy check); needs paths/locks: compiler/mir/drop.ax, tests/std/num/empty_copy.ax, tests/std/num/empty_no_copy_moved.ax (+opt gen_num.py); verified patch in report
- 2026-12-03 rescoped by architect (unblock-T454a): paths += empty_copy.ax, empty_no_copy_moved.ax; locks = compiler/mir/drop.ax, gen_num.py, std/core/convert.ax (own/solver/typeck/gen_tests.py not needed); negative test expects AX_MOVE_USE_AFTER_MOVE; follow-up T454c
- 2026-12-03 12:28:22 unblocked (cycle 1) 
- 2026-12-03 12:29:40 started (attempt 1) T454a-impl
- 2026-12-03 21:08:47 accepted by QA -> done
