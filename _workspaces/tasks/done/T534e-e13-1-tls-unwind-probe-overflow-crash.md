---
id: T534e
title: E13.1 — tls_clobber unwind probe overflow crashes on Windows native
phase: P13-freestanding
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T534d]
priority: 5
status: done
attempts: 1
paths: [compiler/target/x64, compiler/lir, tests/run/tls_clobber]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 13:10:36
finished: 2026-12-29 13:20:14
---
# T534e — E13.1 — tls_clobber unwind probe overflow crash

## Evidence (CI Windows hosted subset, 2026-12-29, owner-pasted log)
- `run/tls_clobber/qa_unwind_probe_overflow.ax` [native] and [native-O1] CRASH status
  3221225477 (0xC0000005 access violation).
- `run/tls_clobber/qa_unwind_probe_overflow_realigned.ax` [native] and [native-O1] CRASH
  status 3221225725 (0xC00000FD stack overflow).
Four of the 5 hosted-subset failures (9326 total, 9317 pass).

## Scope
- Diagnose probe/unwind codegen for overflow frames (realigned and not); reproduce via
  cross-compile structural checks locally, fix codegen. No test weakening, no baseline.

## Acceptance
- [ ] Both tests pass native + native-O1 on Windows CI; local structural proof + QA PASS.
- [ ] No regression in tls_clobber suite.

## Log
- 2026-12-29 created by architect from CI hosted log.
- 2026-12-29 later hosted run: 9322 total, only low_memory fails; tls_clobber crashes absent. Verify whether a recent push fixed it or it is flaky before closing.
- 2026-12-29 13:10:36 started (attempt 1) T534e-impl
- 2026-12-29 13:20:14 accepted by QA -> done
