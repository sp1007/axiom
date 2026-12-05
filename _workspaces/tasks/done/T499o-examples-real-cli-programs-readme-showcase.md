---
id: T499o
title: E12.6 — examples/ with three real CLI programs (wc, grep, json_fmt), interp + native run tests, README showcase
phase: P12-numeric-floating-point-simd
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: []
priority: 148
status: done
attempts: 1
paths: [examples, tests/examples]
locks: [README.md, tests/smoke.list, tools/affected_map.txt]
spec: [spec/decisions/ADR-0054-external-review-remediation.md, spec/ROADMAP.md]
covers: []
started: 2026-12-04 21:58:12
finished: 2026-12-05 09:23:32
---
# T499o — Real example programs (ADR-0054 D5)

## Goal
The public repo shows what Axiom programs look like and that they really run, natively, on today's compiler.

## Scope
1. `examples/wc/main.ax` — counts lines, words, bytes and UTF-8 chars of the files given on the command line (or stdin),
   prints a `wc`-style table and a total line.
2. `examples/grep/main.ax` — `grep [-i] [-n] [-c] <pattern> <files…>`: substring search (ASCII case folding for `-i`),
   line numbers, counts, exit code 0/1/2 like grep.
3. `examples/json_fmt/main.ax` — reads a JSON document, validates it (error with line:column), pretty-prints it with
   2-space indent; strings with `\u` escapes round-trip.
4. Each example has its own `README.md` (what it shows: ownership, views, `Result`, std.fs/io) and an `axiom.toml` if
   the build needs one (ADR-0006).
5. `tests/examples/` — run tests for each program on committed fixture inputs (including Vietnamese UTF-8 text, e.g.
   "Xin chào thế giới"), interp and native, comparing stdout and exit code (the native PASS must observe output,
   CLAUDE.md 2026-10-19). Add a `tests/examples` pool to `tests/smoke.list` and an `examples/` →
   `tests/examples` row to `tools/affected_map.txt`.
6. Root `README.md`: an "Examples" section with build/run commands and a short sample session per program.

## Acceptance
- `axtest.py tests/examples` passes in interp and native; `axtest.py --smoke --check` passes.
- Each program uses only std APIs that exist today; no compiler or std change in this task (a missing std piece becomes
  a follow-up task, reported, not worked around with `unsafe`).
- README commands copied verbatim into a shell work on the dev machine.

## Out of scope
Benchmarks against C/Rust and backend optimisation (owner: after the core tasks). An HTTP server example (waits for
`std.net`, E21).

## Log
- 2026-12-04 21:58:12 started (attempt 1) t499o-impl
- 2026-12-05 09:23:32 accepted by QA -> done
