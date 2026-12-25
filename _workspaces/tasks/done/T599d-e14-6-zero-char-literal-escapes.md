---
id: T599d
title: E14.6 — The char literals `'\u{0}'` and `'\x00'` have the value 0 (silent wrong value)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T559a]
priority: 10
status: done
attempts: 1
paths: [compiler/mir/builder.ax, tests/run/char_zero]
spec: [spec/SPEC-01-lexical.md]
covers: [REQ-OWNER-014]
started: 2026-12-25 17:05:32
finished: 2026-12-25 21:56:10
---
# T599d — E14.6 — The char literals `'\u{0}'` and `'\x00'` have the value 0 (silent wrong value)

## Goal
Every spelling of the zero character has the value 0. Reproduced 2026-12-25 (interpreter and native, no message):

| Literal | Value today |
|---|---|
| `'\u{0}'`, `'\u{00}'` | 117 (`u`) |
| `'\x00'` | 120 (`x`) |
| `'\0'`, `b'\0'`, `b'\x00'`, `0x0`, `0b0` | 0 (right) |

## Cause (read in the source)
The scanner is right (`char_val` = 0). `mb_token_u128_val` (`compiler/mir/builder.ax`) takes `char_val == 0` for "not decoded" and reads the source text again with `mb_parse_char_sv`, which knows only the short escapes.

## Scope
- A `TOK_CHAR` token always uses the decoded value; remove the second decoder if nothing else needs it.
- Search the same function and its neighbours for other places where 0 means "unknown" and the text is read again (integers, bytes, floats, negated literals). Keep a second reading only where it is proven equal, and say so in the report.
- Patterns: `match c { '\u{0}' => .. }`, ranges, exhaustiveness (`compiler/types/exhaust.ax` reads `char_val` directly), const and static items, comptime.

## Acceptance
- [ ] `tests/run/char_zero` (interp, native, native-O1; exact stdout): every literal of the table as an expression, in a `const`, in a `static`, in an array, as a pattern next to `'u'` and `'x'` arms, as the start of a range pattern. The test fails today.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes; report `_workspaces/reports/T599d-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen; if it has the same fault, say so in the report and keep such literals out of `compiler/`), `docs/`.

## Notes
- Program: `_workspaces/parked/arch-findings-1225/char0.ax`.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by the check of T559a, `'\x00'` found while reproducing it)
- 2026-12-25 17:05:32 started (attempt 1) T599d-impl
- 2026-12-25 21:56:10 accepted by QA -> done
