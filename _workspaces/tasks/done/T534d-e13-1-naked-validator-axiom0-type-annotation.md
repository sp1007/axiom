---
id: T534d
title: E13.1 — The @naked validator compiles under axiom0 (annotate the callee pointer)
phase: P13-freestanding
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T534c]
priority: 0
status: done
attempts: 1
paths: [compiler/driver/stages/objemit.ax, tests/encode/naked_body, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md]
covers: [REQ-OWNER-015]
timeout_min: 300
started: 2026-12-29 01:51:13
finished: 2026-12-29 02:07:23
---
# T534d — E13.1 — The @naked validator compiles under axiom0

## Goal
Windows CI run 318 fails bootstrap stage1: axiom0 ICEs with `TypeInterner: invalid id 0`
(interner.c:114) on both reduced and complete bundles. Linux is green because the seed chain
never runs axiom0.

## Evidence (2026-12-29, reproduced locally)
axiom0 built from C on Linux ICEs identically on the HEAD Windows bundle (11,565,820 bytes,
matching CI). Diagnosis: lowering `pipe_naked_expr_ok` (T534c validator in
`compiler/driver/stages/objemit.ax`), place `deref -> field0 -> field0`, local typed
`*mut <error>`: axiom0 cannot infer the pointee of `let callee = unsafe { (*expr).callee };`
when the variable is only dereferenced for fields and nothing pins its type. Minimal repro
confirmed; annotating `let callee: *mut HirExpr = unsafe { (*expr).callee };` makes the
minimal case and the full bundle pass stage1 (exit 0, axiomc1.exe produced). T799o/T799b/T799w
are innocent. axiom0 is frozen after T087; do not edit it — fix the compiler code pattern.

## Scope
- Annotate the callee binding in objemit.ax (and any sibling binding in the validator with the
  same unpinned-deref shape).
- Pin the pattern with a test where the suite allows (tests/encode/naked_body): a binding from
  `unsafe { (*e).field }` dereferenced for nested fields, annotated form.
- Check for the same shape elsewhere in the validator only; wider sweeps are their own task.

## Acceptance
- [ ] axiom0 (built from C) compiles the complete Windows bundle of the fixed tree: exit 0.
- [ ] Targeted naked_body tests, smoke, archcheck clean; taskgate exit 0 or baseline-only.
- [ ] Report with the axiom0 evidence; last line `STATUS: COMPLETE round=0`.
- [ ] After push, Windows CI bootstrap passes (final proof, recorded by orchestrator).

## Out of scope
- Editing bootstrap/axiom0/ (frozen; AX0-FIX route) or docs/.

## Log
- 2026-12-29 created by architect from the CI 318 triage (reproduced locally, /tmp/axiom0-triage).
- 2026-12-29 01:51:13 started (attempt 1) T534d-impl
- 2026-12-29 02:07:23 accepted by QA -> done
