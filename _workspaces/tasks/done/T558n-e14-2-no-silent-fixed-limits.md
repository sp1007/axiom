---
id: T558n
title: E14.2 — No silent fixed limits in the safety checks: long functions and deep types are checked completely
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558i, T558m]
priority: 10
status: done
attempts: 1
paths: [compiler/own, compiler/types, compiler/traits, compiler/mir, compiler/lir, compiler/interp_opt/session.ax, tests/ui/checker_limits, tests/run/checker_limits]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-11-capability.md, spec/SPEC-12-drop.md, spec/SPEC-32-threads-sync.md, spec/SPEC-62-generators.md]
covers: [REQ-OWNER-014]
timeout_min: 300
started: 2026-12-26 22:01:51
finished: 2026-12-27 04:22:53
---
# T558n — E14.2 — No silent fixed limits in the safety checks: long functions and deep types are checked completely

## Goal
A check never gives up in silence. Many checks collect into an array of fixed size, or stop at a fixed depth, and then answer "all right". Reproduced 2026-12-25 (small program refused, the same program with more of it accepted):

| Program | Limit | Result |
|---|---|---|
| a value that is not `Send`, inside 40 nested structs, captured by `spawn` (`send40.ax`; `send2.ax` is refused) | `conc_type_satisfies_auto`: depth > 16 is `true` (`own/unsafe.ax`) | accepted: data race in safe code |
| a generator with 257 variables that holds a raw pointer over a `yield`, moved to a thread (`gen257.ax`) | 256 variables | accepted |
| a view of a local variable over the 131st `yield` (`genyield130.ax`; `genyield5.ax` is refused) | `tc_gen_live_walk_expr`: 128 yields (`types/check/exprs.ax`) | accepted |
| a value moved out of a struct nested 20 deep (`deep20.ax`) | `drop.ax`: depth 16 | four destructors never run |

By reading only, not reproduced: `own_term_successors` and `cap_term_successors` keep 16 successors of a switch (`own/init.ax`, `own/cap.ax`; matches become chains of two-way switches today, so 24 arms and 20 awaits are checked correctly, but a pass
that makes a real jump table opens the hole), `gen_collect_live_state_types` 64 types, `spawn_move_*` 64 names, `rounds < 64` in the provenance fixed point (`own/init.ax`), depth 16 in the holder search of `own/cap.ax`,
32 type arguments (`own`, `traits/solver.ax`, `types/derive_check.ax`), 32 / 64 / 128 / 256 entries in `types/check/calls.ax`, `types/check/exprs.ax`, `mir/builder.ax` (or-patterns: 16 and 32 bindings; `needs drop`: 64 types), `interp_opt/session.ax` (32, 64).

## Scope
- Find the whole class: fixed arrays filled under `if n < K`, loops with `&& n < K`, and `depth > K` with a default answer, in the directories of `paths:`. Start:
  `grep -nE "&& .* < (8|15|16|31|32|63|64|127|128|255|256)|if .* < (32|64|128|256) \{|depth(_v)? (>|>=) [0-9]+"`. The report lists each place: cannot be reached (why), harmless (why), or fixed.
- Fix: grow the storage (arena list, bit set) or walk without a second list. For recursion over types use a visited set; a recursive type through `Box` or a pointer must still end. Where a bound must stay, the answer is the safe one (refuse, "needs drop",
  "not Send") with a diagnostic that names the limit, never silence.
- No fixed limit may make a correct program fail that a person could write.
- Keep speed and memory: these functions are hot (T799). One shared helper instead of twenty hand-written lists.

## Acceptance
- [ ] `tests/ui/checker_limits`: the first three rows with exact code and place; `tests/run/checker_limits`: the fourth with exact drop order (interp, native, native-O1). All fail today.
- [ ] For each other place that can be reached, a test just above its old limit. Big sources are made by a small generator script in the test directory, not written by hand.
- [ ] After the change the grep of the Scope gives only places that are listed in the report with a reason.
- [ ] No program of `std/`, `examples/`, `compiler/` and `tests/` that is right today is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, memgate PASS, CPU time of the self-build at most 2 % higher; the task gate passes; report `_workspaces/reports/T558n-report.md` with exact `## Files changed`.

## Out of scope
- More than 64 captures of a closure (T558i). `compiler/resolve`, `compiler/driver`, `compiler/target`, `compiler/interp`: list what the same grep finds there, with a judgement, as follow-ups. `docs/`, `bootstrap/axiom0/`.

## Notes
- Programs: `_workspaces/parked/arch-findings-1225/`. If the list is longer than one sitting: first `own`, `traits` and the four rows, then report the rest for a split.

## Log
- 2026-12-25 created by architect (arch-findings-1225; the switch and generator limits were found by T558i, the others while searching for the class)
- 2026-12-26 22:01:51 started (attempt 1) T558n-impl
- 2026-12-27 04:22:53 accepted by QA -> done
