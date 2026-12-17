---
id: T576
title: Fix — user message of panic("...") is dropped (always `explicit panic`) in the oracle and native, SPEC-54 AXS-PAN-003/005
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T524]
priority: 22
status: done
attempts: 1
paths: [compiler/mir/builder.ax, compiler/mir/mir.ax, compiler/lir, compiler/interp/value.ax, compiler/interp/interp.ax, compiler/driver/pipeline.ax, compiler/verify/verifier.ax, tests/run/panic_message, tests/run/panic_hook_slot, tests/run/panic_native/qa_realigned_regs_restore.ax, tests/run/panic_native/uncaught_root_panic.ax, tests/std/float_fmt/clamp_panic.ax, tests/conformance/p13/e13_5_panic_unwinding/abort_mode_no_cleanup_run.ax, tests/conformance/p13/e13_5_panic_unwinding/unwind_uncaught_root_run.ax, tests/conformance/p13/e13_5_panic_unwinding/payload_message_run.ax, tests/conformance/p13/e13_5_panic_unwinding/abort_mode_ffi_panic_site_run.ax]
locks: [compiler/target/x64/isel.ax]
spec: [spec/SPEC-54-panic-unwinding.md, spec/SPEC-03-semantics.md, _workspaces/reports/T524-report.md, _workspaces/reports/T524-qa.md, tasks/0700]
covers: []
started: 2026-12-17 04:03:56
finished: 2026-12-17 15:06:25
---
# T576 — Carry the text of `panic("...")` to the panic report and to `PanicError.message`

## Goal
`panic("boom")` reports `panic: boom` on stderr and `PanicError.message == "boom"` in `catch_unwind`, in the MIR
interpreter and in native code (-O0 and -O1), in every panic mode and at every site kind. Today the compiler discards
the literal: every explicit panic reports and records `explicit panic` (MIR builder `MB_MSG_EXPLICIT_PANIC_C`
fixed text; the oracle matches it in `interp_msg_is_user_panic`, `compiler/interp/value.ax`). SPEC-54 AXS-PAN-003
(`panic: <message>`) and AXS-PAN-005 (payload carries the message) are violated. Found by T524 (report Follow-up 1,
QA note 7). This is a spec gap, not a semantic change (TYPE A: engineer decides the mechanism).

## Scope
- Find every place where the explicit-panic message is replaced by the fixed text and carry the user text instead:
  MIR building of the `panic` intrinsic call (`compiler/mir/builder.ax`, the `INTR_OP_PANIC` lowering and
  `mb_emit_assert` / `MIR_TERM_ASSERT` `msg_ptr` / `msg_len`), the oracle (`interp_panic_sv`, the explicit-panic
  special case in `compiler/interp/value.ax`, `catch_unwind` payload construction in `compiler/interp/interp.ax`),
  and native (`compiler/lir` lowering of the assert to the `axiom_panic(ptr, len)` thunk, and the isel/constant table
  for the literal bytes).
- A string literal argument is mandatory. A non-literal `str` argument (a runtime value) must also report its text;
  if that needs a message operand on the assert terminator, add it with the smallest MIR change, update the MIR
  verifier and printer in the same task, and describe the shape change in the report (the architect records an ADR
  addendum if the terminator layout is externally visible). Never copy the bytes of a dangling `str` into the panic
  state: the payload must stay valid for as long as `PanicError` lives (copy into the panic state, as
  `interp_panic_sv` already does in the oracle; the native side must not outlive the literal's `.rdata` bytes).
- `unreachable()`, `assert(c)` and the compiler-inserted checks keep their fixed texts (`entered unreachable code`,
  `assertion failed`, `arithmetic overflow`, ...). Do not change them.
- `--panic abort`, `--panic unwind`, FFI barrier site (`extern "C"` panic) and the freestanding `@panic_handler`
  path (T514c `PanicInfo.message`, T514p) must all agree: check each path in the oracle and native -O0 / -O1 and list
  the result per path in the report.
- Update the four T524 tests that pin the old text so they expect the literal text: `abort_mode_no_cleanup_run`,
  `unwind_uncaught_root_run`, `payload_message_run`, `abort_mode_ffi_panic_site_run`. Remove the "Known gap" comment of
  `payload_message_run.ax`. Each keeps its exact `stdout:` / `stderr:` / `exit:` expectations in every mode.
- New tests in `tests/run/panic_message`: literal with spaces / quotes / `\n` / non-ASCII (`Xin chào thế giới`) text;
  empty message; a message built from a constant; the same text through `catch_unwind` -> `Err(e)` -> `e.message`;
  `resume_unwind` of that error; a panic in a callee two frames down; a message in a generic function; a non-literal
  `str` argument; abort mode exact stderr and exit 101.

## Acceptance
- [ ] `panic("boom in inner")` prints `panic: boom in inner` (exit 101) and `PanicError.message == "boom in inner"` under
  `--interp`, native -O0 and native -O1 (one test file per behaviour, runner agreement interp vs native, exact
  `stdout:` / `stderr:` / `exit:`, `WEAK-NATIVE 0`).
- [ ] The four listed T524 tests expect the literal text (not `explicit panic`) and pass in all three legs; no other
  test of `tests/conformance/p13/e13_5_panic_unwinding` changes.
- [ ] Built-in texts are unchanged: `tests/run/panic`, `tests/ui/panic`, `tests/run/overflow` (or the group in use),
  `tests/link/freestanding_panic_info` and `tests/conformance/p13/e13_5_panic_unwinding` pass.
- [ ] Mutation proof in the QA file: change one expected message in a new test and show both the interp and the native
  leg FAIL.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T576-report.md` with an exact `## Files changed` and the per-path table.

## Out of scope
- `PanicInfo` location (`file:line:col`) for sub-MIR sites (T514p); formatting `PanicError` with `{}` (std fmt);
  changing `unreachable` / `assert` texts; editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Owned by axiom-semantics (MIR/oracle); the native part is a small LIR change inside this task, no separate backend task.
- `locks:` files are shared with other tasks; move a file to `paths:` before editing it only if no other task holds it
  (memory: locks are not snapshotted), and name the move in the report.
- Do not overlap with T577 (interpreter `Box` + `catch_unwind`): T577 owns `compiler/interp/frame.ax` and the unwinding
  call path; this task touches the message path only.
- All Axiom source and examples use canonical syntax (`axiom-syntax`).

## Log
- 2026-12-17 created by architect (follow-up of T524, accepted as ff07b51d)
- 2026-12-17 04:03:56 started (attempt 1) 
- 2026-12-17 15:06:25 accepted by QA -> done
