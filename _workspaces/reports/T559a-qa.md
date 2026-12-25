# T559a QA

## Round 0 (evidence gathered; paused for quota, one confirmation run left, no verdict yet)

### Resume here
A background job was started at the pause: re-snapshot on HEAD 1868617a (T799g changed method lookup: solver.ax,
calls.ax, items.ax, patterns.ax), rebuild (`build_axiomc.py --stage 3`, takes and releases BUILD-LOCK itself) and a
rerun of the trait/method/derive tests. Scratch dir S = C:/Users/sp/AppData/Local/Temp/claude/s/240805960321/scratchpad/T559a-gate.
Read `S/build2.log` (FIXED-POINT, STAGE0-GUARD) and `S/re2.log` (TOTAL line). If both are green, the verdict is PASS:
nothing else is open. If re2 has a failure, compare with HEAD std (`git archive HEAD std`, `--std-root`).

### Checks done
1. `taskctl changes T559a`: the 2 reports, 4 std files, 6 tests; no REFUSED line.
2. Task gate, run from build-snap-T559a (std at 998051fc + T559a):
   `taskgate.py --task T559a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --extra <derive/trait ids>`.
   1217 ids (own 43, affected 1175: tests naming std.core.cmp/hash or their public names, transitively; smoke 37,
   68 under selfhost/): `TOTAL 2766 PASS 2753 FAIL 6 SKIP 4 XFAIL 3`, own 117/117, WEAK-NATIVE 0 in own tests,
   archcheck clean (292 files, 0 violations), memgate PASS.
   - The 6 failures were 3 T799m tests in run/tls_clobber (native, native-O1). Cause: the compiler binary had been
     built before T799m (68a982b3) and not rebuilt after the re-snapshot (QA error). The same results with HEAD std.
   - Rebuilt at 998051fc (fixed point O1 a132422fe7ad4bde, STAGE0-GUARD OK) and reran 313 ids (all tls_clobber,
     core_impls, ui/derive, run/derive_bodies, tests with unwinding): `TOTAL 811 PASS 811 FAIL 0`, BASELINE OK.
3. memgate (small) with the rebuilt compiler: MEMGATE PASS (b2 arenas +0.7 %, rss +1.3 %).
4. Native evidence: the run tests compare exact stdout. Mutation in the snapshot (f64 `partial_cmp` gives Equal for
   NaN): `partial_ord_generic.ax` FAILS in interp, native and native-O1; file restored (equal to the main tree).
   First pass also mutated Str byte order and the i128 hash high half: native and native-O1 FAIL.
5. Independent expected values (Python, `gen_hash_vectors.axh64` and IEEE) for every primitive through `T: Trait`
   and `@derive`, over boundary values; interp, -O0, -O1 all equal. 121 Str pairs for the comparison operators.
6. Added `tests/std/core_impls/qa_limits_generic.ax` (128-bit limits, Str with NUL and U+10FFFF, derive = tuple).
7. Spec: float impls follow SPEC-41 AXS-FLT-005 (no Eq/Ord/Hash; `float_total_bounds_err.ax` covers f16, f32, f64).
8. Build lock: the first gate run started while another agent held BUILD-LOCK (its `mkdir` failed and the gate ran
   anyway). No harm seen.

### Findings (none blocking)
1. MINOR (consequence of the impls the spec requires; the lookup rule is older): a program that loads std.core.cmp,
   also indirectly (`use std.core.float.FpCategory`), and has its own trait method `clone` on a primitive now gets
   `AX_TRAIT_AMBIGUOUS_METHOD`; with HEAD std it runs (exit 7). Same for `cmp`/`eq` on Str/i128/u128/().
   A user `impl std.core.cmp.PartialEq for Str` is now `AX_TRAIT_OVERLAP`.
2. Follow-up, unrelated to this task (compiler, silent wrong value): `'\u{0}'` and `'\u{00}'` evaluate to 117.
   `print_int('\u{0}' as i64)` prints 117; `'\0'` is right.
3. Follow-up: `build/stage1_bundle`, `tls_clobber` etc. need a compiler built from the snapshot's HEAD; a gate agent
   that re-snapshots must rebuild before `taskgate.py` (no staleness check in the harness).

## Files changed
- tests/std/core_impls/qa_limits_generic.ax
