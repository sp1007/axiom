---
id: T514c
title: E13.3 — Forward panic message and file/line/col to @panic_handler through PanicInfo (freestanding/kernel, heap-free)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T513, T514, T538, T514a]
priority: 162
status: done
attempts: 1
paths: [compiler/lir, tests/std/freestanding_core/panic_handler_fmt.ax, compiler/target/x64/encode.ax, tests/link/freestanding_panic_info, compiler/mir/builder.ax, compiler/mir/mir.ax, compiler/target/x64/isel.ax, compiler/backend/session.ax, compiler/driver/pipeline.ax, tests/link/freestanding]
locks: []
spec: [spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, spec/decisions/ADR-0004-self-host-subset-additions.md, 0143, tasks/0359, tasks/0471]
covers: [REQ-OWNER-011, REQ-RT-018]
started: 2026-12-10 10:28:39
finished: 2026-12-10 15:30:57
---
# T514c — E13.3: `PanicInfo` forwarding to `@panic_handler`

## Goal
A user `@panic_handler fn h(info: view<PanicInfo>) -> never` in a freestanding/kernel image receives the
real panic message and the 1-based `file:line:col` of the panic expression, for explicit `panic(msg)`,
`assert`, and compiler-inserted checks (SPEC-52 AXS-FRE-011 item 3, ADR-0058 D3). Today the thunk
(`x64_emit_panic_handler_thunk`) passes the constant "explicit panic" and zero location. Needed by
REQ-OWNER-011 (a kernel's panic screen).

## Scope
- Each panic site in an image with a user `@panic_handler` passes a pointer to a `std.core.panic.PanicInfo`
  (`@repr(C)`, 40 bytes: `message: Str`, `file: Str`, `line: u32`, `col: u32`): constant fields in `.rdata`
  (ADR-0004); a non-constant message is written to a stack slot. No heap (REQ-RT-018).
- `file` = source path as given to the compiler with `/` separators; fixed messages for compiler-inserted
  checks: `attempt to add with overflow` (sub/mul/neg/shift analogues), `index out of bounds`,
  `division by zero`, `assertion failed`.
- The thunk passes the pointer as the `view<PanicInfo>` argument; `fn() -> never` handlers ignore it.
- Hosted images keep `axiom_panic(ptr, len)` and the T538 hook slot unchanged.

## Acceptance
- [ ] `tests/link/freestanding_panic_info/`: freestanding programs whose handler formats `PanicInfo` with
  `std.core.fmt.BufWriter` and compares it byte-for-byte to the expected text, exiting with a distinct code per
  mismatch and `exit: 77` on success, for: `panic("boom")` (message + exact line/col), a non-constant `Str`
  message, `assert(false)`, an `i32` add overflow, an out-of-bounds index. Native and native-O1.
- [ ] A `fn() -> never` handler still works; an image without a handler still traps (`UD2`); hosted
  `tests/run/panic_hook_slot` unchanged.
- [ ] Image has zero OS imports (oracle as in `tests/std/freestanding_core/zero_os_imports.test`).
- [ ] Mutation proof in the report (change one expected line number, see native FAIL); report
  `_workspaces/reports/T514c-report.md` with exact `## Files changed`.

## Out of scope
- Calling user handlers from `--interp` (T513 decision: interp exits 101 with the message); unwinding (E13.5).

## Notes
- `compiler/driver/pipeline.ax` (~line 8481, T513 thunk wiring) is shared with T514a/T514b.
- If panic sites are lowered in `compiler/mir` rather than `compiler/lir`, report the needed path as a blocker.
- Build/test in the snapshot (`python tools/build_axiomc.py --out build-snap-T514c/build`).

## Log
- 2026-12-09 created by architect (triage of T514 follow-ups, ADR-0058 D3)
- 2026-12-09 19:05:50 started (attempt 1) 
- 2026-12-09 19:08:04 requeue: needs-paths: MIR/isel/backend/driver; widened, waits for T472a (mir/builder.ax) (not charged: attempt refunded)

## Note (2026-12-09, orchestrator)
First attempt reported needs-paths without writing code (see `_workspaces/reports/T514c-report.md`): the panic message is dropped in MIR (`compiler/mir/builder.ax`), the location needs the source DB (driver), and passing a `PanicInfo` pointer touches isel/backend session/pipeline. Paths widened accordingly; the hosted `axiom_panic(ptr, len)` path must stay unchanged; update the T513 fixture `tests/link/freestanding/fixtures/fs_panic_handler.ax` (expects `info.line == 0`) and its oracle.
- 2026-12-10 10:28:39 started (attempt 1) 
- 2026-12-10 15:30:57 accepted by QA -> done
