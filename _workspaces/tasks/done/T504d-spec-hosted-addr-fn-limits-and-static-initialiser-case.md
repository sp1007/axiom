---
id: T504d
title: Spec — hosted native limits of `@addr(<expr>) fn` (foreign callers, `static`/`const` initialiser) with ADR and retiring task
phase: P13-low-level-systems-unsafe-frees
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T504a]
priority: 153
status: done
attempts: 1
paths: [spec/decisions]
locks: [spec/SPEC-50-unsafe-ub-ffi.md]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0034-oracle-independence.md]
covers: [REQ-OWNER-008]
started: 2026-12-05 13:22:48
finished: 2026-12-05 13:42:44
---
# T504d — normative text for the hosted limits of placed functions

## Goal
T504a-QA follow-up 2 / T505-QA F-2. SPEC-50 AXS-UNS-023(c) and AXS-UNS-025 rule 2 promise `fn_addr(isr) == A` and a callable `isr`
but say nothing about two behaviours of the hosted native mechanism (T504, T504a), both of which differ from the oracle:

1. A function placed inside the image's own memory is reachable only by calls made from Axiom code (the indirect call is
   redirected to the real entry). A foreign caller (C code, a callback table in a DLL) that receives a pointer equal to such a
   placed address jumps to unmapped or data memory.
2. A placed function used as a value in a `static`/`const` initialiser keeps the real code address natively and the placed address
   in the oracle. Probe: `static TBL: unsafe fn() -> i32 = h;` with `@addr(HOOK_BASE + 0x40) unsafe fn h`: interp
   `(TBL as usize) == fn_addr(h)` is 1, native is 0 (same for the literal T504 form on HEAD).

## Scope
- Write ADR `spec/decisions/ADR-NNNN-<slug>.md` (reserve the number with `taskctl.py adr-next`) deciding, for item 2, either "fix: relocate
  the initialiser through the placed address at start-up" (then file the fix task and an xfail test naming it) or "document as a
  bootstrap limit" with a retiring task; item 1 is documented as a limit of the hosted mechanism (freestanding images pin the
  function at the VMA, so it does not apply there).
- Apply it in SPEC-50 AXS-UNS-023(c) and AXS-UNS-025 rule 2 (new rule IDs, never renumbered) and in the diagnostics/INV table if a
  rule gains an invariant.

## Acceptance
- [ ] ADR with Context / Options / Decision / Consequences / Sources and a Vietnamese `## Tóm tắt`.
- [ ] SPEC-50 states both limits with rule IDs; every follow-up task the ADR requires exists on the board (`taskctl.py validate`, `reqcov.py --strict`).

## Out of scope
- Compiler changes.

## Notes
- Source: `_workspaces/reports/T504a-qa.md` follow-up 2, `_workspaces/reports/T505-qa.md` F-2. T501c also locks SPEC-50; run them sequentially.

## Log
- 2026-12-03 created by axiom-qa (T505 gate)
- 2026-12-05 13:22:48 started (attempt 1) t504d-impl
- 2026-12-05 13:42:44 accepted by QA -> done
