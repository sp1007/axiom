---
id: T777
title: Fix — e18_7_static_lib_conformance oracle: `leaf_affine` shared with an `extern` import must be `@no_mangle` (T541 rule)
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T541, T773]
priority: 20
status: done
attempts: 1
paths: [tests/conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_oracle.py, _workspaces/baseline-failures.txt]
locks: []
spec: [spec/SPEC-26-windows-artifact-kinds.md, spec/SPEC-50-unsafe-ub-ffi.md, tasks/0369]
covers: [REQ-LNK-113, REQ-ABI-018]
started: 2026-12-08 22:00:58
finished: 2026-12-08 23:21:12
---
# T777 — Fix the e18_7 static-lib oracle for the T541 verbatim-symbol rule

## Why
`conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_conformance.test` fails with
`ValidationError: missing public symbol 'leaf_affine' in archive directory` on every compiler built after T541
(commit 7fbb1dc3). It fails identically with the pre-T513 compiler at HEAD 5c62f0e2 (T513-qa.md, N1), so it is not
caused by T513. It is a test-fixture regression, not a compiler bug.

Root cause (reproduced 2026-12-08 with `_workspaces/artifacts/compiler-cache/axiomc2_O1_a15b54322331d416.exe`;
`nm --print-armap multi_strip.lib` shows `leaf_affine_32 in m1_leaf_math_with_long_member_name.obj`):
the oracle compiles four modules into one `--kind lib` archive. `m3_entry_api.ax` declares
`extern "C" { fn leaf_affine(...) }` and `m1_leaf_math_with_long_member_name.ax` defines `pub fn leaf_affine`
without `@no_mangle`. Since T541 ("only `extern` imports and `@no_mangle` items own verbatim symbol names") an Axiom
function whose simple name equals an `extern` import in the same compilation is renamed to `<name>_<symbol id>`
(`mb_dedup_mono_names`, `compiler/mir/builder.ax`), so the archive directory no longer contains `leaf_affine` and the
extern in `m3` could not resolve to it. T541 fixed the sibling oracle `tests/link/lib/coff_lib_oracle.py` the same way
(added `@no_mangle`) but did not search `tests/conformance/p18`.

The compiler behaviour is the specified one (T541 rule); the oracle must state the C-visible name explicitly.

## Scope
1. In `e18_7_static_lib_oracle.py`, annotate the `pub fn leaf_affine` of `m1_leaf_math_with_long_member_name.ax`
   with `@no_mangle` (it is the definition the `extern "C"` import in `m3_entry_api.ax` binds to). Keep
   `private_leaf_bias` unannotated: the oracle's check that a private function does not leak into the archive
   directory must still hold.
2. Re-read the rest of the oracle (the `app_strip.ax` consumer, `@link("multi_strip")` externs `entry_compute` and
   `lib_renamed_triple`, the `pkg_lib_e187` package case, the `ar`/`objdump`/`nm` checks) for the same pattern
   (an Axiom `pub fn` and an `extern "C"` import of one simple name in a single compilation) and apply the same
   `@no_mangle` fix if it appears. Do not weaken any assertion and do not change any compiler source.
3. Remove the `conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_conformance.test` line from
   `_workspaces/baseline-failures.txt` in the same commit (the architect added it with this task id).
   (Add that file to `locks:` if `taskctl changes` requires it.)

## Acceptance
- [ ] `python tests/conformance/p18/e18_7_windows_artifacts/e18_7_static_lib_oracle.py <compiler> <tmp> <repo>` prints
  `E18-7-STATIC-LIB-CONFORMANCE-OK` and exits 0 with a compiler built from the task snapshot, and still does so with
  the pre-T541 compiler `build/axiomc2.exe` (the oracle edit is compiler-version independent). Pre-fix baseline to
  compare against: `ValidationError: missing public symbol 'leaf_affine' in archive directory`.
- [ ] `nm --print-armap` of the produced `multi_strip.lib` lists exactly the symbols `leaf_affine`,
  `entry_compute`, `triple_val`, `lib_renamed_triple`, `dead_alpha_entry`, `dead_beta_entry` in the archive index
  (observable output; no `_<digits>`-suffixed name) and does not list `private_leaf_bias`.
- [ ] The consumer `.exe` linked against `multi_strip.lib` still exits with the same code the oracle already expects
  (the existing assertions are unchanged and pass).
- [ ] The test id passes in the QA gate and is gone from `_workspaces/baseline-failures.txt`.
- [ ] Report `_workspaces/reports/T777-report.md` with exact `## Files changed`.

## Out of scope
- Any compiler change (T541's mangling rule is correct per SPEC-50 / T541); `docs/`; `bootstrap/axiom0/`.

## Notes
- All Axiom code in the oracle uses canonical syntax (`axiom-syntax`).
- Do not overlap T513 (`paths:` there are compiler/lir, compiler/target/x64, compiler/obj, compiler/link,
  tests/link/freestanding and three named files); this task touches none of them.

## Log
- 2026-12-08 created by axiom-architect (T513 QA finding N1; triage `_workspaces/reports/fix-e18-7-triage.md`)
- 2026-12-08 22:00:58 started (attempt 1) 
- 2026-12-08 23:21:12 accepted by QA -> done
