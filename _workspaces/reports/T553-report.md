# T553 — E14.1: Partial evaluation, comptime specialization & dependency-tracked caching

## Summary
- **MIR partial evaluation (production, `-O1` build path).** A call to a free function whose `comptime` parameter receives a
  constant (a literal, a `const` item, or a local written exactly once by `= const`) is specialised at the call site: the
  callee MIR is rebuilt, copied into the caller with the constant substituted, and `opt_const_fold` / `opt_dce` /
  `opt_cfg_simplify` (+ the new single-definition constant propagation, iterated up to 4 rounds) decide the branches that
  depend only on the constant. Nested comptime recursion composes (`pow(x, n)` unfolds to straight-line code).
  Runtime traps are preserved by construction: every `assert` terminator and the statement order are cloned verbatim, so a
  trap on a path that survives specialisation still fires at run time and a trap on a path the constants rule out simply
  disappears with that path.
- **Global-state / synchronisation barriers (AGLOBAL-89..108).** A callee that touches `static` / thread-local storage, atomics,
  volatile accesses, inline asm or SIMD statements, owns a value with drop glue, has cleanup blocks / drop flags, or carries
  `constant_time` / `no_panic` / `ffi` attributes is never inlined (logged as `kept global-effect`, `kept owns-drop`,
  `kept cleanup`, `kept attr`). Budgets: <= 384 statements and <= 64 blocks per callee, <= 32 arguments, <= 2048 statements
  of growth per caller, <= 4 nested rounds.
- **`compiler.types.specialize` (new library).** Canonical specialisation keys (callee, type args, sorted comptime args,
  target features), 64-bit key hash, deterministic mangled names (`$s` + 16 hex), a deduplicating table with a per-function and
  a total budget.
- **`compiler.driver.ctm_cache` (new library).** The SPEC-60 AXS-CTM-022 cache: a 128-bit structural MIR digest (no spans,
  no addresses), the full `ComptimeCacheKey` (compiler version, target triple + features, safety profile, callee MIR,
  type-universe digest, transitive dependency digest (order independent, de-duplicated), canonical arguments, capability policy,
  external inputs), a self-contained lifted-value codec (rejects values that still point into comptime allocation state),
  a checksum-validated cache (a damaged entry is a miss, never a wrong value), `retain` for stale-entry eviction and an
  on-disk image (magic + per-entry checksum; a damaged image is rejected as a whole).
- **`--emit=specialize`** (`inspect`): prints, per function of the main file, `// fn <name>`, one `// pe: bb<N> call fn#<sym>
  specialised bound=<mask> comptime=<mask> stmts=<k>` or `... kept <reason>` line per candidate call, and the final MIR.
  This is the golden surface for `tests/mir/specialize`.

## Files changed
- compiler/opt/mod.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/driver/ctm_cache.ax
- compiler/types/specialize.ax
- tests/mir/specialize/spec_branch_fold.ax
- tests/mir/specialize/spec_branch_fold.test
- tests/mir/specialize/spec_barriers.ax
- tests/mir/specialize/spec_barriers.test
- tests/run/specialize/comptime_param_scale.ax
- tests/run/specialize/trap_preserved_taken.ax
- tests/run/specialize/trap_untaken_not_error.ax
- tests/run/specialize/global_effect_barrier.ax
- tests/run/specialize/drop_owner_callee.ax
- tests/run/specialize/specialize_cache_probe.ax.in
- tests/run/specialize/specialize_cache_oracle.py
- tests/run/specialize/specialize_cache_engine.test
- _workspaces/reports/T553-report.md

## Design and decisions (recorded, not asked)
1. **Inline-specialisation instead of clone symbols.** Cloning a callee needs a new symbol / `HirItem` per instance in the
   native pipeline (outside this task's paths). Copying the callee body into the call site gives the same constant folding
   without new symbols; `compiler.types.specialize` keeps the keyed-instance machinery ready for a clone-based follow-up.
   Eligibility is strict and conservative: free top-level non-generic `fn` (abi 0, not async / gen / comptime / naked /
   multiversion / target_feature), argument count == parameter count, at least one comptime parameter bound to a constant.
   Calls inside impl members and generic functions are not specialised.
2. **Where the hook lives.** The compiler bundle is a fixed module list (`tests/selfhost/driver/gen_driver_tests.py`, harness
   owned), so production wiring is in bundled files only (`compiler/opt/mod.ax`, `compiler/driver/pipeline.ax`,
   `compiler/driver/opts.ax`). It runs in `pipe_build_item_body` after the existing `-O1` passes (the build path runs drop
   elaboration before optimisation; the `emit=mir-opt` path in `interp_opt/session.ax` runs it the other way round and is not
   hooked). New files `specialize.ax` and `ctm_cache.ax` are validated by a live-engine probe (the `opt_ipa_devirt` pattern)
   because they are not in the bundle list.
3. **Branch syntax.** `if comptime (cond)` is not parsed (the parser accepts only `comptime { }` blocks and is outside this
   task). Tests use an ordinary `if` on a comptime parameter, which the specialiser decides identically.
4. **Unwind edges.** The callee's `assert` / `call` unwind placeholders become the caller call's real unwind target when it has
   one (cleanup runs on every edge), otherwise the remapped placeholder block, exactly as `inline_clone_callsite_in_mir` does.
5. **Constant propagation** (`opt_pe_const_propagate`) only forwards a local written exactly once by `local = const` into
   by-value operands; arguments, `static` / TLS / `const` locals, the return slot, locals borrowed mutably or written by a
   call / atomic / asm are never propagated.
6. **Cache key vs evaluator.** The const evaluator (`compiler/interp_opt/session.ax`, T552) is outside this task's paths; the
   cache is delivered as a library whose equivalence-to-a-fresh-run property is tested through a pure `fresh()` evaluator
   (hit == fresh value; changed key input == miss + recompute; corrupt entry == miss; corrupt image == rejected).

## Follow-ups (outside paths / harness owned)
- Add `compiler.types.specialize` and `compiler.driver.ctm_cache` to the bundle module lists
  (`tests/selfhost/driver/gen_driver_tests.py`) and call `ctm_cache_lookup` / `ctm_cache_store` from the const evaluation entry in
  `compiler/interp_opt/session.ax` (T552 file) to cache `symbol_consts` in production.
- Parser: `if comptime (cond)` surface syntax (AXS-CTM-020) is not accepted.
- `@inline(never)` is not honoured by the specialiser (it only checks the attributes listed above).
- Constant closure environments are covered only when the closure shim / fn constant is passed as an argument operand.
- Dead blocks left unreachable by folding are not compacted (`unreachable` stubs remain in the dump); harmless, and
  the goldens use `stdout-contains` so they do not depend on block numbering.

## Tests
- `tests/mir/specialize/spec_branch_fold.test`: `scale(x, 0)` and `scale(x, 3)` are specialised (`// pe: ... specialised
  bound=2 comptime=2`).
- `tests/mir/specialize/spec_barriers.test`: `static mut` callee -> `kept global-effect`; `Drop`-owning callee -> `kept
  owns-drop`; a plain callee with a division on an undecided branch is specialised.
- `tests/run/specialize/*.ax` (interp / native / native-O1, exact stdout + exit): comptime_param_scale (branch elimination,
  nested comptime recursion, constant folding of comptime args), trap_preserved_taken (exit 101 `panic: arithmetic overflow`
  after `before\n`), trap_untaken_not_error (division by zero and an overflowing product on a branch the constants rule out
  are neither reported nor executed), global_effect_barrier (shared counter order preserved), drop_owner_callee (drop runs once,
  at callee return).
- `tests/run/specialize/specialize_cache_engine.test`: live probe of both libraries at -O0 and -O1 — key canonicalisation
  (argument order, different constant / callee / index / feature / kind / type arg), table dedup + both budgets, deterministic
  mangled name, MIR digest (layout-insensitive, changes with a constant or an operator), every SPEC-60 key input invalidates the
  key, dependency digest order independence + de-duplication, value codec (round trip, truncation, `alloc_id != 0` rejected),
  cache hit == fresh value, external-input change == miss, image round trip, corrupt image / corrupt entry rejected, `retain`.

## Verification (snapshot build-snap-T553: HEAD + this change)
- Full chain build: axiom0 -> axiomc1 -> axiomc2 (O1) -> axiomc3 (O1): FIXED-POINT OK (sha256 1542df6b...), STAGE0-GUARD OK
  (no relocation-cap problem with the added code).
- `run/specialize` + `mir/specialize` with the fixed-point axiomc2: 18/18 PASS (interp, native, native-O1; WEAK-NATIVE 0).
- `comptime`, `static_items`, `link/dll/gnu_ld_run` groups: TOTAL 123, PASS 122, FAIL 0, SKIP 1.
- `archcheck`: 278 files, 0 violations.
- `taskgate.py --task T553` (660 ids planned: 11 own, 631 affected, 35 smoke) was started at -j 2 and interrupted by the
  coordinator request after 16 ids (all PASS, 0 FAIL; the first ids are the 100-1300 s selfhost/opt engines). The remaining
  ids were NOT run by the implementer: the QA gate must run the full per-task scope. A full-suite (`axtest` without filter)
  run was also started and stopped because it needs many hours at -j 2; it was not completed.

STATUS: COMPLETE round=0
