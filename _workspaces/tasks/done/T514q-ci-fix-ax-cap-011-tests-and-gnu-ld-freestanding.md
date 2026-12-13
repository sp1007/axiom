---
id: T514q
title: CI P0 fix — update 5 existing tests violating AXS-CAP-011 and skip freestanding tests in gnu_ld_run_oracle.py
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T514h]
priority: 0
status: done
attempts: 1
paths: [tests/conformance/p12/e12_3_simd_vectors/tensor_and_matrix_views.ax, tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax, tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax, tests/run/opt_bce/qa_round1_soundness_regressions.ax, tests/run/opt_bce/opt_bce_oracle.py, tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax, tests/link/dll/gnu_ld_run_oracle.py]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, spec/SPEC-26-win32-lib-abi.md]
covers: [REQ-CAP-034, REQ-CAP-035, REQ-CAP-015, REQ-CAP-146, REQ-CAP-026]
started: 2026-12-14 01:35:09
finished: 2026-12-14 02:14:59
---
# T514q — CI P0 fix: AXS-CAP-011 test updates & GNU `ld` freestanding filter

## Goal
Turn GitHub Actions hosted CI (`python tools/ci_hosted.py`) and local `opt_bce_engine.test` / `e15_3_loops_bce_oracle.test` / `gnu_ld_run.test` green after `T514d`/`T514h` enforced `SPEC-11 AXS-CAP-010/011` (no direct owner read/write while an overlapping `view`/`mut_view` is live). All 5 failing `.ax` test sites are genuinely illegal under `AXS-CAP-011` (not compiler false positives), and `tests/link/dll/gnu_ld_run_oracle.py` lacks a filter for `--profile freestanding` `@entry _start()` tests under `tests/run/`.

## Scope
Fix only the test files and oracle scripts listed in `paths:` (no compiler or stdlib edits), preserving every existing assertion, stdout checksum, and optimizer/conformance coverage:

1. **`tests/conformance/p12/e12_3_simd_vectors/tensor_and_matrix_views.ax`** (`AX_CAP_CONFLICT_READ` at line 77):
   - `mv` holds `mut_view(mbuf)` and remains live through lines 79-80 (`mv.init_strided(...)`), so reading `mbuf[0]` at line 77 conflicts with `mv`.
   - Move `assert(mbuf[0] == 99)` to immediately after line 80 (after `mv`'s last use; `init_strided` returns `false` without mutating `mbuf`). Optionally also assert `mv.get([0usize, 0usize]) == 99` at line 77.

2. **`tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax`** (`AX_CAP_CONFLICT_MUT` at line 85):
   - `txmv = mut_view(bank.tx_byte)` remains live through line 87 (`txmv.as_mut_ptr()`), so direct `bank.tx_byte.val = 0x42u8;` at line 85 conflicts with `txmv`.
   - Verify `txmv.write(0x41u8)` via `unsafe { assert(*(txmv.as_mut_ptr() as *const u8) == 0x41u8); }` before `txmv`'s last use, then perform `bank.tx_byte.val = 0x42u8;` and verify `unsafe { assert(*(mut_view(bank.tx_byte).as_mut_ptr() as *const u8) == 0x42u8); }`.

3. **`tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax`** (`AX_CAP_CONFLICT_READ` at line 83):
   - `tup = (cx, || { cx = 77i64; })` holds `mut_view(cx)` inside its closure element and remains live across line 83 (`print_int(cx)`) because `tup.0` is read again in the final check at line 135.
   - Copy `let tup0 = tup.0;` immediately after `(tup.1)();` (before `print_int(cx)`) and use `tup0` at lines 81 and 135 so `tup`'s live range ends before reading `cx`. Preserve the exact `stdout:` expectation and all runtime assertions.

4. **`tests/run/opt_bce/qa_round1_soundness_regressions.ax`** (`AX_CAP_CONFLICT_MUT` at line 159), **`tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax`** (`AX_CAP_CONFLICT_MUT` at line 344), and **`tests/run/opt_bce/opt_bce_oracle.py`** (`bug_loops_agg_clobber` around line 660):
   - `bug_r2_f2_agg_clobber_loop(pick_a: bool)` and `bug_loops_agg_clobber(pick_a: bool)` hold `let mv: mut_view<Pair> = if pick_a { mut_view(a) } else { mut_view(b) };` across `a = Pair { x: 99, y: 99 };` inside the loop to test that loop optimization does not hoist `mv.x` across an aliasing aggregate clobber.
   - Replace the safe `mut_view(a)`/`mut_view(b)` with an `unsafe` raw-pointer indirection (matching `bug_loops_agg_clobber_raw` in `opt_bce_oracle.py:675-693`, using the already-declared `address_of_mut`):
     `let raw: *mut Pair = if pick_a { unsafe { address_of_mut(a) } } else { unsafe { address_of_mut(b) } };`
     `let mv: mut_view<Pair> = unsafe { mut_view(*raw) };`
     (or `let cur_x: i32 = unsafe { (*raw).x };`) so the loop still exercises the exact aggregate-clobber aliasing soundness hazard with identical return values (`AGG_CLOBBER=427`, `QA_R1_TOTAL=1253`, identical conformance checksums) without violating safe `AXS-CAP-011`.

5. **`tests/link/dll/gnu_ld_run_oracle.py`**:
   - In the `tests/run/` discovery loop (around lines 422-441), skip tests whose `t.flags` specify `--profile freestanding` (either `["--profile", "freestanding"]` or `"--profile=freestanding"`), since freestanding `@entry _start()` tests intentionally have no `main` and do not link `axiom_rt.obj`.

## Acceptance
- [ ] `python tools/ci_hosted.py --check` exits 0.
- [ ] All 4 CI-failing `.ax` tests pass cleanly in all 3 modes (`interp`, `native`, `native-O1`, `WEAK-NATIVE 0`) via `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter tensor_and_matrix_views.ax --filter mmio_wrappers_and_bitfields.ax --filter qa_adversarial_nested_and_closures.ax --filter qa_round1_soundness_regressions.ax`.
- [ ] `tests/run/opt_bce/opt_bce_engine.test` and `tests/conformance/p15/e15_3_loops_bce/e15_3_loops_bce_oracle.test` pass cleanly (`--no-cache`).
- [ ] `tests/link/dll/gnu_ld_run.test` passes cleanly (or confirm via direct run of `tests/link/dll/gnu_ld_run_oracle.py` that freestanding tests are skipped and zero `AX_CAP_CONFLICT_*` or `undefined reference to main` failures remain).
- [ ] `python tools/archcheck.py` exits 0, `python .claude/skills/axiom-tasks/scripts/harness_check.py` prints `HARNESS OK`, and `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514q` exits 0.
- [ ] Report `_workspaces/reports/T514q-report.md` lists exact `## Files changed` and test results.

## Out of scope
- Any edits to `compiler/` or `std/`.
- Relaxing `AXS-CAP-010`/`AXS-CAP-011` rules or adding entries to `_workspaces/baseline-failures.txt`.

## Log
- 2026-12-13 created by axiom-architect (urgent CI P0 triage of run 49120445882; see `_workspaces/reports/ci-triage-p0.md`)
- 2026-12-14 01:35:09 started (attempt 1) T514q-impl
- 2026-12-14 02:14:59 accepted by QA -> done
