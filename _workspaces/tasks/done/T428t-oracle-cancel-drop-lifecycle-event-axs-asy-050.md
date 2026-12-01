---
id: T428t
title: Oracle — record the SPEC-33 AXS-ASY-050 `CANCEL_DROP` lifecycle event on the coroutine drop glue and reject a poll after it
phase: P11-concurrency-async
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: []
priority: 40
status: done
attempts: 1
timeout_min: 240
paths: [tests/run/async/oracle_cancel_drop]
locks: [compiler/interp]
spec: [spec/SPEC-33-async.md, spec/decisions/ADR-0050-async-address-observable-locals-in-place.md]
covers: [REQ-ASY-059, REQ-ASY-060]
started: 2026-12-01 05:42:53
finished: 2026-12-01 09:59:22
---
# T428t — `CANCEL_DROP` is a real oracle event

## Why
`_workspaces/reports/T428k-qa.md` Follow-ups. SPEC-33 AXS-ASY-050 lists `CANCEL_DROP fut=<id> fn=<name> state=<tag>`:
`Drop.drop` invoked on a future whose `state_tag` is `0` (UNPOLLED) or `1..N` (SUSPENDED_k); after it, any `POLL` of
that `fut_id` is a deterministic poll-after-completion panic. The oracle never recorded it: the `CANCEL_DROP` lines
checked by `tests/run/async/oracle_trace/*` are printed by user code (`std/future/mod.ax: trace_cancel_drop`), and the
old `0xFFFFFFFE`-store heuristic (removed by T428k) only fired on `STATE_PANICKED` stores. `InterpAsyncFut.is_cancelled`
(`compiler/interp/value.ax`) was kept for this task.

## Scope
1. Hook: when the interpreter enters the state-driven drop glue of an `async` state machine (`drop_expand_coroutine`
   output for `__AsyncState_f`), read `state_tag` at its real offset (as T428k's poll entry does) and, for `0` or
   `1..N`, record `CANCEL_DROP` for that `fut_id` and set `is_cancelled`. Preferred design: identify the glue in the
   oracle from MIR metadata it already has (body kind / drop-glue owner type), with **no change to MIR lowering or
   native codegen**. If that is impossible, a no-op marker emitted by `compiler/mir/drop.ax` is acceptable, provided
   native output and `inspect --emit=async-layout` are unchanged — say which in the report.
2. A later poll of the same instance (same host address, `is_cancelled`) panics with the poll-after-completion message
   / `AX_ASYNC_POLL_AFTER_COMPLETE` path; a new instance at a reused address is still a new `fut_id` (T428k rule).
3. If the oracle has an event trace output (check `compiler/interp` and the driver for one), the event appears there in
   the SPEC-33 format; otherwise document where it is recorded.
4. Tests in `tests/run/async/oracle_cancel_drop/`: drop while UNPOLLED, drop while SUSPENDED at two different await
   points (each with owned guards dropped exactly once, reverse declaration order), drop after COMPLETE (no event),
   poll after cancel via an unsafe re-poll → interp panic. `modes: interp native` where native behaviour is defined.

## Acceptance
- [ ] New tests pass; existing `tests/run/async/**`, `tests/ui/async/**`, `tests/conformance/p11/**` pass (including
      `poll_after_cancelled_panic.ax`, `async_poll_cancelled_panic.ax`, `oracle_determinism/interp_repeat.test`).
- [ ] Native output unchanged for every async test; stage-2 fixed point holds.
- [ ] Report with an exact `## Files changed`.

## Out of scope
- Removing `std/future/mod.ax: trace_cancel_drop` (user-level tracing stays).

## Log
- 2026-11-30 created by architect (`_workspaces/reports/triage-2026-11-30-followups.md`)
- 2026-12-01 05:42:53 started (attempt 1) 
- 2026-12-01 09:59:22 accepted by QA -> done
