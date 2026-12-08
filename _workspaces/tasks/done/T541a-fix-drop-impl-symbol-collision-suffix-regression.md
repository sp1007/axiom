---
id: T541a
title: Fix — user Drop impl symbols get a `_<symbol id>` suffix (`Foo$drop_1879048193`) since T541; breaks run/mangle/drop_symbols and selfhost stage1_bootstrap
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T541]
priority: 0
status: done
attempts: 1
paths: [tests/run/mangle, compiler/mir/builder.ax, _workspaces/baseline-failures.txt]
locks: [compiler/mir/builder.ax, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/SPEC-35-async-io.md]
covers: [REQ-ABI-018]
started: 2026-12-08 07:31:04
finished: 2026-12-08 12:55:22
---
# T541a — Fix: Drop impl symbols suffixed since T541

## Goal
User `Drop` impl methods are emitted again under their canonical symbol `X$drop` (and the `X$drop$N`
disambiguation for same-named types in different modules), so `run/mangle/drop_symbols.test` and
`selfhost/stage1/stage1_bootstrap.test` pass, without reopening the T541 extern-import/method
symbol clash.

## Scope
- Root cause (architect, from the T472 gate `_workspaces/reports/T472-qa.md` §6 and the code):
  T541 (7fbb1dc3) added to the dedup pass in `compiler/mir/builder.ax` (~line 17724)
  `is_impl_w = impl_syms contains w_orig.symbol` and made `has_dup = has_ext || is_impl_w || ...`.
  Every impl member is therefore renamed through `mangle_collision_name(name, mangled_sym)`. The Drop
  methods renamed by `tc_mangle_drop_impls` (`compiler/types/check/items.ax`, symbol ids
  `0x70000000 + n`) end up as `Foo$drop_1879048193`.
- Fix in `compiler/mir/builder.ax`: rename an impl member only when its simple name actually collides
  (an `extern` import of the same name, or a real duplicate count), as T541 intended; do not touch
  items whose name is already a unique mangled name (`X$drop`, `X$drop$N`). Verify the fix against the
  symbol ids produced by `tc_mangle_drop_impls`; do not edit `compiler/types` (owned by T476 while it
  runs) unless the fix is impossible there without it — then block with the reason.
- Remove the two lines this task's id carries from `_workspaces/baseline-failures.txt`.
- Add a regression test under `tests/run/mangle/` that pins `X$drop` and a method named like an
  `extern` import in the same program.

## Acceptance
- [ ] `run/mangle/drop_symbols.test` prints `DROP-SYMBOLS OK` under `axiomc2.exe`.
- [ ] `selfhost/stage1/stage1_bootstrap.test` passes in the snapshot.
- [ ] `tests/link/extern_method_name_clash/*` (T541) still pass natively.
- [ ] The new `tests/run/mangle/` regression test passes; it fails on HEAD a3258401 (recorded in the report).
- [ ] The per-task gate suite passes in `build-snap-T541a`; `archcheck.py` clean.
- [ ] Report `_workspaces/reports/T541a-report.md` with exact `## Files changed`.

## Out of scope
- Any other symbol-naming change; the T541 extern/method clash behaviour stays.

## Notes
- Priority 0: critical, runs alone. Reproduce: `python tests/run/mangle/drop_symbols_check.py <compiler> <tmp> <root>`.
- `covers:` mirrors T541 (REQ-ABI-018), whose change this repairs.
- Build and test inside `build-snap-T541a`; canonical syntax (`axiom-syntax`).

## Log
- 2026-12-08 created by architect (unblock-T473 pass): follow-up from the T472 gate, finding 1
- 2026-12-08 07:31:04 started (attempt 1) T541a-impl
- 2026-12-08 12:55:22 accepted by QA -> done
