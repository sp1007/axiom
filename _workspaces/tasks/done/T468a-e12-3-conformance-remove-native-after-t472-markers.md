---
id: T468a
title: E12.3 follow-up — remove stale `native-after: T472` markers from tests/conformance/p12/e12_3_simd_vectors
phase: P12-numeric-floating-point-simd
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T468, T472]
priority: 150
status: done
attempts: 1
paths: [tests/conformance/p12/e12_3_simd_vectors]
spec: [spec/SPEC-42-simd.md, spec/SPEC-43-simd-backend.md, spec/decisions/ADR-0005-plan-structure-corrections.md]
covers: [REQ-SIMD-044, REQ-SIMD-045]
started: 2026-12-08 12:55:37
finished: 2026-12-08 15:25:17
---
# T468a — Remove stale `native-after: T472` markers (E12.3 conformance)

## Goal
The 9 files of `tests/conformance/p12/e12_3_simd_vectors/` still carry `// native-after: T472`
although T472 is done (a3258401), so 13 native legs SKIP. The T472 gate showed that with the
markers stripped the directory gives `TOTAL 27 PASS 27 FAIL 0 SKIP 0` natively
(`_workspaces/reports/T472-qa.md` §4/§6, follow-up 2). Remove the markers so the native legs run.

## Scope
- Delete the `native-after: T472` lines from the `.ax` files of the directory (no other change to
  test logic or expectations).
- If any native leg fails after removal, do not restore the marker: record it in the report and block
  with the failing id (the architect files a fix task).

## Acceptance
- [ ] `grep -rn "native-after: T472" tests/conformance/p12/e12_3_simd_vectors` finds nothing.
- [ ] `python tools/axtest.py --compiler build-snap-T468a/build/axiomc2.exe tests/conformance/p12/e12_3_simd_vectors`
  gives 0 FAIL and 0 SKIP across `--interp`, native and native `-O1`, with `WEAK-NATIVE 0`.
- [ ] Report `_workspaces/reports/T468a-report.md` with exact `## Files changed`.

## Out of scope
- Any compiler or std change; other directories (T474 owns `tests/conformance/p12/e12_4_simd_backend`).

## Notes
- The directory has no generator; edit the `.ax` files directly.
- Build in the task snapshot (`python tools/build_axiomc.py --out build-snap-T468a/build`).

## Log
- 2026-12-08 created by architect (unblock-T473 pass): follow-up from the T472 gate, finding 2
- 2026-12-08 12:55:37 started (attempt 1) T468a-impl
- 2026-12-08 15:25:17 accepted by QA -> done
