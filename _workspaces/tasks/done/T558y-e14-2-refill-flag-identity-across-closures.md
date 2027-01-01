---
id: T558y
title: E14.2 — Closures that refill members of one variable share or split their drop flags
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558x]
priority: 0
status: done
attempts: 1
paths: [compiler/mir/drop.ax, compiler/own/unsafe.ax, tests/run/closure_refill]
spec: [spec/SPEC-54-panic-unwinding.md]
covers: []
started: 2027-01-01 01:06:51
finished: 2027-01-01 03:28:37
---
# T558y — E14.2 — Closures that refill members of one variable share or split their drop flags

## Goal
Every place that closures refill has exactly one drop flag in the owner, whichever closures name it, and different places never
share one. T558x gives one flag per place inside **one** closure, but the identity of a flag depends on how many places that
closure refills.

## Context
Programs in `_workspaces/reports/T558y/`, run with `--panic unwind` on a compiler built from `b49c26d5`. Each `step` prints the
argument it drops. Columns: expected, native (`-O0` = `-O1`), interpreter.

| program | expected | native | interpreter |
|---|---|---|---|
| `ok_a_b` (**no panic**) | `d1 d20 d2 d21` | `d1 d20 d2` (leak) | the same leak |
| `one_a_one_b` | `d1 d20 d2` | `d1 d20` (leak) | the same leak |
| `ok_a_two` (no panic) | `d1 d2 d20 d3 d21` | right | stops with a panic after `d1 d20` |
| `ok_two_a` (no panic) | `d1 d20 d2 d3 d21` | right | stops with a panic after `d1 d20` |
| `mix_one_then_two` | `d1 d2 d20 d3` | right | `d1 d20` |
| `mix_one_then_two_v`, `a_two_panic` | `d1 d2 d20` | right | `d1 d20` |
| `mix_two_then_one`, `two_a_panic` | `d1 d20 d2 d21` | right | `d1 d20` |
| `mix_two_then_one_other` | `d1 d20 d21 d2` | `d1 d20` (leak) | `d1 d20` |
| `ab_panic_a2` | `d1 d20 d2 d21` | `AX_VERIFY_MISSING_DROP` | the same |
| `mix_whole_then_one` | `d1 d20 d7 d8` | `AX_VERIFY_MISSING_DROP` | the same |
| `mix_one_then_whole` | `d1 d2 d20` | `AX_VERIFY_MISSING_DROP` | the same |

Causes, from reading `refill_flag_sym` and `drop_suffix_place`:
1. A closure with one place uses `owner | top bit`, whatever the place is. Two closures that refill `h.v` and `h.other`
   therefore share one flag for two places. A closure with two places uses hashed symbols, so `h.v` has two flags.
2. The hash has 15 bits and a collision is looked for inside one closure only, not between closures of one owner.
3. Owner and hash are packed in one `u32`: several places of a variable whose symbol is 65536 or more are refused, so a program
   that compiles in a small package stops compiling in a big one. `drop_flag_owner` also reads a plain flag of such an owner as
   a hashed one.

## Design to use
Do not pack. Keep a table next to the type interner: one entry per (owner symbol, projection chain), flag symbol = top bit | entry
index. Both passes ask the table: the same place gives the same flag in every closure, different places give different flags, no
hash, no limit on the symbol. Overlapping places (whole variable in one closure, a member in another) need one rule for the
owner; if they stay refused, refuse with the ordinary ownership error that names both closures, never with a verifier error.

## Acceptance
- [ ] All programs above give the expected output in the interpreter, `-O0` and `-O1`; they become tests in
      `tests/run/closure_refill/`, as do those of T558x. The two whole-and-member programs may be refused with the ordinary error.
- [ ] A matrix written from a hand model: two and three closures over one variable, each refilling 1 to 3 members in every
      combination, a panic at each refill and none at all; the same with `Vec` members.
- [ ] A package with more than 65536 symbols accepts a closure that refills two members (own generator in the test).
- [ ] `axiom0 build` of the compiler bundle passes before accept.
- [ ] Report `_workspaces/reports/T558y-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of Claude
- 2027-01-01 01:06:51 started (attempt 1) T558y-impl
- 2027-01-01 03:28:37 accepted by QA -> done
