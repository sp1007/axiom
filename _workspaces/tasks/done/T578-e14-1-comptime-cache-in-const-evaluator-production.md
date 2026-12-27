---
id: T578
title: E14.1 — Comptime result cache wired into the const evaluator (REQ-CTM-041 in production)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T552, T553, T558, T558a]
priority: 176
status: done
attempts: 1
paths: [compiler/interp_opt/session.ax, compiler/driver/ctm_cache.ax, compiler/driver/pipeline.ax, compiler/driver/opts.ax, compiler/driver/stages/frontend.ax, compiler/driver/stages/inspect.ax, compiler/driver/stages/build.ax, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py, tests/run/comptime_cache, tests/driver/comptime_cache]
locks: []
spec: [spec/SPEC-60-comptime-2-0.md, spec/decisions/ADR-0062-if-comptime-surface.md, tasks/0346, tasks/0509]
covers: [REQ-CTM-041]
started: 2026-12-27 13:09:01
finished: 2026-12-27 21:32:38
---
# T578 — E14.1 — Comptime result cache wired into the const evaluator (REQ-CTM-041 in production)

## Goal
Make `compiler.driver.ctm_cache` (delivered as a library by T553) actually serve comptime evaluations in the shipped
compiler: the const evaluator in `compiler/interp_opt/session.ax` consults the SPEC-60 AXS-CTM-022 cache before
evaluating a `const` / `comptime fn` / `comptime { }` / `static` initializer, and stores the lifted result after a
fresh evaluation. A cache hit must be byte-identical (value and diagnostics) to a fresh run (ADR-0062 D3).

## Scope
- In `session.ax` (T552 file; now owned here): compute the `CtmKeyParts` for each worklist item evaluated into
  `thir.symbol_consts` (compiler version, target triple + features, safety profile, callee MIR digest, type-universe
  digest, transitive dependency digest, canonical arguments, capability policy, declared external inputs), call
  `ctm_cache_lookup`, decode with `ctm_decode_const_value` on a hit, otherwise evaluate and `ctm_cache_store`
  (`ctm_encode_const_value`). Values the codec rejects (still pointing into comptime allocation state) are simply not
  cached. A decode failure or checksum failure is a miss, never a wrong value.
- Transitive dependency tracking: an item that reads other consts/comptime fns hashes their digests (order independent,
  de-duplicated, `ctm_set_*`); a change to any of them, to the target, to a capability policy or to a declared external
  input (`env`, embedded file) must change the key.
- Cache scope: per-session in-memory cache always on for `check`/`build`/`run`/`inspect`; optional persistent image
  through a driver option `--comptime-cache=<dir>` (and the `AXIOM_COMPTIME_CACHE` environment variable) using
  `ctm_cache_serialize` / `ctm_cache_deserialize`; a damaged image is rejected as a whole and recomputed. Option parsing
  lives in `compiler/driver/opts.ax`; keep the pipeline edit to the single hook point (locked file, minimal diff).
- Observability: a counter line printed by `inspect --emit=comptime-stats` (hits, misses, stores, uncacheable, rejected)
  so tests can prove the cache was used.
- Bundles: add `compiler.driver.ctm_cache` (and the modules it imports that are not yet listed) to the module lists of
  `tests/selfhost/driver/gen_driver_tests.py` and `tests/selfhost/interp_opt/gen_interp_opt_tests.py` (generator inputs;
  never edit or list generated bundles). Remove the now-redundant live-probe-only coverage gap noted in the T553 report.

## Acceptance
- [ ] `tests/run/comptime_cache`: a program with a `comptime fn` table, `const` and `static` initializers builds twice with
  `--comptime-cache=<tmp>`; the second build reports hits > 0 in `inspect --emit=comptime-stats`, the produced `.exe` /
  `--interp` stdout is byte-identical to the uncached build (interp, native, native-O1 legs, exact `stdout:`/`exit:`).
- [ ] Invalidation tests (each: edit one input, rebuild, expect a miss for exactly the dependent items and the new value):
  a transitive callee body, a `const` it reads, the target feature set, the safety profile, a declared `env` external input,
  the capability policy. An unrelated item stays a hit.
- [ ] Corruption tests: flipped byte in one entry of the on-disk image -> that entry is a miss and the result is still
  correct; truncated or bad-magic image -> rejected as a whole, build correct, `rejected` counter 1.
- [ ] A diagnostics case: an item that fails with `AX_CTM_PANIC` / `AX_CTM_STEP_LIMIT` yields the same diagnostic with and
  without a warm cache (failures are never cached as values).
- [ ] Mutation proof in the QA report: disabling the dependency digest in the key makes the invalidation test fail.
- [ ] Self-host fixed point (`build_axiomc.py --stage 3 --opt both`) holds with the hook in the compiler itself;
  `selfhost/driver` and `selfhost/interp_opt` bundles include `ctm_cache` and pass.
- [ ] Full test suite passes in the snapshot (`axiomc2.exe`); report `_workspaces/reports/T578-report.md` with exact
  `## Files changed`.

## Out of scope
- Parallel comptime evaluation (`ACOMP2-86`); distributed/remote cache.
- PE specialisation (`compiler/opt`), `if comptime` syntax (T579, T580, T581).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14. Follow-up 1 of `_workspaces/reports/T553-qa.md`; decisions in ADR-0062.
- `locks:` files are not copied into the snapshot unless moved to `paths:` first; if the pipeline hook or the option
  parsing needs more than a few lines, move `compiler/driver/pipeline.ax` / `opts.ax` into `paths:` before `start`
  (T499m splits `pipeline.ax` into `compiler/driver/stages/`; edit wherever the const-evaluation call now lives).
- Canonical syntax (`axiom-syntax`): `=` binding, `.` paths.

## Log
- 2026-12-17 created by architect (T553 follow-up, ADR-0062)
- 2026-12-22 architect (unblock-T558 cycle 2, ADR-0066): depends += T558, whose uncommitted edits are in files this task also owns or locks
- 2026-12-22 architect (unblock-T558a, ADR-0067): depends += T558a (T558a's finished edits are uncommitted in files this task also owns or locks)
- 2026-12-27 13:09:01 started (attempt 1) T578-impl
- 2026-12-27 21:32:38 accepted by QA -> done
