# T799f report — smaller repeated lookups

## What the parked patch looks like against HEAD 37ad4898

`_workspaces/parked/T799/fix2.patch` (against 2026-12-24) no longer applies as written; its four
lookups are in three different states:

1. `check_intrinsic_hir` (`compiler/types/check/items.ax`, in paths): already done at HEAD.
   `tc_fn_is_intrinsic_decl` (intrinsic or host-lang attribute) guards the
   `find_orig_impl_member` walk, with the comment "The attribute first: the search walks all
   impls" — the same change fix2 made. Nothing to do.
2. `find_fn_item_by_sym` (`compiler/typeck_traits/session.ax`, in paths): still a linear walk
   per lookup. Applied fix2's index here (below).
3. `pipe_check_spawn_send` / `pipe_is_impl_fn_clone` and `pipe_pe_try_call`: moved out of
   `compiler/driver/pipeline.ax` by the ADR-0054 D3 split into
   `compiler/driver/stages/frontend.ax` (line 3607/3674) and
   `compiler/driver/stages/objemit.ax` (line 834), neither in `paths:`. `PipelineCtx`,
   `pipeline_ctx_init` and `pipeline_ctx_free` are still in `pipeline.ax`, so the
   `pe_callees` field/init/free half is in paths but has no user without the objemit half.
   I reviewed both hunks against the current code and they are still correct as written:
   - spawn: collecting impl-member body addresses once and testing membership is the same
     predicate as the per-function walk (null body: not inserted, lookup misses, and the
     caller skips a null block either way).
   - pe: early return when no top-level function with that symbol has a `comptime`
     parameter; the original scan then either finds no item, a non-function, or a function
     whose `ct_mask` is 0 — all return false. Duplicate symbols still resolve to the first
     item in the unchanged scan.

## Applied in paths: `find_fn_item_by_sym` index

`mono_collect_thir_substs` builds a `PtrItemMap` symbol -> first function item once
(top level, impl and trait members, file order, insert only when absent, symbol 0 skipped —
the same first match and the same null for symbol 0 as the old walk), looks up in it, and
frees it. No new struct fields, so no first-field cast trap.

## Measurements (Linux, this VM, snapshot build-snap-T799f)

Baseline compiler built at HEAD: sha256 `cf0804c5…`, stage-3 FIXED-POINT (O1) OK.
New compiler: sha256 `b96148ab…`, stage-3 FIXED-POINT (O1) OK (76.5/77.2 s stages).
Both compile the current self-build bundle at `-O1 --time-passes`, three alternating runs
each; machine noise is visible in `build`, `typeck` is consistent:

| run | compiler | wall s | typeck s | own s | build s |
|-----|----------|--------|----------|-------|---------|
| 1 | before | 77.28 | 8.03 | 20.31 | 42.35 |
| 1 | after  | 74.20 | 5.72 | 19.96 | 41.37 |
| 2 | before | 77.87 | 7.78 | 20.99 | 42.31 |
| 2 | after  | 78.91 | 6.36 | 20.80 | 45.35 |
| 3 | before | 80.53 | 8.21 | 21.35 | 44.76 |
| 3 | after  | 75.45 | 5.73 | 19.87 | 43.42 |

Min typeck 7.78 -> 5.72 s (-26%); min wall 77.28 -> 74.20 s. This is only the session.ax
lookup; fix2's own/own+build gains need the two out-of-paths hunks.
Bundle output byte-identical (7,941,496 bytes, `cmp` clean); `examples/json_fmt` identical
at `-O0` (197,352 bytes) and `-O1` (58,088 bytes).

## Tests

- Targeted `perf/typeck_scaling` with the new compiler: TOTAL 29 PASS 28 FAIL 1 — the one
  failure, `qa_linux_first_error.test`, fails identically with the baseline compiler and is
  already in `_workspaces/baseline-failures.txt` (fixture-regen:yield-now-on-linux, T799u).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. archcheck: 511 files, 0 violations.
  harness_check: OK.
- First-match test for the indexed lookup: duplicate symbols cannot be produced from source
  (each declaration gets its own SymbolId; the duplicate case is the impl-clone sharing a
  body, covered by the spawn hunk's existing tests once paths allow it). The index preserves
  first match by construction (insert only when absent, same traversal order).

## Round 1: the two driver lookups

Architect extended paths with `compiler/driver/stages/frontend.ax` and `objemit.ax`.
Applied the two reviewed hunks, adapted to the split files:

- `pipe_check_spawn_send` (frontend.ax): `pipe_collect_impl_fn_bodies` collects impl-member
  body addresses into a `PtrU32Map` once; membership replaces the per-function
  `pipe_is_impl_fn_clone` walk. Same predicate: a top-level function is skipped iff some impl
  member shares its non-null body; a null body is never inserted and the caller skips a null
  block either way.
- `pipe_pe_try_call` (objemit.ax + `pe_callees` field/init/free in pipeline.ax): symbols of
  top-level functions with a `comptime` parameter are collected on first use; a call whose
  symbol is absent returns false without walking all items. The unchanged scan still resolves
  duplicate symbols to the first item, and every early-return case (no item, non-function,
  `ct_mask == 0`) already returned false.

New compiler sha256 `2057612a…`, stage-3 FIXED-POINT (O1) OK in the snapshot
(seed-A 75.95 s with the old compiler, stage2 49.31 s, stage3 48.91 s, peak ~851 MB).

### Measurements, complete change (snapshot, bundle at `-O1 --time-passes`, alternating)

| run | compiler | wall s | typeck s | own s |
|-----|----------|--------|----------|-------|
| 1 | before | 102.99 | 7.56 | 25.74 |
| 1 | after  | 56.88 | 8.84 | 15.63 |
| 2 | before | 77.29 | 7.83 | 21.40 |
| 2 | after  | 47.95 | 5.78 | 13.04 |
| 3 | before | 77.58 | 7.58 | 21.00 |
| 3 | after  | 48.57 | 5.86 | 12.95 |

Run 1 was machine-loaded; mins are the honest comparison: wall 77.29 -> 47.95 s (-38%),
typeck 7.56 -> 5.78 s, own 21.00 -> 12.95 s. Bundle output byte-identical
(7,941,552 bytes, `cmp` clean).

### Crash of 2026-12-24

No crash anywhere in round 0/1: three stage-3 builds, nine alternating bundle compiles and
the full targeted suites all exited cleanly, plus ten consecutive `json_fmt` builds exit 0.
Under a 256 MB virtual-memory limit (`ulimit -v 262144`) the new compiler still builds
`json_fmt` cleanly (exit 0). The 0xC0000005 was on Windows with commit memory exhausted;
nothing in the change adds an unbounded allocation (two hash maps, freed), and the Linux
evidence is consistent with a pure memory failure. Windows confirmation belongs to CI.

### Tests (round 1, snapshot, new compiler)

- `perf/typeck_scaling`: TOTAL 29 PASS 28 FAIL 1 — the same baseline
  `qa_linux_first_error.test` (T799u) as round 0.
- `run/async run/comptime`: TOTAL 356 PASS 319 FAIL 0 SKIP 37.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. archcheck: 511 files, 0 violations.

## Files changed
- compiler/typeck_traits/session.ax
- compiler/driver/pipeline.ax
- compiler/driver/stages/frontend.ax
- compiler/driver/stages/objemit.ax
- _workspaces/reports/T799f-report.md

STATUS: COMPLETE round=1
