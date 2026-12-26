---
id: T558u
title: E14.2 — CI fix: restore `AX_CAP_OUTLIVES_OWNER` on `ho_closure_ret_mut_view_outlives` (T558n) and update `ui/linux_target` for T651j
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558n, T651j]
priority: 10
status: done
attempts: 1
paths: [compiler/own/init.ax, compiler/own/cap.ax, tests/ui/linux_target/linux_target.py, tests/ui/cap_store_via_mut_view]
spec: [spec/SPEC-11-capability.md, spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-014, REQ-OWNER-015]
started: 2026-12-27 05:12:15
finished: 2026-12-27 05:47:11
---
# T558u — CI fix: `AX_CAP_OUTLIVES_OWNER` regression (T558n) + `ui/linux_target` update (T651j)

## Goal
Restore Windows CI (`Hosted test subset`) to **0 FAIL** (`CI GREEN`):
1. Commit `2aec0dac` (`T558n`) introduced a regression on 2 existing UI tests in `tests/ui/cap_store_via_mut_view/`:
   - `ho_closure_ret_mut_view_outlives.ax`: missing `ERROR AX_CAP_OUTLIVES_OWNER` at line 22
   - `qa_t514r_ho_closure_tuple_mut_view_ret_outlives.ax`: missing `ERROR AX_CAP_OUTLIVES_OWNER` at line 23
   Find the exact cause in `compiler/own/cap.ax` (introduced by `2aec0dac`) and fix it without reintroducing any
   fixed-depth cutoff from T558n.
2. Commit `9c05e2a3` (`T651j`) implemented `std.thread`, `futex_*`, and `@thread_local` on `x86_64-linux` and removed
   them from the `AXS-ELFS-058` rejection list, so `tests/ui/linux_target/linux_target.py` now fails on the old
   `thread_*` / `thread_local_static` refusal entries. Remove only the entries that `T651j` legitimately enabled
   (`thread_local_static`, `thread_intrinsic`, `thread_through_std`, `thread_in_static_table`,
   `thread_std_in_static_table`, `thread_in_repeat`), keeping all remaining `AXS-ELFS-058` rejections (`fiber`, `aio`,
   `@link`, `extern "C"`, `@at`, `--panic unwind`, etc.) intact.

## Acceptance
- [ ] `ui/cap_store_via_mut_view`: all tests PASS (`0 FAIL`, including `ho_closure_ret_mut_view_outlives.ax` and
      `qa_t514r_ho_closure_tuple_mut_view_ret_outlives.ax`).
- [ ] `ui/checker_limits` and `run/checker_limits`: all 22 tests still PASS (no T558n regression).
- [ ] `ui/linux_target/linux_target.test`: PASS (`LINUX-TARGET PASS`).
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `archcheck` clean, task gate passes; report
      `_workspaces/reports/T558u-report.md` with exact `## Files changed`.

## Out of scope
- Linux CI `windows-only.list` updates (separate task). `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-27 created by orchestrator from CI run 52010658676 (`2aec0dac`) Windows failures
- 2026-12-27 05:12:15 started (attempt 1) T558u-impl
- 2026-12-27 05:47:11 accepted by QA -> done
