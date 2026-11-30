---
id: T428w
title: Fix — typeck reports a false AX_TYPE_UNREACHABLE after a `match` whose arms are a `return` and an empty `{}` block
phase: P11-concurrency-async
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T461b]
priority: 45
status: todo
attempts: 0
paths: [tests/ui/typeck/unreachable_after_match, tests/run/unreachable_after_match]
locks: [compiler/types/typeck.ax]
spec: [spec/SPEC-03-core-semantics.md]
covers: [REQ-PAT-072, REQ-TYP-089]
---
# T428w — Divergence of a `match` needs every arm to diverge

## Why
`_workspaces/reports/T428e-report.md` Follow-ups: in an `async fn` loop,
`match fut.await { Result.Ok(s) => return Option.Some(s), Result.Err(_) => {} }` followed by further statements makes
`axiomc2 check` report `AX_TYPE_UNREACHABLE` on the statement after the `match` (seen in `connect_retry`; the T428e
tests use a non-returning form to avoid it). A `match` is diverging (type `never`) only when **every** arm diverges; an
empty `{}` arm has type `()`, so the code after it is reachable.

## Scope
1. Minimise (plain `fn`, inside a loop, inside `async fn` with `.await` in the scrutinee; arm order swapped; `{}` vs `()`
   vs `continue`), find where typeck marks the match as diverging (e.g. taking the first arm's divergence, or the
   `return` arm's type leaking into the join) and fix it.
2. Tests: `tests/ui/typeck/unreachable_after_match/` (no diagnostic for the false-positive forms; still exactly one
   `AX_TYPE_UNREACHABLE` when all arms diverge) and `tests/run/unreachable_after_match/` (`modes: interp native`, the
   statement after the match runs, exact stdout; one async variant).

## Acceptance
- [ ] New tests pass; `tests/ui/typeck/**`, `tests/typeck/**`, `tests/run/**`, `tests/run/async/**` pass; stage-2 fixed
      point holds.
- [ ] Report with an exact `## Files changed`.

## Notes
- Depends on T461b only because both edit `compiler/types/typeck.ax`.

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
