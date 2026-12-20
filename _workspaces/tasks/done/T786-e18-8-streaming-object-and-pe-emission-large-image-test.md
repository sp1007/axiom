---
id: T786
title: E18.8 — Streaming emission: link from the object model without a full COFF copy, PE written section by section; 300 MB image test
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T785, T781, T554]
priority: 55
status: done
attempts: 1
paths: [compiler/link, compiler/driver/pipeline.ax, tests/link/large_image, tools/gen_coff_obj.py]
locks: [compiler/driver/stages, compiler/obj, tests/perf/memory]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/SPEC-27-separate-compilation-linker-v2.md]
covers: [REQ-OWNER-012, REQ-LNK-627]
started: 2026-12-20 17:55:50
finished: 2026-12-20 21:22:35
---
# T786 — E18.8 — Streaming emission: link from the object model without a full COFF copy, PE written section by section; 300 MB image test

## Goal
ADR-0064 D4, SPEC-76 AXS-MEM-006. Today the exe path holds the image 3-4 times: object model -> COFF buffer ->
linker sections -> PE buffer (-> optional `out_artifact` copy) -> one write. A 300-500 MB image would need 1-2 GB in
the linker alone.

## Scope
- Single-object exe path: the linker consumes the object model's sections directly (no serialise-then-parse copy);
  multi-object/archive paths unchanged in behaviour.
- PE writer: compute layout from section sizes, write headers, then for each section patch its relocations (checked
  helper of T785) into a bounded chunk buffer and write it to the file; free input section data once written. The
  `*_to_buf` API stays (tests, `out_artifact`) on top of the same writer (sink = buffer or file).
- `tests/link/large_image` (slow class; runs in task gate of this task and in full runs): `tools/gen_coff_obj.py`
  produces an object with >= 300 MB of `.rdata` (pseudo-random bytes from a seed) and a 4 MB `.text` blob; an Axiom
  `main` reads bytes at fixed offsets through extern symbols and prints a checksum; link + run -> exact stdout; linker
  peak RSS (from `--mem-report`) <= largest section + 64 MB + tables (B7); temporary files removed by the test.
- Output byte-identical for every existing artifact (fixed point, run corpus, link tests, `.dll`/`.lib` tests).

## Acceptance
- [ ] 300 MB image links and runs with the exact checksum; B7 met (report table: linker peak before/after for this test
  and for the self-build link step).
- [ ] Byte-identical outputs (fixed point both opt levels, `tests/link/**`, `tests/run/**` native); memgate PASS, baseline lowered.
- [ ] Full task gate passes in the snapshot; `_workspaces/reports/T786-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).
- Generated selfhost bundles (harness-owned; never list them).

## Notes
Epic E18.8 (ADR-0064). Measure heavy compiles one at a time (`-j 1`) and state machine load in the report.

## Log
- 2026-12-17 created by architect (ADR-0064, owner request: compiler memory)
- 2026-12-20 17:55:50 started (attempt 1) T786-impl
- 2026-12-20 21:22:35 accepted by QA -> done
