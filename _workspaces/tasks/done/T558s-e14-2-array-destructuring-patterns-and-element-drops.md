---
id: T558s
title: E14.2 — Array destructuring patterns (`let [x, y] = a`) with per-element move and drop
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558l]
priority: 14
status: done
attempts: 1
paths: [compiler/syntax, compiler/hir, compiler/resolve, compiler/types, compiler/mir/builder.ax, compiler/mir/drop.ax, compiler/mir/async_lower.ax, compiler/own, tests/run/array_pattern, tests/ui/array_pattern, tests/ui/array_move, compiler/mir/lower/patterns.ax, compiler/mir/lower/control.ax, compiler/mir/lower/places.ax, compiler/fmt/printer/mod.ax, compiler/fmt/verify/mod.ax, tests/windows-only.list]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-10-ownership.md, spec/SPEC-12-drop.md]
covers: [REQ-OWNER-014]
timeout_min: 300
started: 2026-12-30 06:42:11
finished: 2026-12-30 07:26:04
---
# T558s — E14.2 — Array destructuring patterns (`let [x, y] = a`) with per-element move and drop

## Goal
Programmers can take a fixed-size array apart by value with array patterns (`let [x, y] = a`, `let [first, ..] = a`, `let [.., last] = a`, `let [a, _, c] = arr`, `match arr { [0, x] => ... }`), moving each bound element out while dropping every unmatched or wildcard element exactly once — including across `.await` points and `--panic unwind`. Once array patterns work, the `AX_MOVE_OUT_OF_PLACE` diagnostic help for indexed array moves (T558l) also suggests taking the array apart (`let [x, y] = a`).

## Scope
- **Syntax & HIR (SPEC-02 AXS-GRM-097a):** add `PAT_ARRAY` / `HIR_PAT_ARRAY` for `[p1, p2, ...]`, `[]`, and at most one `..` rest wildcard (`[a, ..]`, `[.., b]`, `[a, .., b]`, `[..]`) in `let`, `let ... else`, `if let`, `while let`, `for`, and `match` arms. Reject more than one `..` in one array pattern with a parse error.
- **Resolve & Typeck / Exhaustiveness:** resolve bindings (detecting duplicate bindings and inconsistent or-pattern bindings); type-check against fixed-size `[N]T` (exact length when no `..`; prefix + suffix <= `N` when `..` is present; type mismatch on non-array or wrong length); integrate fixed-size array patterns into exhaustiveness and irrefutability checking (`let [x, y] = a` is irrefutable when subpatterns are irrefutable).
- **MIR builder, Ownership, Drop, Async lowering:** lower array destructuring so each element matched by a binding/subpattern is moved (or copied for `Copy` elements) out, the array as a whole is consumed, and every element matched by `_` or `..` (or unused on a taken path) is dropped exactly once. Keep `compiler/own`, `compiler/mir/drop.ax`, and `compiler/mir/async_lower.ax` consistent across ordinary functions, `async fn`, generators, closures, and `--panic unwind`.
- **Diagnostic help update:** update the `AX_MOVE_OUT_OF_PLACE` help for indexed array element moves (T558l) to include taking the array apart (`let [x, y] = a`) alongside `view(...)` and `.clone()`, and update `tests/ui/array_move` accordingly.

## Acceptance
- [ ] `tests/run/array_pattern`: drop counts are exactly one per element for elements taken by an array pattern: first, middle and last; several; with `_` and `..`; on one path only; in a loop; arrays in structs, tuples and nested arrays; `Box` elements; before, between and after awaits; a cancelled future; `--panic unwind`; `match` / `if let` / `let ... else` / `for` with array patterns. Interpreter and native, `-O0` and `-O1`.
- [ ] `tests/ui/array_pattern`: length mismatch (`[a, b]` on `[3]i32`, `[a, b, c]` on `[2]i32`), duplicate `..` (`[.., ..]`), non-array scrutinee, refutable array pattern in `let`, non-exhaustive `match` on array patterns, duplicate binding in pattern.
- [ ] `tests/ui/array_move`: updated to verify the `AX_MOVE_OUT_OF_PLACE` help mentions `let [x, y] = a` (or equivalent destructuring form) alongside `view(...)` and `.clone()`.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, memgate PASS, full task gate passes; report `_workspaces/reports/T558s-report.md` with exact `## Files changed`.

## Out of scope
- Dynamic slice patterns on `[T]` / `view<[T]>` (with runtime length checks, REQ-PAT-232) and binding subslice rests (`[first, rest @ ..]`).
- `bootstrap/axiom0/`, `docs/`.

## Notes
- Split out of T558l (2026-12-26 unblock-T558l): T558l closes the safe-code double-drop/leak bug immediately by forbidding indexed element moves (`AX_MOVE_OUT_OF_PLACE`), while this task adds the array-destructuring syntax and per-element drop tracking across the pipeline.
- axiom0 does not parse array patterns; do not use array patterns in `compiler/` or std modules compiled by axiom0.

## Log
- 2026-12-26 created by architect (unblock-T558l): split array destructuring patterns (`let [x, y] = a`) and their drop-count acceptance out of T558l
- 2026-12-30 06:42:11 started (attempt 1) T558s-impl

- 2026-12-30 architect unblock: paths extended with MIR pattern lowering, fmt printer/verify, windows-only list per impl BLOCKED.
- 2026-12-30 07:26:04 accepted by QA -> done
