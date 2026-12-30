---
id: T558w
title: E14.2 — Array patterns broke `match` on types with large arrays and the help of `AX_MOVE_OUT_OF_PLACE` (CI red)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558s]
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [compiler/types/exhaust.ax, compiler/own/init.ax, tests/run/array_pattern, tests/ui/array_pattern, tests/ui/move_out_view]
spec: [spec/SPEC-03-core-semantics.md, spec/SPEC-11-capability.md]
covers: []
started: 2026-12-30 09:12:19
finished: 2026-12-30 09:51:15
---
# T558w — E14.2 — Regressions of T558s

## Goal
CI is green again. Both faults are in commit 4dfc7b80 and fail on Linux and Windows (run 52711153953, 15 failures in 6 files):
1. A complete `match` on an enum or struct that holds a large array is rejected with `AX_PAT_NON_EXHAUSTIVE`:
   `run/agg_arg_copies/struct_with_array_field.ax`, `run/derive_bodies/qa_derive_edges.ax`, `run/interp_big_args/{enum_closure,qa_extremes,qa_fiber_big_capture}.ax`.
   Likely cause: `exhaust.ax` now treats every `TY_ARRAY` column as a constructor with `array_len` fields, so `[131072]u8` becomes 131072 columns and runs into the work limit.
   Expected: an array column is taken apart only when a pattern of that column is a `HIR_PAT_ARRAY`; otherwise it is an opaque column as before T558s.
2. `ui/move_out_view/{field_help,help}.test`: a move of a struct field or of `*p` now says "take the array apart with `let [x, y] = a`", which is wrong advice (REQ-OWNER-014).
   Expected: the array sentence only when the place goes through an array index (`compiler/own/init.ax`, about line 1150).

## Acceptance
- [ ] The tests above pass unchanged; the T558s tests stay green.
- [ ] New tests: a `match` with an array pattern on a small array next to a `[131072]u8` field; `let [first, ..] = big` on a `[65536]u8` compiles in under 5 s and is right.
- [ ] `python3 tools/ci_hosted.py --list-file tests/ci-hosted-linux.list --compiler <build>/axiomc --out-dir <dir>` ends with exit 0 before `accept`.
- [ ] `FIXED-POINT (O1) OK`; task gate passes; `0 WEAK-NATIVE`.
- [ ] Report `_workspaces/reports/T558w-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-30 created by the review of the first Muse batch
- 2026-12-30 09:12:19 started (attempt 1) T558w-impl
- 2026-12-30 09:51:15 accepted by QA -> done
