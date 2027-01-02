---
id: T599b
title: E14.6 — `Str` is not indexable; the coercion to `view<[u8]>` works for locals and literals
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528b, T558b, T559a]
priority: 19
status: done
attempts: 1
paths: [compiler/types/check, compiler/mir/builder.ax, std/text/chars, tests/ui/str_index, tests/run/str_bytes, tests/std/text_chars, compiler/interp/exec]
spec: [spec/SPEC-03-core-semantics.md, spec/SPEC-41-floating-point.md]
covers: []
started: 2027-01-01 20:40:44
finished: 2027-01-02 01:48:48
---
# T599b — E14.6 — `Str` is not indexable; the coercion to `view<[u8]>` works for locals and literals

## Goal
`s[i]` and `s[lo..hi]` on a `Str` are rejected by the type checker (SPEC-03 AXS-SEM-042). Today `check` and the type checker accept them and the MIR verifier reports an internal mismatch:
```
fn main() -> i32 { let t = "ab"
 t[1] as i32 }                    // AX_VERIFY_TYPE_MISMATCH: index projection on non-indexable type
```
Reproduced 2026-12-23 (T528a snapshot), also for `t[1..3]` and for `let raw = *s` with `s: view<Str>`. `std.text.chars.get_str_byte` has this form, so decoding a `Str` with that module does not compile (checked with a call of `decode_str_char_at`).

The replacement does not work either: the coercion `Str` to `view<[u8]>` (SPEC-04 AXS-EXT-035) passes the type checker, but for a local or a literal the verifier rejects the MIR. `let b: view<[u8]> = t`,
`let b: view<[u8]> = "ab"`, `g(t)` and `g("ab")` give `AX_VERIFY_TYPE_MISMATCH` or `AX_VERIFY_CALL_SIGNATURE`; only `let b: view<[u8]> = *s` with `s: view<Str>` works.

## Scope
- MIR for the coercion `Str` to `view<[u8]>` in every coercion position (`let` with a type, argument, return, field), from a place or a value. The result keeps the same root as the `*s` form.
- `AX_TYPE_CANNOT_INDEX` at the base expression, with help `let bytes: view<[u8]> = s`. Remove the `Str` cases of the index code in `compiler/types/check/exprs.ax`.
- `std/text/chars/chars.ax`: read bytes through a `view<[u8]>`.
- Search `std/` and `tests/` for other `Str` indexing.

## Acceptance
- [ ] `tests/ui/str_index`: index and range, on `Str`, on `*s` and on a `Str` field.
- [ ] `tests/run/str_bytes` (interp, native, native-O1): bytes of `"Xin chào"` through the view, exact values; the view is made from a literal, a local, a field and `*s`, by `let`, by argument and by return.
- [ ] `tests/std/text_chars` (the same modes): the functions of the real module `std.text.chars` decode ASCII, two-, three- and four-byte characters and report invalid bytes. (`tests/std/collections/qa_chars.ax`
      tests a copy of the code, not the module.)
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T599b`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T599b-report.md` with exact `## Files changed`.

## Notes
- axiom0 accepts `t[1]` and panics at run time; it is frozen. Text slicing with UTF-8 boundary checks is library work of E21.2 (T904, T905).

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (T559a follow-ups)
- 2027-01-01 20:40:44 started (attempt 1) T599b-impl

- 2027-01-02 architect: paths extended per BLOCKED.
- 2027-01-02 01:48:48 accepted by QA -> done
