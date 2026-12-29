---
id: T651u
title: E16.9 — Classify pre-existing Linux gate ids (diag/PE bundle native legs)
phase: P16-linux-host
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651t]
priority: 5
status: done
attempts: 1
paths: [tests/windows-only.list, _workspaces/baseline-failures.txt, tools/axtest.py]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 05:59:59
finished: 2026-12-29 06:05:31
---
# T651u — E16.9 — Classify pre-existing Linux gate ids

## Goal
Full taskgate on Linux exits 1 only from pre-existing platform ids, blocking the T313 P13
phase gate's "full suite green" line. Classify them honestly so the gate is green on Linux
without hiding real failures.

## Evidence (2026-12-29 QA gates)
- T531 QA: `qa_diag_codes/emitter/format_json` native legs fail (`@link("kernel32")`
  unsupported on x86_64-linux), identical with pre-T531 compiler.
- T532 QA: `fixed_addr_coff_link`, `pinned_zero_with_others`, `link_hygiene`,
  `qa_pe_headers_and_linker_diff`, `qa_pe_local_symbols` fail identically on old compiler.
- T313: P13 conformance 142 PASS / 0 FAIL; full suite blocked only by these + own_scaling.

## Scope
- Reproduce each id on Linux, prove platform cause, classify windows-only with reason and
  lifting task, or baseline with fix task per ADR-0041. No cap weakening (REQ-OWNER-012).
- Simulated wide gate (diag + link + pe affected sets) exit 0 on Linux.

## Acceptance
- [ ] Every named id classified with evidence; simulated gate exit 0.
- [ ] Report STATUS COMPLETE; QA PASS.

## Log
- 2026-12-29 created by architect from T313 BLOCKED report.
- 2026-12-29 05:59:59 started (attempt 1) T651u-impl
- 2026-12-29 06:05:31 accepted by QA -> done
