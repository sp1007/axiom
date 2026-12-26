---
id: T558t
title: E14.2 — Auto-include compiler.types.layout and compiler.types.check.reflect in bundles containing compiler.own.{cap,init,unsafe}
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558i, T558q]
priority: 0
status: done
attempts: 1
paths: [tests/selfhost/bundle_common.py, tests/selfhost/bundle_common_selftest.py, tests/selfhost/bundle_common_selftest.test]
spec: [spec/decisions/ADR-0054-external-review-remediation.md, spec/decisions/ADR-0042-architect-inbox-1-baseline-admissions-and-followups.md]
covers: [REQ-OWNER-014]
started: 2026-12-26 14:16:49
finished: 2026-12-26 16:22:27
---
# T558t — E14.2 — Auto-include `compiler.types.layout` and `compiler.types.check.reflect` in bundles containing `compiler.own.{cap,init,unsafe}`

## Goal
Restore green GitHub Actions CI (`tools/ci_hosted.py`) on `main`. `T558q` (`0980b038`) and `T558i` (`2e413504`) added `use compiler.types.check.reflect.rfl_buf_new` (and sibling `rfl_buf_*` helpers) to `compiler/own/{cap,init,unsafe}.ax`. Every single-file probe bundle assembled via `tests/selfhost/bundle_common.py:assemble_compiler_modules` that includes `compiler.own.cap`, `compiler.own.init`, or `compiler.own.unsafe` (`unsafe_ck`) without `compiler.types.typeck` (including `tests/selfhost/opt/gen_opt_tests.py:CORE_MODULES`, which powers all 14 red CI probe tests, and `tests/selfhost/verify/gen_verify_tests.py:CORE_MODULES`) now fails to compile with `error[AX_NAME_UNRESOLVED]: rfl_buf_new()`.

## Scope
- In `tests/selfhost/bundle_common.py`, right after `_expand_split_submodules(names, files)` inside `assemble_compiler_modules(...)`, auto-include `compiler.types.layout` and `compiler.types.check.reflect` (in that topological order, right before the first `compiler.own.{cap,init,unsafe,unsafe_ck}` module) whenever:
  1. the normalized module list contains any of `compiler.own.cap`, `compiler.own.init`, `compiler.own.unsafe_ck`, and
  2. the respective dependency (`compiler.types.layout` or `compiler.types.check.reflect`) is not already present in the normalized module list.
- Keep `find_duplicate_modules` running BEFORE auto-expansion so explicit duplicates still fail loudly with `ValueError` (T443 contract), and never emit duplicates when a bundle already includes `compiler.types.typeck` (expanded to `compiler.types.check.*`) or explicitly lists `compiler.types.layout` / `compiler.types.check.reflect` (e.g. `tests/selfhost/interp/gen_interp_tests.py`).
- Add a focused unit check in `tests/selfhost/bundle_common_selftest.py` (updating `tests/selfhost/bundle_common_selftest.test` if the check count changes) verifying that assembling a minimal module list containing `compiler.own.cap` auto-includes `compiler.types.layout` and `compiler.types.check.reflect` once in order, without duplicating them when already present.

## Acceptance
- [ ] All 14 previously failing CI tests PASS with `tools/axtest.py`:
  - `opt/optir_verify_bounds/optir_verify_bounds`
  - `opt/optir_verify_bounds/qa_verify_bounds_extra`
  - `opt/optir_verify_bounds/strict_probe_lto`
  - `opt/optir_verify_bounds/strict_probe_passmgr`
  - `opt/optir_verify_bounds/strict_probe_pgo_gc`
  - `run/opt_alias/opt_alias_engine`
  - `run/opt_escape/opt_escape_engine`
  - `run/opt_loop_vec/opt_loop_vec_engine`
  - `run/opt_lto/opt_lto_engine`
  - `run/opt_passmgr/passmgr_verify_each`
  - `run/opt_pgo_gc/opt_pgo_gc_engine`
  - `run/opt_scalar/opt_scalar_engine`
  - `run/opt_slp_vec/opt_slp_vec_engine`
  - `run/perf_contract/perf_contract_engine`
- [ ] `python tools/ci_hosted.py --check` exits 0.
- [ ] `selfhost/bundle_common_selftest` and `selfhost/bundle_common_selftest_qa` PASS.
- [ ] Task gate passes; report `_workspaces/reports/T558t-report.md` with exact `## Files changed`.

## Out of scope
- Editing any file under `compiler/`, `tests/opt/optir_verify_bounds/`, `tests/run/opt_*`, or `tests/selfhost/opt/` (owned by currently running tasks `T558l`, `T651n`, `T799d`).
- Changing the `compiler.own.*` -> `compiler.types.check.reflect` dependency itself.

## Notes
- `compiler/types/check/reflect.ax` imports `compiler.kernel.id`, `compiler.kernel.interner`, `compiler.syntax.ast`, `compiler.hir.hir`, `compiler.types.types`, and `compiler.types.layout`.
- `compiler/types/layout.ax` imports `std.core.host.{heap_alloc,heap_free}`, `compiler.kernel.id`, and `compiler.types.types`.
- All 14 failing tests assemble bundles via `tests/selfhost/bundle_common.py:assemble_compiler_modules(got.CORE_MODULES + ...)`, which already contains `compiler.kernel.id`, `compiler.kernel.interner`, `compiler.syntax.ast`, `compiler.hir.hir`, and `compiler.types.types`, and lacks only `compiler.types.layout` and `compiler.types.check.reflect`.
- `paths:` has zero overlap with currently running `T558l`, `T651n`, and `T799d`, so this priority-0 task can start immediately.

## Log
- 2026-12-26 created by axiom-architect (CI triage of GitHub Actions runs 51896870763 / 51905231751; report `_workspaces/reports/ci-triage-1226.md`)
- 2026-12-26 14:16:49 started (attempt 1) T558t-impl
- 2026-12-26 16:22:27 accepted by QA -> done
