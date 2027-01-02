# T799v report — `-O1` build scaling ratio

Recovery round 0: the WIP already in the tree was kept and verified; no new
code was written in this round.

## What was quadratic

Two whole-program scans per item, both in the build phase:

1. `compiler/mir/drop.ax` — `drop_collect_flag_adopts` found a closure body's
   closure type by scanning every interned type for every body
   (bodies x types). Now a per-compile open-addressing index in
   `DropNeedsCache` maps a closure body's symbol to the first interned
   closure type with that `fn_sym`; lookups fold in types interned since the
   last fold (id order, so the first type a full scan would find is kept),
   a recorded "no closure type" is replaced when one is interned later, and
   `compiler/mir/builder.ax` reports the one `fn_sym` rebind
   (`mb_bind_closure_mono_in_ty`, lifted symbol -> mono instance) through
   `drop_closure_ty_fn_sym_changed` so the index stays exact. Without a
   cache (synthetic THIR) the original full scan is used.
2. `compiler/backend/session.ax` — `backend_emit_const_tables_ex`
   deduplicated const symbols by scanning every symbol collected so far per
   const local (const locals x distinct consts). Now a hash set; `syms`
   keeps first-seen order, so emitted tables are unchanged.

## Measurement table

`build --time-passes -O1`, generated program of
`tests/perf/build_scaling/build_scaling.py`, one run each, seconds.
HEAD column: the seed compiler that built stage A; WIP column: the compiler
built from this tree (`build/dir_seed_A_O1/axiomc_A` in the snapshot).
The generated program has no closures, so the drop index shows up mainly on
closure-heavy inputs (the compiler bundle itself); the const dedup is in
`consts`.

| pass | HEAD 150 | HEAD 600 | HEAD 1200 | WIP 150 | WIP 600 | WIP 1200 |
|---|---|---|---|---|---|---|
| build | 0.4191 | 1.6636 | 3.4779 | 0.4172 | 1.6590 | 3.3778 |
| mir_build | 0.0764 | 0.3195 | 0.6890 | 0.0777 | 0.3355 | 0.6580 |
| mir_drop | 0.0228 | 0.0968 | 0.2070 | 0.0229 | 0.1002 | 0.1910 |
| mir_opt | 0.0073 | 0.0286 | 0.0606 | 0.0070 | 0.0297 | 0.0557 |
| collect | 0.0317 | 0.1492 | 0.3518 | 0.0315 | 0.1415 | 0.3235 |
| consts | 0.0009 | 0.0088 | 0.0239 | 0.0009 | 0.0089 | 0.0238 |
| lir | 0.0514 | 0.2088 | 0.4226 | 0.0556 | 0.2070 | 0.4161 |
| isel | 0.0945 | 0.3135 | 0.6303 | 0.0826 | 0.3058 | 0.6269 |
| frame | 0.0711 | 0.2825 | 0.5678 | 0.0736 | 0.2756 | 0.5491 |
| mverify | 0.0192 | 0.0766 | 0.1525 | 0.0201 | 0.0771 | 0.1522 |
| encode | 0.0256 | 0.1033 | 0.2151 | 0.0268 | 0.1019 | 0.2296 |

No `time-build:` sub-timer grows more than ~4.2x for 4x input at either
compiler on this shape today (the ratio failure in the task was measured at
an older HEAD); the two scans above are the remaining bodies-x-types and
const-locals-x-symbols terms, removed so closure/const-heavy inputs keep
the same margin. `-O0` margin: ratio 4.05-4.07 over 3 runs (below), frame
is the largest sub-timer and scales 4.11x for 4x input.

## Verification (snapshot `build-snap-T799v`, Linux, `-j 2`)

- `FIXED-POINT (O1) OK` sha256 `860a7809ca9d2a7c…`, axiomc 8843312 bytes
  (build waited for RAM under parallel load; stage peaks ~940 MB).
- `perf/build_scaling` targeted: TOTAL 4 PASS 4 FAIL 0, WEAK-NATIVE 0.
- 3 solo runs each, `build_scaling.py` with the fixed-point compiler:
  O1 ratios 4.02 / 4.19 / 4.21 (build(600) min 1.668 / 1.663 / 1.673 s,
  not slower than HEAD's 1.674 s), frame/ir 0.54 / 0.53 / 0.52,
  (frame+isel)/ir 1.13 / 1.11 / 1.10; O0 ratios 4.07 / 4.05 / 4.07.
  All `OK build scaling`.
- `run/closure ui/closure`: TOTAL 661 PASS 564 FAIL 1 SKIP 96
  windows-only; the one FAIL (`ui/closure_nested_capture/
  recapture_operand_mir.ax`, type#52 vs golden type#50) reproduces with
  the HEAD seed compiler, so it is pre-existing, not this change.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 windows-only, WEAK-NATIVE 0.
- archcheck: 534 files, 0 violations. `axiom0_parse_check` OK.
- `_workspaces/baseline-failures.txt` has no `build_scaling` line at HEAD,
  so there is nothing to remove.

## Not verified

- Windows leg / `axiom0 build` on the bundle (CI decides).
- Loaded-machine run of `build_scaling.test` (full suite or `-j 4` beside
  a build): the runs above were solo, though the VM had parallel load
  during the fixed-point build; QA gate to confirm.
- a64bc7c4 comparison from the task scope (compiler not at hand); HEAD
  seed used instead.

## Files changed

- compiler/backend/session.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- _workspaces/reports/T799v-report.md

STATUS: COMPLETE round=0
