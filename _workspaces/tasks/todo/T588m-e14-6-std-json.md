---
id: T588m
title: E14.6 — `std.json`: read, change and write JSON
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588k]
priority: 27
status: todo
attempts: 0
paths: [std/json, examples/json_fmt, tests/run/json, tests/examples]
spec: [spec/requirements/OWNER.md]
covers: [REQ-OWNER-014, REQ-OWNER-017]
---
# T588m — E14.6 — `std.json`: read, change and write JSON

## Goal
`examples/grep`, `examples/json_fmt` and `examples/wc` have 1176 lines. Each carries its own copy of the same helpers (`read_stdin`, `put_str_bytes`, `put_uint`, `write_buf_stdout`, `write_buf_stderr`, `byte_at`, `str_eq`, `str_from_string_ptr`), some with `unsafe`. Every console program would copy them again. The target is `_workspaces/reports/ergonomics/grep_wanted.ax`.

## Scope
- `json.parse(text) -> Result<Json, JsonError>` with line and column of the error; `v["name"]`, `v[0]`, `as_i64`, `as_str`, `is_null`; building a value; `to_string()`, `to_pretty(indent)`. Order of keys and the text of numbers are kept, so formatting a file changes only its white space.
- `@derive(Json)` for structs and enums, if the derive mechanism allows it without work in the compiler; otherwise open a task.
- Input from outside is not trusted: a depth limit, invalid UTF-8, lone surrogates, duplicate keys (documented), numbers out of range. No panic on any input.
- Rewrite `examples/json_fmt` with it.

## Acceptance
- [ ] `examples/json_fmt` has at most 50 lines, without `unsafe`.
- [ ] `tests/run/json` (interp, native, native-O1, exact stdout): valid and invalid documents of each kind in RFC 8259; 10,000 random documents compared with the `json` module of Python; 10,000 damaged ones without a panic.
- [ ] Speed of parsing and writing in MB/s, in the report.
- [ ] `tests/examples/*.test` pass with unchanged expected output and exit codes: the behaviour of the three programs stays as it is.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `std/`, `examples/`; report `_workspaces/reports/T588m-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created at the request of the owner (formatting a line of text takes too much code in the examples)
