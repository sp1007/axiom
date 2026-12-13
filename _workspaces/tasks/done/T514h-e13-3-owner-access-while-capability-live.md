---
id: T514h
title: E13.3 sema fix — direct read/write of an owner while an overlapping view/mut_view is live (AXS-CAP-011)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514d]
priority: 162
status: done
attempts: 1
paths: [compiler/own, tests/ui/cap_owner_access, tests/run/cap_owner_access]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, spec/decisions/ADR-0061-two-phase-call-arg-mut-view.md, spec/decisions/ADR-0036-assignment-drop-raw-store-cap-followups.md, 0124, tasks/0486]
covers: [REQ-CAP-034, REQ-CAP-035, REQ-CAP-015, REQ-CAP-146, REQ-CAP-026]
started: 2026-12-11 10:34:18
unblocks: 1
finished: 2026-12-13 14:03:25
---
# T514h — Owner access while a capability is live

## Goal
Reading an owner while a `mut_view` into it is live, or writing it while any overlapping `view`/`mut_view` is
live, is rejected (SPEC-11 AXS-CAP-011, ADR-0059 D3). Today only `view(..)`/`mut_view(..)` (`MIR_RVALUE_REF`) are
checked against active capabilities, so `let m = mut_view(a); a = 9u32; *m = 7u32` is accepted (T514d QA Follow-up 3).

## Scope
- `compiler/own/cap.ax`: treat every direct use of a local place or a projection of it as an access — reads
  (operand copy/move-of-Copy, comparisons, switch/match scrutinee loads, by-value args) are READ; `Assign` to the
  place or a projection, compound assignment, and writes through field/index projections are WRITE. Check them
  against the active capabilities with the AXS-CAP-003 matrix and region relation (disjoint fields allowed, dynamic
  index overlap conflicts) and the AXS-CAP-009 live range (a capability is active until its last use; returned views
  use the `CAP_VK_RETURNED` live range of T514d).
  - READ vs live `mut_view` → `AX_CAP_CONFLICT_READ`; WRITE vs live `view`/`mut_view` → `AX_CAP_CONFLICT_MUT`.
  - Not owner accesses: accesses through the capability (`*m = ..`, `m.x`), raw-pointer derefs (AXS-CAP-008), the
    initialising write of the capability's own local, moves and drops (stay AXS-CAP-004 `AX_CAP_OUTLIVES_OWNER`).
  - **Two-phase activation for temporary call-argument `mut_view`s (ADR-0061):** an unnamed compiler temporary
    (`MIR_LOCAL_TEMP`) initialized by `MIR_RVALUE_REF` (`mut_view(...)`, not `CAP_VK_RETURNED`) whose sole use in the
    body is as a direct argument of a single `Call` terminator (not live after the call) is *reserved* until that call
    executes. While reserved, skip READ conflicts against it (allowing `f(mut_view(*b), b.n)` and `bump(mut_view(a), a)`
    across the 84 self-host sites); WRITEs (`AX_CAP_CONFLICT_MUT`), MOVEs/drops (`AX_CAP_OUTLIVES_OWNER`), named
    `let m = mut_view(a)` bindings, and returned-view temporaries (`CAP_VK_RETURNED`) remain rejected.
- **Moves of an owner while an overlapping capability is live** (folded in from T514g QA Follow-up 3, architect
  triage 2026-12-10). A move (by-value pass, `let n = s`, return, move into an aggregate or a closure environment)
  of an owner place, or of a projection overlapping a live capability's region, ends the owner while the capability
  lives. Today it is accepted (`let r = view(s.x); let n = consume(s); *r`). Report it as `AX_CAP_OUTLIVES_OWNER`
  (AXS-CAP-004, ADR-0059 D3 "moves and drops keep `AX_CAP_OUTLIVES_OWNER`") at the move. This also holds when the
  live capability is held by a closure value (its environment captures a view of the owner, D2) or by a closure
  result (T514g roots).
- Keep the check linear-ish: reuse the existing per-body capability table; `perf/own_scaling` must stay green.
- Existing Axiom sources: if the new check rejects any site under `compiler/` or `std/` (the self-host build or a
  std test fails with the new codes), do **not** relax the rule and do not edit those files; stop and report every
  site (file:line, code) as a blocker — the architect files fix tasks.

## Acceptance
- [ ] `tests/ui/cap_owner_access/` — the QA probe of T514d Follow-up 3, now expected-diagnostic:
  ```
  // test: ui
  fn main() -> i32 {
      let mut a = 1u32
      let m = mut_view(a)
      a = 9u32 //~ ERROR AX_CAP_CONFLICT_MUT
      *m = 7u32
      return a as i32
  }
  ```
  plus one test per SPEC-11 AXS-CAP-011 matrix row: read of the owner (`let y = a`) while `m` is live
  (`AX_CAP_CONFLICT_READ`); write of the owner while a `view` is live (`AX_CAP_CONFLICT_MUT`); compound assignment
  `a += 1u32` while `mut_view` live; write to `s.data[i]` while `mut_view(s.data[j])` is live (unknown overlap,
  `AX_CAP_CONFLICT_MUT`); read of the owner while a returned `mut_view` (`b.first()`) is live
  (`AX_CAP_CONFLICT_READ`).
- [ ] Positive ui tests (no diagnostic): `let m = mut_view(s.x); s.y = 1u32; *m = 2u32` (disjoint fields); owner read
  after the last use of `m`; owner read while only `view`s are live; owner write after a raw pointer was taken in
  `unsafe` (AXS-CAP-008); two-phase temporary call-argument reads `bump(mut_view(a), a)` and `fl_put(mut_view(*b), b.n)`
  (ADR-0061).
- [ ] Negative two-phase boundary ui tests (ADR-0061): write in a later call argument `bump(mut_view(a), { a = 9u32; 1u32 })`
  (`AX_CAP_CONFLICT_MUT`); move in a later call argument `take(mut_view(s), consume(s))` (`AX_CAP_OUTLIVES_OWNER`);
  named local `let m = mut_view(a); let y = a; bump(m, y)` (`AX_CAP_CONFLICT_READ`); returned-view temporary
  `g(first(mut_view(a)), a.x)` (`AX_CAP_CONFLICT_READ`).
- [ ] Move cases in `tests/ui/cap_owner_access/` (each `AX_CAP_OUTLIVES_OWNER` at the move):
  `let r = view(s.x); let n = consume(s); *r`; `let m = mut_view(s); let t = s; *m = ..`; a closure capturing
  `view(s)` called after `consume(s)`; the result of a closure returning a view of captured `s`, used after
  `consume(s)`. Positive: `consume(s)` after the last use of the view / closure (no diagnostic); moving a `Copy`
  field `let k = s.y` while `view(s.x)` is live (a read of a disjoint field, no diagnostic).
- [ ] `tests/run/cap_owner_access/`: programs that interleave owner writes and capability uses legally (disjoint fields,
  sequential live ranges); interp, native and native-O1 with exact `stdout:` and non-zero `exit:`.
- [ ] `tests/ui/cap`, `tests/run/cap`, `tests/ui/own`, `tests/run/own`, `tests/ui/slice`, `tests/run/slice`,
  `tests/ui/cap_return_view`, `tests/run/cap_return_view`, `perf/own_scaling`, all of `tests/std` and the selfhost
  groups `own`, `cap`, `own_mir_verify` pass; list any verdict change in the report.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK` (the self-host sources pass the new check).
- [ ] Report `_workspaces/reports/T514h-report.md` with exact `## Files changed`.

## Out of scope
- Returned-view root sets (T514f, T514g); container relocation (`AX_CAP_CONTAINER_RELOC`); new diagnostic codes.

## Notes
- The QA probe was not kept in the tree; the snippet above is the canonical repro (`_workspaces/reports/T514d-qa.md`
  §Follow-ups 3). This is not specific to returned views: it reproduces with a plain `mut_view` at HEAD.
- Shares `compiler/own/*` with T514f/T514g; the scheduler serialises them. No ordering dependency is needed.

## Log
- 2026-12-09 created by architect (triage of T514d QA follow-ups, ADR-0059 D3)
- 2026-12-10 architect: scope extended with moves of an owner while a capability is live, direct and through closures (T514g QA Follow-up 3)

## Note (2026-12-10, from T514m QA)
Assigning to `s.y` while a closure that reads `s` is still live is accepted (top level and nested); include the nested form in the tests.
- 2026-12-10 20:59:14 started (attempt 1) 
- 2026-12-10 21:45:58 requeue: restart: previous session ended (quota) (not charged: attempt refunded)
- 2026-12-10 21:46:20 started (attempt 1) T514h-impl
- 2026-12-11 00:18:52 requeue: previous session died mid-impl; continue from the files (not charged: attempt refunded)
- 2026-12-11 00:19:00 started (attempt 1) 
- 2026-12-11 01:24:27 block: self-host rejected: 84 compiler/ sites f(mut_view(*b), b.n) hit AX_CAP_CONFLICT_READ; needs architect decision (two-phase arg activation vs fix task). Partial work saved in _workspaces/patches/T514h-own.patch + T514h-tests.tar
- 2026-12-11 architect unblock (ADR-0061): adopted two-phase activation for temporary call-argument `mut_view`s (SPEC-11 AXS-CAP-011); apply saved partial work (`_workspaces/patches/T514h-own.patch` + `T514h-tests.tar`), add two-phase reservation check + positive/negative boundary tests, and re-verify self-host fixed point.
- 2026-12-11 09:01:29 unblocked (cycle 1) 
- 2026-12-11 10:34:18 started (attempt 1) T514h-impl
- 2026-12-13 14:03:25 accepted by QA -> done
