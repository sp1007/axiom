---
id: T504e
title: Gate tooling — affected_map rows select the placed-fn, FFI/DLL and E13.1 conformance groups for compiler/lir, mir, types, backend and interp
phase: P13-low-level-systems-unsafe-frees
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T504a, T505]
priority: 153
status: done
attempts: 1
paths: [tools/affected_map.txt]
spec: [spec/SPEC-50-unsafe-ub-ffi.md]
covers: [REQ-OWNER-008]
started: 2026-12-05 13:43:09
finished: 2026-12-05 13:51:18
---
# T504e — affected-map coverage of the unsafe / address / FFI groups

## Goal
T504a-QA follow-up 3 (rows for `compiler/lir`) plus T505-QA F-3. `tools/affected_map.txt` maps `compiler/lir` only to
`tests/lir tests/mc tests/run/native tests/selfhost/lir`, although placed-fn lowering lives in `compiler/lir/builder.ax` and is exercised
by `tests/run/unsafe`, `tests/run/ffi`, `tests/link/dll` and `tests/link/gnu_ld_t504`; the T504a gate found them only through manual
scope. The E13.1 conformance suite `tests/conformance/p13/e13_1_unsafe_ffi_addr` (T505) is mapped from no compiler module, so a
change to `compiler/types`, `compiler/mir`, `compiler/interp`, `compiler/lir` or `compiler/backend` does not select it.

## Scope
- `compiler/lir`, `compiler/backend`: add `tests/run/unsafe tests/run/ffi tests/link/dll tests/link/gnu_ld_t504
  tests/conformance/p13/e13_1_unsafe_ffi_addr`.
- `compiler/types`, `compiler/mir`: add `tests/run/unsafe tests/ui/unsafe tests/conformance/p13/e13_1_unsafe_ffi_addr`.
- `compiler/interp`: add `tests/conformance/p13/e13_1_unsafe_ffi_addr` (`tests/run/unsafe` is already there).
- Only targets tracked at HEAD (non-existent ones are MAP-NOTE and skipped); keep rows short, one line each.

## Acceptance
- [ ] `python tools/axtest_affected.py --check-map` exits 0.
- [ ] A change set containing only `compiler/lir/builder.ax` selects the five groups above (show the `--affected` listing).

## Out of scope
- Changing `tools/axtest_affected.py` rules.

## Notes
- Source: `_workspaces/reports/T504a-qa.md` follow-up 3, `_workspaces/reports/T505-qa.md` F-3.

## Log
- 2026-12-03 created by axiom-qa (T505 gate)
- 2026-12-05 13:43:09 started (attempt 1) t504e-impl
- 2026-12-05 13:51:18 accepted by QA -> done
