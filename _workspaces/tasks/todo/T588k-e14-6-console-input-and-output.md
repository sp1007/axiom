---
id: T588k
title: E14.6 — Console programs: read text, go through lines, print rows
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588e, T588f, T588g, T588h]
priority: 25
status: todo
attempts: 0
paths: [std/io, std/fs, std/env, std/text, examples, tests/run/console_io, tests/examples]
spec: [spec/requirements/OWNER.md]
covers: [REQ-OWNER-014, REQ-OWNER-017]
---
# T588k — E14.6 — Console programs: read text, go through lines, print rows

## Goal
`examples/grep`, `examples/json_fmt` and `examples/wc` have 1176 lines. Each carries its own copy of the same helpers (`read_stdin`, `put_str_bytes`, `put_uint`, `write_buf_stdout`, `write_buf_stderr`, `byte_at`, `str_eq`, `str_from_string_ptr`), some with `unsafe`. Every console program would copy them again. The target is `_workspaces/reports/ergonomics/grep_wanted.ax`.

## Scope
- Input: `io.read_line()`, `io.read_stdin_text()`, `fs.read_text(path)`, `fs.write_text(path, s)`; `text.lines()` (handles `\r\n`, lends each line, copies nothing); `env.args()` gives strings that compare with `==`. Bytes that are not UTF-8 have a documented way (`read_bytes`).
- Output: the formatted literal of T588g with width, alignment and precision (`{n:>8}`, `{name:<20}`, `{x:.2}`) is the only way to build a line; no second format language. If its implementation tasks are not done yet, this task waits for them (add them to `depends`).
- `Table`: rows of values, columns as wide as their content, right-aligned numbers; width counted in characters as shown, so Vietnamese text lines up. Colour (`text.red()`, `bold()`) is off when the output is not a console or `NO_COLOR` is set.
- `println` in a loop is fast: output is buffered when it is not a console and written at the end of the program, also on `return` from `main`, `exit` and panic; `stderr` is not reordered before earlier `stdout` on a console.
- Rewrite `examples/wc` and `examples/grep` with it, without `unsafe`.

## Acceptance
- [ ] `examples/wc` has at most 70 lines and `examples/grep` at most 80, both without `unsafe`, and no helper that another example also has.
- [ ] `tests/run/console_io` (interp, native, native-O1, exact stdout): empty input, no newline at the end, `\r\n`, a line of 1 MB, Vietnamese text in a `Table`, a closed output pipe.
- [ ] `grep` over a file of 100 MB and `println` of 1,000,000 lines into a file are not slower than the present examples; numbers in the report.
- [ ] `tests/examples/*.test` pass with unchanged expected output and exit codes: the behaviour of the three programs stays as it is.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `std/`, `examples/`; report `_workspaces/reports/T588k-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created at the request of the owner (formatting a line of text takes too much code in the examples)
