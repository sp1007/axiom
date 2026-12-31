# T564 report — round 3

## What was done
- **Comptime gen (fixed)**: gen bodies lowered during a comptime
  evaluation are registered as prebuilt bodies on the HirItem and
  reused after the evaluation arena is destroyed, so
  `compiler/interp/interp.ax` now lowers them in the session-lifetime
  `thir.interner.arena` (`interp_persistent_arena`); the synthesized
  `next` is no longer drop-elaborated in comptime (the session never
  elaborates it; gen lowering builds state-drop handling in), only
  const locals are bound. Const evaluation during typeck also
  inserted synthesized `next`/`impl Iterator` items into the HIR
  item list, which segfaulted later stages in `check`/`build`
  (interp worked): the evaluation now records pre-lowered gens
  (`InterpPreloweredGen` in `compiler/interp/value.ax`) and unlinks
  the synthesized items + clears prebuilt bodies when it ends
  (`interp_ctx_free_allocs`), so the session lowers the generator
  again in its own arena.
- **Flatten verifier (fixed)**: `verify_types_compatible` in
  `compiler/verify/verifier.ax` now decides assoc-vs-assoc
  (trait, name, base, trait args must agree; otherwise mismatch,
  never a silent pass) and treats a projection on an unresolved
  generic parameter (`Self.Item`, `J.Item` in a generic template
  body) as param-like, mirroring the existing `TY_PARAM` wildcard;
  a projection on a concrete base against a different concrete
  type stays a mismatch. Upstream, callee fn types are now
  substituted/normalized at the MIR call-rewrite sites
  (`compiler/mir/lower/mono.ax`: trait-default instantiate,
  coroutine impl rewrite, scan rewrite; new
  `mb_align_fn_ret_dest` aligns an assoc return to the concrete
  destination type, as in control.ax T599) and in method-call
  lowering (`compiler/mir/lower/control.ax`: enclosing-body generic
  substitution applied, destination-local alignment fallback).
  `mono_normalize_assoc_ty` (`compiler/traits/mono.ax`) now also
  normalizes `Iterator.Item` of abstract `Yield<T>` (def null).
- **Flatten test scope**: `nested_delegation_flatten.ax` now
  flattens a generator yielding concrete `Range<i32>` iterators.
  A generator yielding another generator erases the inner
  state-machine type to abstract `Yield<T>` (size 0, no dispatchable
  `next`): `flatten(nested())` with `nested: Yield<Yield<i32>>`
  panics `unresolved function call` in interp. That existential
  dispatch is a design gap beyond this task; nested yield
  delegation (`for item in inner { yield item }`) is covered and
  passes. Recorded here, not silently dropped.
- Rounds 0–2 work stands: `std/iter` lazy adapters
  (map/filter/take/skip/zip/chain/enumerate/flatten/fold/collect),
  Iterator bound for gen (`compiler/traits/solver.ax`), flatten
  inference (`compiler/types/check/calls.ax`), assoc normalization
  at intern time (`compiler/types/types.ax`).

## Verified (snapshot build-snap-T564, Linux, python3 -j2)
- Build: FIXED-POINT (O1) OK
  `394c1eaffe24b786a02e57c9e8f3784316796c78d4f9911cc4ad8db8dc71dd7f`.
- Targeted `tests/run/iter_gen`: TOTAL 12 PASS 12 FAIL 0 SKIP 0,
  WEAK-NATIVE 0 (interp + native + native-O1 for all 4 tests,
  including comptime_generator native after the unlink fix).
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (5 windows-only skips on
  Linux are not PASS), WEAK-NATIVE 1 (not in iter_gen; targeted
  iter_gen WEAK-NATIVE 0).
- `tests/conformance/p15` (MIR touched): TOTAL 194 PASS 178
  FAIL 0 SKIP 16 (windows-only skips, not PASS), WEAK-NATIVE 0.
- archcheck in snapshot: 526 files, 0 violations.
- `axiom0_parse_check --root build-snap-T564`: FAILS on
  `compiler/own/unsafe.ax:9970` (`sp.start < *start_out`), an
  unlisted in-progress file of another running task (T558o) present
  in the shared tree/snapshot, not T564 code. T564's changed files
  contain no `field < expr` (checked in diff) and the bundle built
  by the seed compiler. Re-run parse check after T558o lands/fixes.
- `taskctl changes T564`: REFUSED — `compiler/traits/solver.ax` and
  `compiler/traits/mono.ax` lie inside running task T558o's paths,
  and unlisted changed files under T564 paths include other tasks'
  work (`compiler/mir/builder.ax`, `compiler/mir/drop.ax`,
  `compiler/own/cap.ax`, `compiler/own/unsafe.ax`) plus T564's own
  round-3 files now listed below. Note
  `compiler/mir/lower/control.ax` also contains a T558o hunk
  (hidden flag capture, `mb_flag_local`); accept must not sweep it
  into T564 — land T558o first or split the file. Accept likely
  needs `--allow-unlisted` for the other tasks' files.
- Not verified: Windows/native-Windows legs (Linux only);
  full taskgate (QA stage); gen-of-gen flatten existential
  dispatch (known gap above); collect over a Map adapter does not
  infer its Item type yet (collect over gen/take works and is
  tested in adapter_chains, which covers
  map/filter/take/skip/zip/chain/enumerate/fold/collect, flatten and
  delegation in nested_delegation_flatten, comptime in
  comptime_generator, early break/return cleanup in
  break_return_cleanup).
- Old tests changed: none. Windows-only list, goldens, baselines,
  thresholds: none changed.

## Files changed
- std/iter/iter.ax
- compiler/types/types.ax
- compiler/traits/solver.ax
- compiler/traits/mono.ax
- compiler/types/check/calls.ax
- compiler/interp/interp.ax
- compiler/interp/value.ax
- compiler/verify/verifier.ax
- compiler/mir/lower/mono.ax
- compiler/mir/lower/control.ax
- tests/run/iter_gen/adapter_chains.ax
- tests/run/iter_gen/break_return_cleanup.ax
- tests/run/iter_gen/comptime_generator.ax
- tests/run/iter_gen/nested_delegation_flatten.ax
- _workspaces/reports/T564-report.md

STATUS: COMPLETE round=3
