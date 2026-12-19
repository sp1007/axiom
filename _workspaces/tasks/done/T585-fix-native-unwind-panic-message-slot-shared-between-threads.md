---
id: T585
title: Fix — native `--panic unwind` keeps the panic payload in process-global cells, so concurrent panicking threads receive each other's message
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T577]
priority: 34
status: done
attempts: 1
paths: [compiler/link/import.ax, tests/run/catch_unwind_threads]
spec: [spec/SPEC-54-panic-unwinding.md, spec/SPEC-32-threads-sync.md, _workspaces/reports/T577-qa.md]
covers: [REQ-CONC-081, REQ-FFI-127]
started: 2026-12-19 16:43:29
finished: 2026-12-19 18:44:30
---
# T585 — Per-thread native panic payload under `--panic unwind`

## Goal
With `--panic unwind`, every `catch_unwind` boundary receives the `PanicError` of the panic that reached it, even when
several threads panic concurrently (SPEC-54 AXS-PAN-005: payload "stored in static thread-local / per-context unwind
state"; AXS-PAN-011: per-thread unwind state). Today the native runtime blob `AXIOM_UNWIND_RT_CODE`
(`compiler/link/import.ax`, T523: `__ax_unwind_raise` stores the message in global "payload cells", `__ax_unwind_resume`
re-raises with them unchanged, `__ax_unwind_payload` copies them out) uses one set of cells for the whole process.
A three-thread program in which each thread panics with its own message and expects its own `Err.message` observed
`9 7 9` or `7 7 7` instead of `7 7 9` in about one run in five, in O0 and O1. The interpreter is correct (per-thread
`SchedThread.unw_*` after T577). Found by T577 QA (Follow-up 3); the program is
`_workspaces/artifacts/t577qa/qa_thread_messages_not_mixed.ax`.

## Scope
- Make the payload (message pointer + length, file/line/col as `PanicError` carries them) per thread. Options to weigh
  and record in the report (decide and apply; the engineer picks, the constraint is "no heap allocation on the raise
  path" and "no new import beyond the kernel32 set the runtime already has"): (a) carry the payload in the exception
  record (`RaiseException` `ExceptionInformation[]`) and have `__ax_unwind_resume` re-raise from the in-flight
  `EXCEPTION_RECORD` (it needs a per-thread copy only across a cleanup chain); (b) a per-thread cell addressed
  through the TEB (a reserved TEB slot or a TLS index allocated once at start-up); (c) a small per-thread block in
  the existing thread-local area used by `@thread_local`. The abort-mode panic site (`axiom_panic`,
  `AXIOM_PANIC_HOOK_SET_CODE`) is not changed.
- Keep the double-panic check (`unwinding_count` semantics, `__ax_unwind_abort_double`) per thread as well if it is
  kept in global cells today.
- Update the byte-level comment block and the objdump-validated byte tables in `compiler/link/import.ax`; the blob size
  constants that other code uses (`AXIOM_UNWIND_RT_SIZE_GUARD`, `.pdata`/`.xdata` offsets) must stay consistent; the
  object path (`unw_off` symbols in the same file) and the PE path both keep working, and `.obj` files from
  `--panic unwind` still link under GNU `ld` / `gcc` (the existing T523 fixture).
- Tests in `tests/run/catch_unwind_threads/` (interp, native, native-O1; `// flags: --panic unwind`; exact
  `// stdout:` and `// exit:`; no `xfail`):
  - `thread_messages_not_mixed.ax`: the QA program, with the three-thread scenario wrapped in a loop of 200 rounds
    inside the program (each round must print nothing; a mismatch exits with a distinct code), final stdout
    `t1=msg-one t2=msg-two t3=msg-three rounds=200\n`, exit 0. It must be deterministic after the fix; run it 20
    times in a loop in the engineer's verification and report `0/20` failures. Do not leave a probabilistic test in the
    tree that depends on one lucky schedule: the in-program loop is what makes the pre-fix failure near-certain
    (verify that the pre-fix compiler fails it, and record that in the report).
  - `thread_resume_payload_kept.ax`: two threads, each `catch_unwind` -> `resume_unwind(err)` -> outer `catch_unwind`,
    with `thread_yield` between, each outer boundary sees its own original message, file, line.
  - `main_and_thread_payload_independent.ax`: main catches a panic while a thread is mid-unwind in a destructor that
    yields; both messages are intact.

## Acceptance
- [ ] The tests above pass in interp / native / native-O1 with exact stdout, WEAK-NATIVE 0; the pre-fix compiler (the
  cached stage-2 binary in `_workspaces/artifacts/compiler-cache/`, or `build/axiomc.exe`) fails
  `thread_messages_not_mixed.ax` natively (recorded in the report); mutation proof in the QA file (one expected
  message changed -> interp and native FAIL).
- [ ] `tests/conformance/p13/e13_5_panic_unwinding`, `tests/run/catch_unwind*`, `tests/std/thread`, `tests/link`
  fixtures of the unwind runtime (grep `__ax_unwind_`) pass; objdump-validated bytes of the new blob are recorded in
  the report.
- [ ] Gate per axiom-qa.md "Per-task gate scope"; failing ids ⊆ baseline; `tools/build_axiomc.py` reaches
  `FIXED-POINT (O1) OK` (the compiler itself is built with the unwind runtime blob only if it uses `--panic unwind`;
  state which).
- [ ] Report `_workspaces/reports/T585-report.md` with the options considered and an exact `## Files changed`.

## Out of scope
- The thread-root guard for an uncaught panic in a spawned thread (T586), the abort-mode thread containment (T538),
  the interpreter (already per thread), `docs/`, `bootstrap/axiom0/`.

## Notes
- T586 depends on this task: both edit the native unwind runtime in `compiler/link/import.ax`.
- All Axiom source uses canonical syntax (`axiom-syntax`).
- Gate T313 depends on this task (SPEC-54 AXS-PAN-004/005 conformance, REQ-CONC-081).

## Log
- 2026-12-18 created by architect (T577 follow-up: QA Follow-up 3)
- 2026-12-19 16:43:29 started (attempt 1) T585-impl
- 2026-12-19 18:44:30 accepted by QA -> done
