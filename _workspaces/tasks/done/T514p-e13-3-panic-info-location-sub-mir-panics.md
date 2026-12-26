---
id: T514p
title: E13.3 polish — PanicInfo message and file/line/col for panics raised below MIR (LIR SIMD checks, drop and async glue)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T514c, T558a]
priority: 12
status: done
attempts: 1
paths: [compiler/lir, compiler/mir/drop.ax, compiler/mir/async_lower.ax, compiler/target/x64/isel.ax, tests/link/freestanding_panic_info_glue]
locks: [compiler/types/types.ax, compiler/driver/pipeline.ax]
spec: [spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, spec/decisions/ADR-0004-self-host-subset-additions.md, 0143, tasks/0359]
covers: [REQ-OWNER-011, REQ-RT-018]
started: 2026-12-26 16:23:24
unblocks: 1
finished: 2026-12-26 17:41:56
---
# T514p — `PanicInfo` for sub-MIR panic sites

## Goal
In a freestanding/kernel image with a user `@panic_handler`, the panics that T514c left on the T513 `axiom_panic`
thunk also hand the handler a `PanicInfo` with the real message and the 1-based `file:line:col` of the source
construct that caused them (SPEC-52 AXS-FRE-011 item 3, ADR-0058 D3). These are the SIMD checks emitted directly in
LIR (`lb_emit_simd_assert`) and the asserts built by `compiler/mir/drop.ax` and `compiler/mir/async_lower.ax`.
Today they pass the message only, with an empty file and zero line/col (T514c report §Follow-ups).

## Scope
- `SourceDatabase` plumbing (layer-compliant, zero signature churn):
  - In `compiler/types/types.ax`, add `pub source_db: *const u8` (opaque `*const SourceDatabase`, initialized to
    `0 as *const u8` in `type_interner_init`) to `TypeInterner` beside `pub fixed_unhosted: bool`. Using `*const u8`
    adds no new import to `compiler/types/types.ax`, complies with `INV-LAYER-001..005`, and avoids changing selfhost
    bundle generators (`tests/selfhost/isel/gen_isel_tests.py`, `tests/selfhost/types/gen_types_tests.py`) that bundle
    `compiler.types.types` without `compiler.source.manager`.
  - In `compiler/driver/pipeline.ax`, set `ctx.thir.interner.source_db` in `pipe_sync_fixed_unhosted` beside
    `fixed_unhosted` (using `ptr_from_mut(mut_view(ctx.sess.source_db)) as *const u8` or `address_of`).
  - Consumers (`compiler/mir/async_lower.ax` via `(*thir).interner.source_db as *const SourceDatabase`,
    `compiler/lir/builder.ax` via `(*b.interner).source_db as *const SourceDatabase`) guard against null (for
    standalone unit tests) and resolve spans via `source_db_path` / `source_db_line_col` (rewriting `\` to `/`,
    matching T514c).
- Choose one of the two approaches below and record the choice in the report:
  - Route the sites through T514c's MIR panic-descriptor lowering (or emit the equivalent direct call to the user
    `@panic_handler` with a stack-allocated `PanicInfo { message, file, line, col }` local/slot), the preferred
    approach for `compiler/mir/async_lower.ax` (and `compiler/mir/drop.ax` if any panic/assert site exists) and
    `compiler/lir/builder.ax` (`lb_emit_simd_assert`).
  - Give the thunk a `PanicInfo` pointer argument built from a constant `.rdata` descriptor (ADR-0004) at the LIR
    site, for the LIR SIMD checks.
- Location: the span of the source expression or statement the check belongs to. For glue with no user
  expression, use the span of the owning `let` / scope end (drop) or of the `await` / async `fn` item (async).
  Never use a zero location when a span exists. Messages are the fixed texts of SPEC-52 / T514c.
- No heap (REQ-RT-018). Hosted images keep `axiom_panic(ptr, len)` and the T538 hook slot unchanged.

## Acceptance
- [ ] `tests/link/freestanding_panic_info_glue/`: freestanding programs whose handler formats `PanicInfo` with
  `std.core.fmt.BufWriter`, compares it byte for byte with the expected `message file:line:col`, and exits with a
  distinct code per site kind. Cover one LIR SIMD check, one drop-glue assert and one async-glue assert, if each
  is reachable from a freestanding program. A kind that is not reachable is listed in the report with the reason.
  Native only (`modes: native`), exact `exit:`.
- [ ] `tests/link/freestanding`, `tests/link/freestanding_panic_info`, `tests/std/freestanding_core`,
  `tests/run/simd`, `tests/lir`, `tests/run/drop`, `tests/run/async` (or the async run group in use),
  `run/panic_hook_slot`, and the selfhost groups `lir`, `isel`, `mir`, `drop` pass.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T514p-report.md` with an exact `## Files changed`.

## Out of scope
- Hosted panic output format; unwinding; changes to the `@panic_handler` signature.

## Notes
- Low priority E13.3 polish. REQ-OWNER-011 (a kernel's panic screen) is already met for user-visible panics by
  T514c.
- `compiler/mir/drop.ax` and `compiler/mir/async_lower.ax` are listed as files rather than as all of
  `compiler/mir`, so the task does not collide with `compiler/mir/builder.ax` (T514m).

## Log
- 2026-12-10 created by architect (triage of T514c report §Follow-ups, advisory while T514c is in its gate)
- 2026-12-14 05:03:06 started (attempt 1) T514p-impl
- 2026-12-14 05:07:11 block: SourceDatabase is not reachable in compiler/lir or compiler/mir/async_lower.ax; needs compiler/types/types.ax and compiler/driver/pipeline.ax (or session plumbing) in paths/locks
- 2026-12-14 05:09:35 unblocked (cycle 1) 
- 2026-12-22 architect (unblock-T558 cycle 2, ADR-0066): depends += T558a (memory-safety fix that owns `compiler/types/types.ax`)
- 2026-12-26 orchestrator: priority -> 12 (owner request: close near-complete P13 phase early)
- 2026-12-26 16:23:24 started (attempt 1) T514p-impl
- 2026-12-26 17:41:56 accepted by QA -> done
