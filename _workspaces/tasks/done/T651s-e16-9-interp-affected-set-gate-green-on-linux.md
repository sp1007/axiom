---
id: T651s
title: E16.9 — The compiler/interp affected set is green on Linux (14 pre-existing gate failures from T799w)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T651r]
priority: 5
status: done
attempts: 1
paths: [tools/taskgate.py, tools/axtest.py, tools/tests/taskgate, tools/tests/axtest, tests/windows-only.list, tests/perf/memory, tests/run/comptime, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-28 21:12:34
finished: 2026-12-28 21:41:45
---
# T651s — E16.9 — The compiler/interp affected set is green on Linux

## Goal
T651r made the backend affected set green on Linux. The first task whose affected set reaches
`compiler/interp` (T799w) found the same class of gap one layer over: its gate exited 1 with 14
failing ids outside the baseline, all pre-existing on Linux (identical with the pre-change
compiler). Until this is fixed every future interp task gate is red on Linux and QA must argue
from before/after failure sets instead of a clean gate.

## Evidence (2026-12-29, T799w QA round 1, _workspaces/reports/T799w-qa.md)
Gate planned 506 ids, memgate PASS, archcheck clean, axtest 1141 total / 787 pass / 14 fail /
340 skip. The 14, identical at HEAD:
- `selfhost/interp/qa_interp_all.ax` native/native-O1 — `@link("kernel32")` rejected on
  x86_64-linux, no windows-only pattern (T651r covered the other selfhost bundles; lifting task
  T659 as there).
- Five `conformance/p11/e11_6_async_io/*` and four `std/async/*` interp ids — IOCP /
  overlapped-file behaviour on Linux.
- `perf/memory/{b6_gate,b6_qa_gate,m2_caps}` — expect the 8-workload Windows corpus/caps.

## Scope
- Classify each id as in T651r: (a) windows-only pattern with reason and lifting task, no wider
  than its reason, mode patterns keep interp running where only native is Windows-bound;
  (b) cross-targetable, run it on Linux; (c) real Linux defect — fix test/tool side here, or
  file the fix task and admit the id to `_workspaces/baseline-failures.txt` with that task
  (ADR-0041). Async-io ids deserve a hard look before class (a): if the Linux runtime is
  supposed to support the behaviour, that is (c), not a skip.
- Pin the T799w const-Str/comptime-fn use-after-free probe as a run test under
  `tests/run/comptime` (probe description in T799w-qa.md, Adversarial section).

## Acceptance
- [ ] A simulated gate whose change set is `compiler/interp/value.ax` exits 0 on Linux at a
      clean HEAD (or fails only on baseline ids each with a fix task).
- [ ] Smoke passes, archcheck clean, harness_check and reqcov --strict exit 0.
- [ ] Windows behaviour unchanged, proven by CI after push; no pattern wider than its reason.
- [ ] Report lists every id with its class; last line `STATUS: COMPLETE round=0`.

## Out of scope
- Implementing IOCP-equivalent async IO or `@link` on ELF (their own tasks).
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-29 created by architect from the T799w QA follow-ups.
- 2026-12-28 21:12:34 started (attempt 1) T651s-impl
- 2026-12-28 21:41:45 accepted by QA -> done
- 2026-12-30 10:12:29 reconciled: nothing to commit (already in history under another subject)
