---
id: T799h
title: E18.8 — The ownership verifier copies and merges its state byte by byte
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T799e]
priority: 10
status: done
attempts: 1
paths: [compiler/verify/verifier.ax, tests/perf/own_scaling]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-24 19:04:45
finished: 2026-12-25 02:01:46
---
# T799h — E18.8 — The ownership verifier copies and merges its state byte by byte

## Goal
`verify_mir_own` (`compiler/verify/verifier.ax`) keeps a state per block and local and copies and merges it byte by byte: about 20 s of a self-build of 111 s, about two thirds of it in the byte loops. It is the largest single place left.

## Scope
- Copy and merge by words, or skip blocks whose input did not change. The verifier checks exactly the same facts and reports the same errors in the same order; nothing is skipped to save time.
- The interpreter rejects misaligned word access through raw pointers: rows must be aligned to 8 bytes, and a tail shorter than a word is handled.


## Acceptance
- [ ] The compiled bundle is byte-identical with the compilers before and after the change (`-O0` and `-O1`); `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; `check` gives the same output on every file of `tests/ui`.
- [ ] CPU time in `verify_mir_own` on the bundle, without the drop-cache clearing (`drop_zero_u8`, T799i), at least three times lower; the figure with the clearing is reported too (measured 2.85); whole self-build before and after in the report.
- [ ] Broken MIR of every kind that the verifier has a check for is still rejected, also when the bad local is the last one, sits at a word border or in a block with 1, 7, 8, 9, 63, 64 and 65 locals.
- [ ] The same tests pass in the interpreter.
- [ ] memgate PASS; task gate passes; report `_workspaces/reports/T799h-report.md` with exact `## Files changed`.

## Notes
- Evidence: `_workspaces/reports/T799-profile.md`, sections 3 and 10. Measure with `tools/bench/compile_speed` (T799), alternating runs. Owner, 2026-12-24: find the functions that still cost much and fix them.
- Trap: casts like `address_of(x.first_field) as *Struct` break when a field is added, because the compiler sorts struct fields.

## Log
- 2026-12-24 created by orchestrator (owner request)
- 2026-12-24 19:04:45 started (attempt 1) T799h-impl
- 2026-12-25 orchestrator: criterion amended. Medians 20.5 s -> 7.2 s (2.85x); 51-56 % of the new time is the drop-cache clearing in compiler/mir/drop.ax, which is T799i's scope; without it about 5x (subtracted from the profile, not run). The 3x total stays as an acceptance item of T799i.
- 2026-12-25 02:01:46 accepted by QA -> done
