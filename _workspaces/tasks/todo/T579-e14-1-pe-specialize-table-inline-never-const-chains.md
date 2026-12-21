---
id: T579
title: E14.1 — Partial evaluator uses compiler.types.specialize, honours @inline(never), follows const chains, compacts dead blocks
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T553, T578, T558]
priority: 177
status: todo
attempts: 0
paths: [compiler/opt/mod.ax, compiler/types/specialize.ax, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/opt/gen_opt_tests.py, tests/mir/specialize, tests/run/specialize]
locks: [compiler/driver/pipeline.ax, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py]
spec: [spec/SPEC-60-comptime-2-0.md, spec/SPEC-04-core-extensibility.md, spec/decisions/ADR-0062-if-comptime-surface.md, tasks/0346, tasks/0514]
covers: []
---
# T579 — E14.1 — Partial evaluator uses compiler.types.specialize, honours @inline(never), follows const chains, compacts dead blocks

## Goal
Close the production gaps T553 left in the MIR partial evaluator: `compiler.types.specialize` becomes part of the shipped
compiler (it is currently an unused library), `@inline(never)` stops specialisation, constants flowing through
`local = copy const_local` chains are recognised, and blocks left unreachable by folding are removed.

## Scope
- Route the specialiser's decisions through `compiler.types.specialize`: canonical key (callee, type args, sorted comptime
  args, target features), `SpecTable` dedup and the per-function / total budgets replace the ad-hoc counters in
  `compiler/opt/mod.ax` + the call-site hook in `compiler/driver/pipeline.ax` (single hook, minimal diff). Behaviour and
  outputs of the existing `tests/mir/specialize` and `tests/run/specialize` suites stay unchanged; `--emit=specialize`
  additionally prints the key hash (`key=<hex16>`) per specialised candidate.
- `@inline(never)`: the specialiser reads the callee's HIR fn-item attribute list (same source as
  `compiler/opt/inline`, T613: `INLINE_ATTR_NEVER`) and logs `kept attr`; `@inline(always)` / `@inline` keep their current
  meaning (no extra effect). No new HIR/MIR field (ADR-0062 D4).
- Constant detection: follow `local = copy const_local` chains (single-definition chains, same barriers as
  `opt_pe_const_propagate`), so `let m = 2u32; f(x, m)` specialises.
- Compact the `unreachable` stub blocks that folding leaves behind (renumber targets, keep unwind edges and cleanup
  blocks valid; the MIR verifier must accept the result).
- Add `compiler.types.specialize` (and what it imports) to the module lists of `gen_backend_tests.py`, `gen_opt_tests.py`,
  and (locked, shared with T578) `gen_driver_tests.py` and `gen_interp_opt_tests.py`; generator inputs only, never
  generated bundles.

## Acceptance
- [ ] `tests/mir/specialize`: new golden for `@inline(never)` callee (`kept attr`, call remains) and for the const-chain
  case (`specialised`), plus a structural golden showing no `unreachable` stub remains in the specialised dump.
- [ ] `tests/run/specialize`: exact-stdout differential tests (interp, native, native-O1) for the two cases above and a
  trap-preservation case through a chain-detected constant; `0 WEAK-NATIVE`.
- [ ] Existing T553 tests (goldens, `specialize_cache_engine`) still pass without edits other than the added `key=` field
  expectations; mutation proof: removing the budget check in `SpecTable` makes the budget test fail.
- [ ] Self-host fixed point (`build_axiomc.py --stage 3 --opt both`) and `selfhost/backend|opt|driver|interp_opt`
  bundles that now include `specialize` pass.
- [ ] Full test suite passes in the snapshot; report `_workspaces/reports/T579-report.md` with exact `## Files changed`.

## Out of scope
- Clone-based (symbol-per-instance) specialisation, closure-environment specialisation, generic callees (all allowed
  by SPEC-60 as "may"; not scheduled).
- `if comptime` surface (T580, T581); the comptime cache (T578).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14. Follow-ups 2, 4, 5 of `_workspaces/reports/T553-qa.md`; decisions in ADR-0062 D4.
- `locks:` files are not snapshotted: move `compiler/driver/pipeline.ax` and the two shared generator files into `paths:`
  before `start` if the edit is more than a hook line (the PE hook helpers `pipe_pe_*` live in `pipeline.ax`, or in
  `compiler/driver/stages/` once T499m has split it).
- Canonical syntax (`axiom-syntax`): `=` binding, `.` paths.

## Log
- 2026-12-17 created by architect (T553 follow-up, ADR-0062)
- 2026-12-22 architect (unblock-T558 cycle 2, ADR-0066): depends += T558, whose uncommitted edits are in files this task also owns or locks
