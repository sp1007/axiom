---
id: T558z
title: E14.2 — A closure that refills one member around an inner closure refilling another aborts on panic
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558y]
priority: 0
status: done
attempts: 1
paths: [compiler/own/unsafe.ax, compiler/mir/drop.ax, tests/run/closure_refill]
spec: [spec/SPEC-54-panic-unwinding.md]
covers: []
started: 2027-01-01 05:24:15
finished: 2027-01-01 09:54:20
---
# T558z — E14.2 — A closure that refills one member around an inner closure refilling another aborts on panic

## Goal
With `--panic unwind`, a panic in a refill unwinds and drops every live value once, whichever closure, outer or inner, refills.

## Context
Found in the review of T558y (`04af93b8`). Flat closures are right: 480 random programs in three modes agree with the model.

```
let mut f = || -> i32 { h.a = step(h.a, 1);               // panics
   { let mut i = || -> i32 { h.b = step(h.b, 99); 0 }
     let _ = i(); }
   0 }
```
ends with `panic in a destructor during unwinding`: live values are not dropped and `catch_unwind` does not catch. Programs in
`_workspaces/reports/T558z/` (`outer_panics.ax`, `outer_panics_vec.ax`; right: `inner_panics_ok.ax`). 67 of 920 random nested
programs stop like this; none drops twice or loses a drop on another path. The same program was refused before T558o.

Likely cause (from reading, not proved): `capture_propagate_flag` for the inner closure lowers the mode of the outer capture to
`CAP_MUT_VIEW`. The outer closure is then no candidate for its own refill and gets no flag for `h.a`; in its body `h.a` is a hole
without a flag, and the T590 check stops the process.

## Acceptance
- [ ] The three programs unwind in interp, -O0 and -O1: `outer_panics.ax` prints `d1 d20`, exit code 101 after `panic: boom`.
- [ ] `python _workspaces/reports/T558z/refill_fuzz.py <axiomc.exe> <work dir> 8 plain,if,nest` reports 0 wrong.
- [ ] Nested cases join `tests/run/closure_refill/xclos_matrix_oracle.py`.
- [ ] The comments of T558y state that the table is shared by nested closures, if the key of the outer parameter differs.
- [ ] Report `_workspaces/reports/T558z-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 05:24:15 started (attempt 1) T558z-impl
- 2027-01-01 09:54:20 accepted by QA -> done
