---
id: T651r
title: E16.9 — The per-task gate is green on Linux at HEAD (windows-only scope, per-platform memgate baseline)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T651i]
priority: 0
status: done
attempts: 1
paths: [tools/taskgate.py, tools/memgate.py, tools/axtest.py, tools/tests/taskgate, tools/tests/memgate, tools/tests/axtest, tests/windows-only.list, tests/perf/memory, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md]
covers: [REQ-OWNER-015, REQ-OWNER-012]
timeout_min: 300
started: 2026-12-28 17:20:45
finished: 2026-12-28 17:39:54
---
# T651r — E16.9 — The per-task gate is green on Linux at HEAD

## Goal
A task that changes nothing passes its gate on Ubuntu. Today it does not, so no backend task can
reach `VERDICT: PASS` on a Linux machine under the harness rule (failing ids must be a subset of
`_workspaces/baseline-failures.txt`), even though T651i closed the Ubuntu task cycle. This blocks
running `/tu-dong` from Linux, which REQ-OWNER-015 exists to enable.

## Evidence (2026-12-29, HEAD 3bce5c01, clean tree, Linux x86-64)
- Build: `python3 tools/build_axiomc.py` OK in 8m13s, fixed point, peak 878.7 MB.
- Smoke: `python3 tools/axtest.py --smoke -j 2` OK in 64s (61 total, 56 pass, 5 windows-only skip).
- Simulated gate for the ready task T534c, change set = its two compiler paths
  (`compiler/target/x64/frame.ax`, `compiler/driver/stages/objemit.ax`):
  `python3 tools/taskgate.py --task T534c --changed @<file> -j 2` took 5m27s and exited 1:
  408 total, 334 pass, 25 fail, 49 skip, archcheck clean, memgate FAIL on all 5 workloads.
  20 failures are outside the baseline: `driver/build_emit_obj.test`,
  `driver/build_stack_reserve.test`, `encode/encode.test`, `mc/frame/cdriver_probe.test`,
  `mc/frame/cdriver_probe_edge.test`, `mc/frame/cdriver_verify_align.test`,
  `mc/frame/cdriver_verify_framesize.test`, `mc/frame/cdriver_verify_operand.test`,
  `mc/frame/cdriver_verify_regclass.test`, `mc/frame/cdriver_verify_shadow.test`,
  `mc/isel/cdriver_abi.test`, `mc/isel/cdriver_abi_edge.test`, `mc/isel/cdriver_abi_qa.test`,
  `mc/isel/cdriver_abi_qa2.test`, `obj/elf_object/elf_object.test`,
  `selfhost/driver/qa_driver_full_native.ax`, `selfhost/driver/qa_driver_light.ax`,
  `selfhost/encode/qa_encode_instructions_and_edges.ax`,
  `selfhost/encode/qa_encode_relocs_and_frames.ax`, `selfhost/isel/qa_isel_all.ax`.
  Example cause: `qa_isel_all.ax` uses `@link("kernel32")`, rejected on x86_64-linux with
  `AX_TARGET_UNSUPPORTED_OP` — a Windows-oriented test the affected derivation selects on Linux
  and `tests/windows-only.list` does not cover.
- Memgate compares Linux RSS against Windows baselines/caps: `b1_hello` RSS 74.3 MB against
  baseline 11.5 MB and cap 32 MB; every workload fails the same way while the deterministic
  numbers (arenas, heap peak) are within a few percent. The baseline has no platform dimension.

## Scope
- Classify each of the 20 ids: (a) cannot run on Linux yet -> `tests/windows-only.list` pattern
  with the reason and the task that will lift it, as T651i established; (b) only builds Windows
  artifacts -> give it `--target x86_64-windows` so it runs on Linux too; (c) a real Linux defect
  -> fix it here if it is test/tool side, otherwise file the fix task and admit the id to
  `_workspaces/baseline-failures.txt` with that task, per ADR-0041. No silent list entries and no
  pattern wider than its reason.
- `tools/memgate.py`: baselines and milestone caps gain a platform dimension (per-host baseline
  file or keyed entries), recorded from a real Linux run. Deterministic numbers stay comparable
  across platforms. No cap is raised and no baseline number is raised without the ADR route the
  tool already requires (`--allow-raise ADR-NNNN`); REQ-OWNER-012 caps are not weakened to make
  Linux pass — if a Linux cap must differ, the ADR says why and by how much.
- `tools/taskgate.py`: on Linux the gate scope must not select tests that the windows-only list
  excludes, and the printed summary must show the platform, the skipped count and which baseline
  file was used, so a green Linux gate is auditable from the QA file alone.
- Regression tests for the new behaviour in `tools/tests/taskgate` and `tools/tests/memgate`
  (platform selection, baseline keying, refusal to raise without ADR), runnable without a
  compiler where the existing suites allow it.

## Acceptance
- [ ] At a clean HEAD on Linux, the simulated T534c gate above exits 0 (or fails only on ids in
      the baseline, each with its fix task), and memgate passes on Linux.
- [ ] Smoke still passes on Linux; archcheck clean; `harness_check.py` and `reqcov.py --strict`
      exit 0.
- [ ] Windows behaviour unchanged: the same gate scope and memgate numbers on Windows, proven by
      CI (both jobs) after push and by the tool self-tests; no baseline entry that passed on
      Windows is admitted or widened.
- [ ] Report `_workspaces/reports/T651r-report.md` lists every one of the 20 ids with its class
      (a)/(b)/(c) and the exact `## Files changed`; last line `STATUS: COMPLETE round=0`.

## Out of scope
- Fixing T534c itself or any compiler defect the classification uncovers (file tasks instead).
- Implementing missing Linux features (`@link` on ELF, PE loading) — those keep their own tasks.
- Editing `docs/` or `bootstrap/axiom0/`. `CLAUDE.md` (owner and orchestrator).

## Notes
- Owner decision 2026-12-29: this task runs before the autopilot coding cycle resumes on Linux,
  ahead of T534c, because every later gate depends on it.
- The gate is fast on Linux (5m27s for a backend change set at `-j 2`); keep it that way. Do not
  buy green by shrinking the affected derivation.

## Log
- 2026-12-29 created by architect at the owner's request, from the measured gate run above.
- 2026-12-28 17:20:45 started (attempt 1) T651r-impl
- 2026-12-28 17:39:54 accepted by QA -> done
- 2026-12-30 10:11:40 reconciled: nothing to commit (already in history under another subject)
