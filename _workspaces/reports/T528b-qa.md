# T528b QA

## Round 0

Snapshot `build-snap-T528b`: HEAD 709647c5, `compiler/mir/builder.ax` identical to the main tree. Its `build/axiomc2.exe`
(sha256 30c4358f..) is usable: all 335 files of its inputs manifest match the snapshot sources.
"HEAD compiler" below is `build-snap-T651l/build/axiomc2.exe`; its manifest differs from HEAD only in three `std/fs`
files, and the same `--std-root` (the T528b snapshot) was used for both compilers.

### Checks

1. Defect at HEAD: reproduced. The HEAD compiler fails all three new run tests (`unresolved function call`,
   `AX_LINK_UNDEFINED_SYMBOL: bin_one`, `three_..`, `get_..`) and drops the placed function at 19 of 19 addresses.
2. More forms (interp, -O0, -O1; same values and exit codes with the change): hex, binary, underscore and suffixed
   literals; two `@align`, `@align` with `@export`, `@section`, `@inline`, `@intrinsic` (both orders); functions named
   `print_int`, `wrapping_add`, `size_of`, `heap_stats`, `futex_wait`, `sqrt` with only `@align`; trait impl methods,
   trait default bodies, generic impl methods, generic and async functions, a closure inside an aligned function,
   struct and static `@align`; `@lang(256)`, `@lang(0x1000)`, `@lang(0x100002400)` on ordinary functions.
   A package with the same function name `helper` in two modules: `42 63 42 203 4 7`, exit 11, in interp, -O0, -O1 and
   -O1 `--low-memory` (checked by hand, not added as a test).
   `@lang(9216)` on an ordinary function and `@intrinsic(4294967552)` / `@intrinsic(256)` on unknown names are
   rejected by `check` with `AX_TYPE_UNKNOWN_INTRINSIC`, the same before and after.
3. Std intrinsics and `@lang` items unchanged: `inspect --emit=mir` with both compilers over all 2010 `.ax` files of
   `tests/std` and `tests/run` (1934 dump with exit 0, 33522 bodies). 6 files differ: the 4 files of `attr_int_fn`
   (more bodies with the change, as intended) and two async oracles whose `type#N` numbers vary between runs of the
   same compiler (both compilers; 3 runs each share hashes), with equal body counts.
   Integer forms: `git grep` over `std compiler tests tools bootstrap` finds no `@lang(<integer>)` and no
   `@intrinsic(<integer>)`; std uses `@intrinsic` without arguments and `@lang("..")` strings. The only writer of an
   integer argument is `annotate_intrinsic_item` (`compiler/types/check/items.ax`): the packed
   `builtin_ty << 32 | code` of the function's own name, or `36 << 8`. The only other place that builds a `HirAttr` is
   `hir/lower.ax` (copies the source). Both forms are accepted by the new code, so the list is complete.
   A comparison of the MIR of the compiler's own bundle was started and stopped (more than 8 CPU minutes per
   compiler); it is not part of the evidence.
4. Placed functions, `--format bin --profile freestanding`, unreferenced `fn` with a marker static 0x40 below: present
   for all 14 addresses of the task and for 0x400, 0x2400, 0x200002400, 0x8000000000000800, 0xFFFFFFFF00000100
   (19/19; HEAD 0/19).
5. Mutations (compiler rebuilt from the mutated full bundle; run tests and the `intaddr` oracle):
   - M1, attribute-name gate removed: killed (all 4 run tests, 11 addresses).
   - M2, `@lang` accepts any decodable code: killed (`align_int_values`, `qa_forms`).
   - M3, `@lang` branch never matches: **survives** (4 run tests and `intaddr` pass). Also no difference in MIR body
     counts on 25 thread/sync programs, and a host intrinsic taken as a function value behaves the same (HEAD, change,
     M3). Direct calls never lower the intrinsic's item, so no program tried here observes the branch. It keeps the
     old behaviour; not a failure (note N1).
   - "Value cut to 32 bits" was not built. By reading the code, `qa_forms` (`@lang(0x100002400)`) would catch it in the
     `@lang` comparison; in the `@intrinsic` comparison it is not observable, because `check` rejects such a value on
     an unknown name and a known name is an intrinsic by its name anyway.
6. Gate: exit 0 (block below). archcheck 286 files, 0 violations; MEMGATE PASS (5 workloads); WEAK-NATIVE 0 in the
   task's own tests; `TOTAL 950 PASS 948 FAIL 0 SKIP 2 XFAIL 0` (the 2 skips require `axiom0-internal`). No load
   timeouts or crashes. A first gate run failed only on my three new test files (I wrote `native-O1` in `modes:`, which
   the runner rejects); fixed, the 4 files of `attr_int_fn` then passed 12/12 uncached, and the whole gate was rerun.
   `modes: interp native` includes the native-O1 variant, so the first acceptance item is met.
- Fixed point: `axiomc2_O1.exe` and `axiomc3_O1.exe` of the snapshot's `build/` have the same sha256 (30c4358f..).
- Native evidence: every touched run test compares a non-zero exit code and exact stdout; the HEAD compiler and M1
  make the native leg fail.
- Spec and scope: change inside the task's `paths:`; no `bootstrap/axiom0` edit; no new diagnostic.

### Findings

No blocking finding.

### Notes and follow-ups

- N1: the `@lang` branch of `mb_is_intrinsic_fn` (`compiler/mir/builder.ax`) has no test that can tell it is there
  (M3). The architect may keep it as a guard or remove it; no task is needed for T528b.
- N2 (older than this task): `inspect --emit=mir` numbers types differently from run to run for some async programs
  (`tests/run/async/oracle_cancel_drop/qa_nested_drop.ax`,
  `tests/run/async/oracle_determinism/ret_tuple_then_pass.ax`). This is output non-determinism; it deserves its own task.

## Files changed
- tests/run/attr_int_fn/qa_forms.ax
- tests/run/attr_int_fn/qa_intrinsic_attrs.ax
- tests/run/attr_int_fn/qa_trait_default.ax

## Gate evidence

### Gate block

### taskgate T528b (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T528b`, HEAD `709647c582cf`, compiler `D:/projects/compiler/new lang/build-snap-T528b/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 5.4 GB (0.8 x 6.8 GB available at start); peak reserved 1.3 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 9 file(s) (working tree of build-snap-T528b vs HEAD)
  - `_workspaces/reports/T528b-report.md`
  - `compiler/mir/builder.ax`
  - `tests/link/fixed_addr_image/qa_image_adversarial_oracle.py`
  - `tests/link/fixed_addr_image/qa_image_int_addr_fn.test`
  - `tests/link/fixed_addr_image/qa_image_low_addr_fn.test`
  - `tests/run/attr_int_fn/align_int_values.ax`
  - `tests/run/attr_int_fn/qa_forms.ax`
  - `tests/run/attr_int_fn/qa_intrinsic_attrs.ax`
  - `tests/run/attr_int_fn/qa_trait_default.ax`
- planned: 513 ids (own 13, affected 477, smoke 38; deduplicated), 17 under selfhost/; ETA <= 25m27s at -j 2
- wall time: 1401.1 s (axtest 1353.9 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 13 | 21 | 21 | 0 | 0 | 0 | 0 |
| affected | 477 | 891 | 889 | 0 | 2 | 0 | 299 |
| smoke | 38 | 61 | 61 | 0 | 0 | 0 | 42 |
| **total (dedup)** | 513 | 950 | 948 | 0 | 2 | 0 | 340 |

Skipped (2):
- requires axiom0-internal (excluded for this compiler): `mir/build/ice_unhandled.test` [], `selfhost/drop/drop_oracle.test` []

Counts per group:

| group | ids | failing | parts |
|---|---|---|---|
| abi | 1 | 0 | smoke |
| build | 2 | 0 | affected, smoke |
| build_native | 1 | 0 | smoke |
| conformance | 28 | 0 | affected, smoke |
| diff | 2 | 0 | smoke |
| driver | 1 | 0 | smoke |
| encode | 1 | 0 | smoke |
| examples | 1 | 0 | smoke |
| ffi | 1 | 0 | smoke |
| fmt | 1 | 0 | smoke |
| fuzz | 1 | 0 | smoke |
| hir | 1 | 0 | smoke |
| inspect | 1 | 0 | smoke |
| lex | 1 | 0 | smoke |
| link | 10 | 0 | affected, own, smoke |
| link2 | 1 | 0 | smoke |
| lir | 1 | 0 | smoke |
| mc | 1 | 0 | smoke |
| mir | 171 | 0 | affected, smoke |
| modules | 1 | 0 | smoke |
| obj | 1 | 0 | smoke |
| opt | 2 | 0 | affected, smoke |
| opt2 | 1 | 0 | smoke |
| parse | 1 | 0 | smoke |
| perf | 1 | 0 | smoke |
| programs | 1 | 0 | smoke |
| resolve | 1 | 0 | smoke |
| run | 195 | 0 | affected, own, smoke |
| selfhost | 17 | 0 | affected, smoke |
| std | 1 | 0 | smoke |
| tools | 1 | 0 | smoke |
| typeck | 1 | 0 | smoke |
| ui | 32 | 0 | affected, smoke |
| unit | 1 | 0 | smoke |
| verify | 29 | 0 | affected, smoke |

Affected-set derivation, grouped by rule (full per-id list: `build-snap-T528b/_workspaces/artifacts/taskgate-T528b.json`):

- 171 x compiler: map compiler/mir -> tests/mir
- 126 x compiler: map compiler/mir -> tests/run/unsafe
- 52 x compiler: map compiler/mir -> tests/run/drop
- 27 x compiler: map compiler/mir -> tests/conformance/p13/e13_1_unsafe_ffi_addr
- 9 x test: tests/link/fixed_addr_image/qa_image_adversarial_oracle.py is in the test's directory
- 9 x compiler: map compiler/mir -> tests/run/closure
- 1 x test: cache-inputs: compiler names compiler/mir/builder.ax
- 1 x test: cache-inputs: compiler/mir/builder.ax names compiler/mir/builder.ax
- 1 x exact: dependency tests/run/attr_int_fn/align_int_values.ax
- 1 x exact: dependency tests/run/attr_int_fn/qa_forms.ax
- 1 x test: changed test file
- 1 x exact: dependency tests/run/attr_int_fn/qa_trait_default.ax


### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+0.3 %) | 0.85 (+0.1 %) | 11.4 (-0.9 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+0.3 %) | 0.85 (+0.0 %) | 11.6 (-0.9 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.06 (+0.4 %) | 24.58 (+0.1 %) | 38.8 (+0.5 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.60 (+0.0 %) | 45.74 (+0.0 %) | 58.9 (-0.2 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.25 (+0.5 %) | 26.94 (+0.0 %) | 60.6 (+0.5 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

axtest: `TOTAL 950 PASS 948 FAIL 0 SKIP 2 XFAIL 0` (exit 0)

TASKGATE T528b exit=0

VERDICT: PASS round=0
