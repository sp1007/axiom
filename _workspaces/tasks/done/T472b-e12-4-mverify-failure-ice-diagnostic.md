---
id: T472b
title: E12.4 fix — an x64 machine-IR verifier failure is reported as AX_ICE_INTERNAL with the verifier message, not a bare `panic: assertion failed`
phase: P12-numeric-floating-point-simd
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T472a]
priority: 166
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/backend/session.ax, tests/driver/mverify_ice]
locks: []
spec: [spec/diagnostics.md, spec/SPEC-43-simd-backend.md, spec/decisions/ADR-0060-simd-fma-software-fallback-and-overaligned-frames.md, tasks/0360, tasks/0801]
covers: [REQ-LNK-3423, REQ-TOOL-045]
started: 2026-12-13 22:14:07
finished: 2026-12-14 01:34:45
---
# T472b — Machine-IR verifier failures become a proper ICE diagnostic

## Goal
When `x64_verify_checked` (`compiler/target/x64/frame.ax`) rejects a function's machine IR, the driver today
returns `false` without a diagnostic and the process dies with a bare `panic: assertion failed`
(`compiler/driver/pipeline.ax` after `backend_lower_fn_to_mc_checked_timed`; the three
`backend_lower_fn_to_mc_checked_opt` callers in `compiler/backend/session.ax`). Found by T472a
(`_workspaces/reports/T472a-report.md` §Notes, `T472a-qa.md` §Follow-ups 1): the new
`X64_VERIFY_ERR_FMA_NO_FMA3` guard would surface that way. Per AXD-042 (`spec/diagnostics.md`) a verifier failure
is a compiler bug reported as an ICE, and no artifact is written (REQ-LNK-3423).

## Scope
- At every caller that gets `v_err != X64_VERIFY_OK`, emit `AX_ICE_INTERNAL` (severity error, `data.stage =
  "mverify"`) whose message contains `x64_verify_error_msg(v_err)`, the numeric code and the function's symbol
  name, then fail the compilation with the ICE exit code of AXD-042 (3). Reuse the existing ICE emission helper in
  `compiler/backend/session.ax` (around the `DiagCode { v: AX_ICE_INTERNAL }` site) instead of a new path; human
  and `--json` output both carry the message.
- No `.obj`/`.exe`/`.dll` is written (or a partially written one is removed) after the ICE.
- Free the buffers the early return already frees; no leak or double free on the new path.
- To test an otherwise unreachable path, add a test-only fault injection that forces the machine-IR verifier
  result for one named function (for example an environment variable `AXIOM_DEBUG_FORCE_MVERIFY=<fn name>:<code>`
  read once in the driver, documented in the code as test-only, no effect when unset). It must not change any
  output when unset.

## Acceptance
- [ ] `tests/driver/mverify_ice/`: with the injection set, compiling a small program exits 3, stderr contains
  `error[AX_ICE_INTERNAL]`, `mverify`, the verifier message text of the injected code (at least for
  `X64_VERIFY_ERR_FMA_NO_FMA3`) and the function name; `--json` output carries the same code and stage; no output
  file exists afterwards. Each case fails on the current compiler (bare panic): show it in the report.
- [ ] Without the injection, `--emit obj` of the same program is byte-identical to the compiler before the change.
- [ ] No regression: `tests/driver`, `tests/run/native`, `tests/mc`, `tests/run/simd`, `tests/selfhost/driver`,
  `tests/selfhost/backend` and the per-task gate suite pass in `build-snap-T472b`; `archcheck.py` is clean.
- [ ] Report `_workspaces/reports/T472b-report.md` with exact `## Files changed`.

## Out of scope
- Changing what the verifier checks.
- Other targets' verifiers (AArch64, RISC-V) — same rule, separate tasks if they have the same silent path.

## Notes
- `compiler/driver/pipeline.ax` is also in the paths of T514c and T499m (split into `compiler/driver/stages`); the
  scheduler serialises them. If T499m has landed first, make the change where the code now lives and add that file
  to this task's `paths:` via the architect.
- `bootstrap/axiom0` is frozen (ROADMAP R3). Canonical syntax: `=` only, `.` paths.

## Log
- 2026-12-10 created by architect (T472a report §Notes 1, QA §Follow-ups 1)
- 2026-12-13 22:14:07 started (attempt 1) T472b-impl
- 2026-12-14 01:34:45 accepted by QA -> done
