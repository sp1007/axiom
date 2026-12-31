---
id: T662a
title: E16.3 — AArch64 atomic selection carries the operation and the memory ordering
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T662]
priority: 105
status: done
attempts: 1
paths: [compiler/target/aarch64/isel, compiler/target/isa, tests/mc/aarch64_isel, tests/mc/isa_table]
spec: [spec/SPEC-83-aarch64-linux.md]
covers: []
started: 2026-12-31 20:04:48
finished: 2026-12-31 20:30:06
---
# T662a — E16.3 — AArch64 atomic selection carries the operation and the memory ordering

## Goal
`a64_select` never answers with an instruction that does something else than the operation asked for.

## Context
Found in the review of T662. `A64SelectQuery` has no field for the kind of read-modify-write, so with `+lse` every
`LIR_OP_ATOMIC_RMW` is answered with `LDADD`, also `swap`, `fetch_and`, `fetch_or`, `fetch_xor`, `fetch_max` and
`fetch_min`. The answer also drops the ordering: `LDADD` without `A`/`L` is relaxed, while the query says for example
`SeqCst`. Without `+lse` the answer is always `LDAXR`, whatever the ordering. CAS with `+lse` was answered with `LDADD`
too; the review changed that to `A64_SEL_NO_OPCODE`.

## Scope
- Add the RMW kind to the query and select per AXS-A64-034 and AXS-A64-035 (`LDADD`, `LDCLR` with the operand inverted,
  `LDSET`, `LDEOR`, `SWP`, `LDSMAX`/`LDUMAX`/`LDSMIN`/`LDUMIN`, `CAS`), or answer `A64_SEL_NO_OPCODE` where the IsaTable
  has no row yet.
- Return the acquire and release parts in the result (LSE `A`/`L`/`AL`, `LDXR`/`LDAXR`, `STXR`/`STLXR`).

## Acceptance
- [ ] A test covers every RMW kind and CAS with every ordering, with and without `+lse`, against a table written from
      AXS-A64-034/035, not from the implementation.
- [ ] No query for an operation other than an addition returns `LDADD`.
- [ ] `tests/mc/aarch64_isel` passes; report `_workspaces/reports/T662a-report.md` with exact `## Files changed`.

## Out of scope
- Encoding (T663). Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of T662
- 2026-12-31 20:04:48 started (attempt 1) T662a-impl

- 2027-01-01 architect: paths extended tests/mc/isa_table per BLOCKED round 0.
- 2026-12-31 20:30:06 accepted by QA -> done
