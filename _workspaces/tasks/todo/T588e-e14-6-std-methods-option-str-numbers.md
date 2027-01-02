---
id: T588e
title: E14.6 — Methods people expect on `Option`, `Result`, `str`, `String` and numbers
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588d]
priority: 21
status: todo
attempts: 0
paths: [std/core/option.ax, std/core/result.ax, std/text, std/core/num.ax, std/core/float.ax, tests/run/std_methods]
spec: [spec/SPEC-03-core-semantics.md]
covers: [REQ-OWNER-014, REQ-OWNER-017]
---
# T588e — E14.6 — Methods people expect on `Option`, `Result`, `str`, `String` and numbers

## Goal
Found by `_workspaces/reports/ergonomics/run.py` on `main` `2830f5da`: 82 everyday snippets, 29 accepted. This task is for the rows `unwrap_or`, `unwrap`, `opt_map`, `is_some`, `str_len`, `str_methods`, `string_from`, `int_tostring`, `parse_int`, `minmax_abs`, `float_sqrt`, `char_methods`, `assert`, `panic_todo`.
A row is a wish, not a rule: where the snippet only has a wrong name or path, say so and correct the snippet.

## Scope
- `Option`/`Result`: `is_some`, `is_none`, `is_ok`, `is_err`, `unwrap`, `expect`, `unwrap_or`, `map`, `and_then`, `ok_or`, `map_err`. `str`: `len`, `starts_with`, `ends_with`, `contains`, `find`, `trim`, `split`, `to_string`. `String.new`, `String.from`. Numbers: `abs`, `min`, `max`, `clamp`, `pow`, `to_string`; `str.parse`. `f32`/`f64` methods without an import. `assert`, `assert_eq`, `todo`, `unreachable`.
- Methods call what exists (`string_*`, `std.math`, `std.text.fmt`). `unwrap` on `None` panics with the place of the caller.

## Acceptance
- [ ] `tests/run/std_methods` (interp, native, native-O1, exact stdout): each method, with droppable payloads and drop counts.
- [ ] The rows above are accepted by `run.py` with the right result, or the report gives the reason for each that is not. No row accepted before is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; sources that axiom0 compiles keep the old spelling; report `_workspaces/reports/T588e-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created from the review of everyday code, at the request of the owner
