---
id: T583
title: E14.1 — Native relocation of `view<[T]>` fields in lifted const/static aggregates and `view(STATIC)` in initializers
phase: P14-comptime-2-0-reflection-genera
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T554]
priority: 175
status: done
attempts: 1
paths: [compiler/backend/session.ax, compiler/driver/pipeline.ax, compiler/interp_opt/session.ax, tests/run/comptime_native_views, tests/ui/comptime_native_views, tests/run/comptime_native/view_field_in_const_aggregate.ax]
locks: []
spec: [spec/SPEC-60-comptime-2-0.md, tasks/0509, tasks/0514]
covers: [REQ-CORE-2193, REQ-CORE-2305, REQ-CORE-2310, REQ-CORE-2339, REQ-CORE-2340]
started: 2026-12-21 13:52:02
finished: 2026-12-21 17:50:29
---
# T583 — E14.1 — Native relocation of `view<[T]>` fields in lifted const/static aggregates and `view(STATIC)` in initializers

## Goal
SPEC-60 AXS-CTM-011 rule 1 item 3 makes an immutable view (`view<E>`, `view<[E]>`, `Str`) liftable when its referent
is a `static`/`const` item or a promoted frozen `.rdata` buffer, and AXS-CTM-034 requires such pointers to be emitted
with `Addr64` relocations. Today (T554 report, "Blocker") a `view<[T]>` / `view<[Str]>` field inside a lifted
`const`/`static` aggregate keeps the interpreter's synthetic address natively: `len` is right, the first element access
segfaults. `view(STATIC_ITEM)` inside a `const`/`static` initializer is rejected with `AX_CONST_OVERFLOW` in both modes,
while `view(CONST_ITEM)` is accepted. Make native agree with the oracle for every liftable view.

## Scope
- `compiler/interp_opt/session.ax` (lifting, ~`out_res.val.agg_data`): evaluate `view(STATIC_ITEM)` (and nested
  `view(STATIC.field)` / sub-slices of it) in `const`/`static` initializers instead of rejecting it; for every view /
  `Str` slot of a lifted aggregate, report its target: (item id, byte offset) for a `const`/`static` item, or an anonymous
  frozen blob (bytes + alignment) for a promoted comptime buffer. A view to a dead comptime local or a `mut_view` stays
  `AX_CTM_RESOURCE_ESCAPE` (unchanged).
- `compiler/backend/session.ax` (next to `find_str_locations` / `find_agg_reloc_locations`) and the duplicate
  static/const emission in `compiler/driver/pipeline.ax`: walk the aggregate type for `view<[T]>` / `view<T>` slots
  (structs, arrays, tuples, enum payloads, nesting), emit a `RELOC_X86_64_64` at the data-pointer offset against the
  target item's symbol (+offset) or an anonymous `.rdata` blob, and keep the length slot as lifted. One shared helper,
  not two copies. LIR / x64 / COFF need no change (the relocation kind already exists).
- Address identity: a view into a `static` points at that static's single object (`view(S).ptr == &S[0]` at runtime);
  a view into a `const` may point at a materialized `.rdata` copy (dedup allowed, AGLOBAL-117).
- Tests `tests/run/comptime_native_views` (modes `interp native native-O1`, exact `// stdout:` / `// exit:`):
  the T554 repro (`struct S { v: view<[u16]>, k: u8 }` in `const` and `static`), `view<[Str]>` fields with non-ASCII text,
  arrays of structs with view fields, enum payloads holding views, a view to a sub-range of a table, a view field
  built by a `comptime fn`, `view(STATIC_ITEM)` in a `const` and a `static` initializer with address identity checked
  against the static, `-O0` vs `-O1` equality. Flip the `native-after: T583` test added by T554 to plain native.
- Negative tests `tests/ui/comptime_native_views`: `mut_view` field and view to a comptime local in a `const`
  initializer still give `AX_CTM_RESOURCE_ESCAPE`.

## Acceptance
- [ ] Every `tests/run/comptime_native_views` test passes in `interp`, `native` and `native-O1` with identical observable
  output; a mutation (relocation dropped) makes the native modes FAIL; `0 WEAK-NATIVE`.
- [ ] `view(STATIC_ITEM)` in initializers is accepted in both modes; no `AX_CONST_OVERFLOW` for it.
- [ ] `grep -rn "native-after: T583" tests` prints nothing at the end.
- [ ] T554's `tests/run/comptime_native` (incl. the placement oracle) and `tests/selfhost/interp_opt`,
  `tests/selfhost/backend` bundles still pass; self-host fixed point (`build_axiomc.py --stage 3 --opt both`) holds;
  full task gate passes in the snapshot.
- [ ] Report `_workspaces/reports/T583-report.md` with exact `## Files changed`.

## Out of scope
- Not emitting unreferenced user `comptime fn` bodies (dead code, SPEC-60 says "may"; not filed).
- `mut_view` lifting, TLS, reflection (E14.2), `embed_bytes` (T573, which builds on this task's blob relocation).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14. Classified TYPE A (SPEC-60 AXS-CTM-011/034 already normative); split from T554 by unblock-T554.
- `compiler/interp_opt/session.ax` is also in T578's `paths:` and `compiler/driver/pipeline.ax` is locked by
  T578/T579/T514p and owned by T499m: the scheduler serializes them; rebase on whichever lands first.
- If `tools/affected_map.txt` lacks `compiler/backend -> tests/run/comptime_native_views`, note it in the report
  (follow-up for the map owner) instead of editing it.
- Canonical syntax (`axiom-syntax`): `=` binding, `.` paths.

## Log
- 2026-12-17 created by architect (unblock-T554): view-field relocation split from T554
- 2026-12-21 13:52:02 started (attempt 1) T583-impl
- 2026-12-21 17:50:29 accepted by QA -> done
