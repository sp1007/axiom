---
id: T541
title: Fix — native link: an `extern` import named like an Axiom method (`bind`, `shutdown`) collides with the method's symbol
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T464]
priority: 160
status: done
attempts: 1
paths: [tests/link/extern_method_name_clash]
locks: [compiler/mir/builder.ax, compiler/link/pe.ax, compiler/backend/session.ax, std/sys/windows/iocp.ax, compiler/mir/lower, tests/link/lib/coff_lib_oracle.py]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/SPEC-35-async-io.md]
covers: [REQ-ABI-018]
started: 2026-12-07 11:20:05
unblocks: 1
finished: 2026-12-07 22:50:45
---
# T541 — Extern import names must not collide with Axiom method symbols

## Why
T427 (`_workspaces/reports/T427-report.md`, T427-qa.md §8) could not declare ws2_32 `bind` / `shutdown` as static
`extern "system"` functions: in the native link they collided with std methods of the same name
(`AsyncTcpListener.bind`, `AsyncUdpSocket.bind`, `Reactor.shutdown`, …). The workaround in
`std/sys/windows/iocp.ax` resolves both at run time with `GetModuleHandleA`/`GetProcAddress`
(`win_ws2_bind`/`win_ws2_shutdown`). That hides a real backend bug: any FFI binding whose C name equals some
Axiom method name anywhere in the program can mis-link silently.

## Rule (architect, triage 2026-11-25)
Only `extern` imports and `@no_mangle` items own verbatim symbol names. Every Axiom-defined function and method
gets a module- (and for methods, type-) qualified symbol that can never equal a verbatim C name. Two Axiom items
can never resolve to the same symbol; an `extern` import and an Axiom item with the same simple name are distinct
symbols.

## Scope
1. Reproduce in `tests/link/extern_method_name_clash/`: a program with an `impl` method `bind` (and a free function
   or method `shutdown`) that also calls an `extern` import of the same name from a system DLL (or a local
   `.obj` fixture), checking observable results natively (stdout + exit code) and in `--interp`.
2. Find where the symbol names are formed (`get_fn_sym_name` / `lb_format_fn_item_sym_name` in
   `compiler/lir/builder.ax`, import-symbol handling in `compiler/link/pe.ax`, `compiler/backend/session.ax`) and fix
   the root cause per the rule above. Do not special-case `bind`/`shutdown`.
3. Remove the workaround from `std/sys/windows/iocp.ax`: declare `bind`/`shutdown` as normal ws2_32 externs and drop
   `win_ws2_bind`/`win_ws2_shutdown` + the `GetProcAddress` lookup. `tests/std/async/io` and
   `tests/std/async/reactor` must still pass in all modes.

## Resume note (architect, unblock 2026-12-02)
Root cause (attempt 1, `_workspaces/reports/T541-report.md` §Root cause): `mb_dedup_mono_names` in
`compiler/mir/builder.ax` does not count `extern` imports, so a lone Axiom `bind`/`shutdown` keeps the verbatim
symbol and collides with the ws2_32 import. `compiler/mir/builder.ax` is now in `locks:` and T541 depends on T464
(which owned `compiler/mir` with uncommitted edits). On resume:
1. Re-read the current `mb_dedup_mono_names` on HEAD (T464 may have moved it) and apply the verified patch from the
   report §Verified patch (count every HIR fn item with `abi != 0`, no body, non-empty name as one instance of its
   name). Keep the change minimal and generic — no special-casing of `bind`/`shutdown`. This implements the Rule
   above: the extern owns the verbatim name; every same-named Axiom function gets `mangle_collision_name`.
2. The test `tests/link/extern_method_name_clash/bind_shutdown_vs_methods.ax` already exists (attempt 1); confirm it
   fails on HEAD and passes with the patch (`-O0`, `-O1`, `--interp`).
3. Scope item 3 (iocp.ax workaround removal) stays in scope and lands in the same change; full bootstrap chain,
   `tests/link/**`, `tests/std/async/**` and the selfhost groups of `compiler/mir` in the gate.
`compiler/lir/builder.ax`, `compiler/link/pe.ax`, `compiler/backend/session.ax` stay in locks only if a change there
turns out to be needed; leave them untouched otherwise.

## Acceptance
- [ ] New link test passes natively (`-O0` and `-O1`) and in `--interp`; it fails (mis-link or wrong output) on HEAD.
- [ ] `iocp.ax` workaround removed; `tests/std/async/**` and `tests/link/**` pass.
- [ ] Normal gate (selfhost groups of the touched compiler modules included). Report `_workspaces/reports/T541-report.md`
      with an exact `## Files changed`.

## Log
- 2026-11-25 created by architect (triage after T427 accept, `_workspaces/reports/triage-2026-11-25-T427.md`)
- 2026-12-02 14:01:06 started (attempt 1) T541-impl
- 2026-12-02 15:26:03 block: fix belongs in compiler/mir/builder.ax (mb_dedup_mono_names must count extern imports); add to locks, serialise after T464; verified patch in report
- 2026-12-02 15:26:45 unblocked (cycle 1) 
- 2026-12-07 11:20:05 started (attempt 1) 
- 2026-12-07 22:50:45 accepted by QA -> done
