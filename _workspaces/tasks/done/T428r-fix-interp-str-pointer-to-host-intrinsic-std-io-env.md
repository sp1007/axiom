---
id: T428r
title: Fix — the MIR interpreter rejects a string-literal Str pointer handed to a host intrinsic (`println("x")` → AX_UNSAFE_INTERP_UB at std/io/io.ax:68), so std.io / std.env cannot run in interp
phase: P11-concurrency-async
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: []
priority: 30
status: done
attempts: 1
timeout_min: 240
paths: [tests/run/str_ptr_host_intrinsic]
locks: [compiler/interp, tests/std/text/single_string_type/one_string_type_io_env.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0002-oracle-host-interface.md]
covers: [REQ-ORC-006, REQ-STD-046]
started: 2026-11-30 17:48:26
finished: 2026-12-01 00:23:45
---
# T428r — `Str` pointers reach host intrinsics in the oracle

## Why
`_workspaces/reports/T428l-qa.md` Follow-up 2 / `T428l-report.md` item 3. With
`use std.io.println; fn main() -> i32 { println("x"); 0 }`, `axiomc2 run` stops with
`AX_UNSAFE_INTERP_UB: pointer access to unmapped memory --> <std>/io/io.ax:68` (`write(h, p, slen)`, where
`p = unsafe { *(address_of(s) as *const *const u8) }` reads the data pointer of the `Str` fat value). Same at HEAD std
(`io.ax:106` before T428l). Every `Str`-taking entry point of std.io / std.env (`print`, `println`, `read_to_string`,
`env.var`, ...) is untestable in interp; `tests/std/text/single_string_type/one_string_type_io_env.ax` had to be
`modes: native` only, which axiom-testing does not allow for this reason.

## Scope
1. Minimise and find the root cause in `compiler/interp` (likely: the interp representation of a string literal /
   `Str` fat value — the pointer read through `*(address_of(s) as *const *const u8)` is not a mapped oracle allocation,
   or the host-intrinsic argument validation (`interp_validate_raw_ptr`) does not know the read-only literal region).
2. Fix it so a pointer obtained from a `Str` (literal or heap-backed `String` view) is a valid readable pointer for its
   `len` bytes, both when dereferenced by Axiom code and when handed to a host intrinsic (`write`, `open`, env lookup).
   Writes through it stay UB (read-only literal memory) and are reported.
3. Regression tests in `tests/run/str_ptr_host_intrinsic/` (`modes: interp native`, exact `// stdout:`):
   `println` of a literal and of a `String`, UTF-8 `Xin chào thế giới`, `env.var` with a literal name, and a negative
   test (write through a literal's pointer → `AX_UNSAFE_INTERP_UB` in interp).
4. Switch `tests/std/text/single_string_type/one_string_type_io_env.ax` to `modes: interp native` (expected output
   unchanged) — required by T428l-qa.

## Acceptance
- [ ] New tests pass in interp, native, native-O1 (WEAK-NATIVE 0); the negative test fails as specified in interp.
- [ ] `one_string_type_io_env.ax` runs in interp and native and passes.
- [ ] `tests/std/**`, `tests/run/**`, `tests/selfhost/interp` pass; stage-2 fixed point holds.
- [ ] Report with an exact `## Files changed`.

## Out of scope
- Changing the `Str` idiom in std (the fix is in the oracle; std code is valid unsafe code per SPEC-50).

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-11-30 17:48:26 started (attempt 1) T428r-impl
- 2026-12-01 00:23:45 accepted by QA -> done
