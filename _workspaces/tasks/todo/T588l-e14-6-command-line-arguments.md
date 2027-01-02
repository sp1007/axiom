---
id: T588l
title: E14.6 — `std.cli`: options and arguments of a console program
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588k]
priority: 26
status: todo
attempts: 0
paths: [std/cli, examples/grep, tests/run/cli_args, tests/examples]
spec: [spec/requirements/OWNER.md]
covers: [REQ-OWNER-014, REQ-OWNER-017]
---
# T588l — E14.6 — `std.cli`: options and arguments of a console program

## Goal
`examples/grep`, `examples/json_fmt` and `examples/wc` have 1176 lines. Each carries its own copy of the same helpers (`read_stdin`, `put_str_bytes`, `put_uint`, `write_buf_stdout`, `write_buf_stderr`, `byte_at`, `str_eq`, `str_from_string_ptr`), some with `unsafe`. Every console program would copy them again. The target is `_workspaces/reports/ergonomics/grep_wanted.ax`.

## Scope
- `Cli.new(name, about)`, `flag("-i", "--ignore-case", help)`, `value(...)` with a type and a default, `required`, `rest`, subcommands, `finish()`. `-inc` as three flags, `--name=value`, `--name value`, `--`, `-` as a name. The exact shape is free; choose the one with the least to remember.
- `--help` is written from the calls. An unknown option names the closest known one and exits with 2. Results are plain values, no lookup by string later.
- Reads the arguments once; testable with a given list instead of the real ones.

## Acceptance
- [ ] `tests/run/cli_args` (interp, native, native-O1, exact stdout and exit code): every form above and every error.
- [ ] The argument part of `examples/grep` has at most 12 lines.
- [ ] `tests/examples/*.test` pass with unchanged expected output and exit codes: the behaviour of the three programs stays as it is.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `std/`, `examples/`; report `_workspaces/reports/T588l-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created at the request of the owner (formatting a line of text takes too much code in the examples)
