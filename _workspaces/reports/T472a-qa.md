# T472a QA report

## Round 0

Gate for T472a (exact vector `fma` without the `fma` feature, ADR-0060 D1). Everything below was built and run inside
`build-snap-T472a` (HEAD c99480134679 plus the task's change set), `-j 2`, compiler `build/axiomc2.exe`.

### Build and change set
- `taskctl.py changes T472a`: no `REFUSED` line. It stages the 25 report/source/test files and ignores only the
  `STATUS:` line of the report. My 3 added tests are listed under `## Files changed`.
- Snapshot build: `python tools/build_axiomc.py --out build` gave `BUILD-AXIOMC OK`, axiomc2
  sha256 `1ccfc0bc7b4b277c6875bb0616c4a22142133cb62c0a350daf315b850df4927a`, and `STAGE0-GUARD OK`
  (axiomc1 and B byte-identical on 6 smoke programs). The implementer's main-tree build is not used as evidence.
- `python tools/archcheck.py`: 270 files scanned, 0 violations.
- `python tests/std/simd/gen_simd.py --check`: `OK ... std/simd/mod.ax is up to date (225735 bytes)`.
- `python tests/run/simd/fma_fallback/gen_fma_fallback.py --check`: `FMA-FALLBACK-GEN ok`.

### Own tests (`run/simd/fma_fallback`, `--no-cache`)
`TOTAL 24 PASS 24 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`. Per file, interp, native and native-O1 all PASS for
`baseline.ax`, `avx2_nofma.ax`, `freestanding_f64x2.ax` and `freestanding_no_float_import.ax`. `check_fma_forms.test`,
`gen_check.test` and `missing_std_float.ax` also PASS, as do my 3 QA tests (9 results).

### Taskgate (whole scope in one command)
`python tools/taskgate.py --task T472a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T472a.json`
Exit 0, wall time 9340 s (156 min, inside the 240 min cap).

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 10 | 24 | 24 | 0 | 0 | 0 | 0 |
| affected | 912 | 1681 | 1662 | 0 | 19 | 0 | 0 |
| smoke | 35 | 56 | 56 | 0 | 0 | 0 | 0 |
| total (dedup) | 940 | 1726 | 1707 | 0 | 19 | 0 | 0 |

`axtest: TOTAL 1726 PASS 1707 FAIL 0 SKIP 19 XFAIL 0`; failing ids: none; baseline `BASELINE OK`; archcheck clean;
`UNMATCHED`, `UNRESOLVED` and `DEFERRED`: none; `MAP-NOTE`: none; cache line `CACHED 0, miss 282, uncacheable 658,
mismatch none` (no `CACHE-MISMATCH`). `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests` (the 3 are the
pre-existing smoke-pool cases the implementer also saw).
The 19 SKIPs: 4 are `typeck/simd/const_selector/*` native legs (`native-after: T472`, predate this task), and 15 are
`requires axiom0-internal` (excluded for axiomc2).

Affected-set derivation (rules from `tools/axtest_affected.py`): std changes via `std.simd` and `std.core.float`
references, and the `compiler/mir` -> group map for `builder.ax`. The rest of the changed files (`frame.ax`,
`verifier.ax`, `code.ax`) are covered by the same map and by the groups below. I cross-checked the task's required groups
against the `--list` output of each prefix; every id was in the gate set (missing 0):
`run/simd` 34 ids, `typeck/simd` 8, `mir/simd_interp` 50, `std/simd` 5, `lir/simd*` 5, `selfhost/mir` 3,
`selfhost/isel` 2, `selfhost/verify` 3, `selfhost/diag` 4. The `bundles_current.test` of each selfhost group ran with its
group (the gate set holds 108 selfhost ids over 39 groups). Smoke: seed 1379173184, one test per top-level group,
including `run/str/hello.ax` (Xin chào thế giới), `ui/typeck/type_unknown.ax` (compile-fail) and `diff/002-arithmetic.ax`
(interp vs native).

### Acceptance criteria, each checked
1. `tests/run/simd/fma_fallback/*.ax` in interp, native and native-O1, in a baseline and an avx2-without-fma body: 24/24
   PASS. The outputs are exact (`stdout:` lines of 64 bit patterns plus `scalar ok`, which compares every lane with
   scalar `mul_add`). f64x2 and f64x4 lanes with a = 1+2^-30, b = 1-2^-30, c = -1 print `bc30000000000000`. The corpus
   covers cancellation, overflow to ±inf, a subnormal product with a normal result (`0010000000000002` /
   `00800002`), and NaN, inf and signed-zero lanes. The corpus oracle is an independent Python `fractions`
   implementation, and `gen_check.test` verifies it.
2. `avx2_fma.ax`: `nofma_f64x4` now also checks the inexact lane (-2^-60); PASS natively (own set and affected set).
3. Freestanding: `freestanding_f64x2.ax` and `freestanding_no_float_import.ax` (`--profile freestanding`, `@entry _start`,
   exit 42) PASS in interp, native and native-O1, so the image links with no undefined symbol and `fma_f64` is emitted.
4. Machine-level check: `check_fma_forms.test` PASS. I read `check_fma_forms.py`: it builds a `--kind obj`, runs
   `objdump -d` and asserts the following.
   - No `mul`/`add` of any width, no VFMADD, and at least one `call` per lane in the `base_*` and `nofma_*` bodies.
   - Exactly one `vfmadd213pd`/`ps` (on YMM for the 256-bit forms) and no call in the `fma_*` bodies.
   - `fma_f64` and `fma_f32` are defined in the object.
5. Gate suite: PASS (above), including selfhost mir/isel/verify/diag and their `bundles_current` tests.
6. Report with `## Files changed` and the mechanism: present (MIR-level lowering, ADR-0060 D1 option c).

### Specific points requested
- **f32 double-rounding case.** `baseline.ax` and `avx2_nofma.ax` pin a = 0x37800001, b = 0x3F7FFFFE, c = 0x43800001 and
  expect `y8 01 43800001` (the old T472 fallback gave `43800002`). Both PASS in interp, native and native-O1.
- **Mutation proof, native leg is live.** In the snapshot only, I changed `// stdout: y8 01 43800001\n` to `43800002` in
  `tests/run/simd/fma_fallback/baseline.ax` and ran
  `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --no-cache run/simd/fma_fallback/baseline`.
  Result: `FAIL` on `[interp]`, `[native]` and `[native-O1]` ("stdout differs at byte 686", actual `...43800001`),
  `TOTAL 3 PASS 0 FAIL 3`. The file was restored from the main tree (`diff -r` of the two test dirs shows no
  difference).
- **With `fma` enabled, one VFMADD213.** `check_fma_forms` asserts exactly one `vfmadd213pd`/`ps` and no `call` per
  `fma_*` body. My `qa_fma_cli_feature.ax` (`--target-feature=+avx2,+fma`, bodies with no attribute) also passes
  natively, so the MIR feature decision agrees with the LIR one. The frame.ax diff touches only the non-FMA3
  branch; the VEX.128 and VEX.256 FMA3 paths are unchanged. I did not byte-compare the fma bodies against a HEAD
  build (no HEAD axiomc2 in the snapshot), so "byte-identical" rests on the diff reading plus the objdump check.
- **Missing `std.core.float` gives a diagnostic, not a panic.** `missing_std_float.ax` is a `ui` test and PASSES. By hand,
  `axiomc2 check`, `axiomc2 build` and `axiomc2 run --interp` each print
  `error[AX_SIMD_FMA_NEEDS_STD_FLOAT]: ... --> missing_std_float.ax:12:5`, `1 error, 0 warnings`. There is no
  panic, and the `@target_feature("fma")` fma next to it gets no diagnostic.
- **Code 325.** `compiler/diag/code.ax` defines 325 once (constant, name table, default message). No other 325 appears
  in `compiler/` (the other hits are an unrelated container literal and the resolver offset table). Code 324
  (`AX_CAP_DMA_ACTIVE_CONFLICT`) is the previous last code. No todo/doing task file claims 325, and
  `spec/diagnostics.md` has the `AX_SIMD_FMA_NEEDS_STD_FLOAT` row (SIMD section, T472a). `run/diag_code_names` and
  `run/diag_ux2` are in the affected set and PASS.
- **Scope and shared files.** Every changed file is under the task's `paths:`; there are no `bootstrap/axiom0` changes
  and no edits of `tools/axtest.py`, CMake, CI scripts, `diag/codes.def` or `driver/pipeline.ax`. No
  `BOOTSTRAP-SHORTCUT`. There is no run test restricted to one mode and no `native-after` added.
  `tests/selfhost/generated-files.txt` appears in the change set but is the harness list and is not committed by the task.

### Adversarial tests added (step 5; all PASS in interp, native and native-O1)
- `qa_fma_seams.ax`:
  - Operand expressions of `.fma()` and `simd_fma` are evaluated exactly once and in order (a `static mut` log gives 123 for f64x2
    and f64x4).
  - Aliasing `x = x.fma(x, x)` and an 8-step accumulator chain match scalar `mul_add`.
  - An impl member without attributes and one with `@target_feature("fma")` in the same `impl` agree and give -2^-60.
  - Lanes go through an array element.
- `qa_fma_inline_seam.ax`: a baseline function calls a tiny `@target_feature("fma")` function through `unsafe`; the result
  at -O1 is still the exact -2^-60 and there is no compiler crash. This probes the inliner hazard the implementer noted;
  it did not materialise in this shape.
- `qa_fma_cli_feature.ax`: `--target-feature=+avx2,+fma` with attribute-free bodies, exact -2^-60.

### Findings
None blocking.

### Follow-ups (for the architect; none blocks the verdict)
1. `pipeline.ax` / `session.ax` turn any x64 machine-IR verifier error into `panic: assertion failed` with no message
   (pre-existing, as the report says). The new `X64_VERIFY_ERR_FMA_NO_FMA3` guard would surface that way if it
   ever fired. The inliner (`compiler/opt/inline`) does not check target features. My probe did not hit it, but a
   legality check is still worth a task.
2. Stale comment in `tests/run/simd/avx2_native/avx2_fma.ax` (header, "whose f32 fallback is exact (product formed in
   f64)"): the f32 fallback no longer exists. Note only.
3. The `tests/lir/simd/vec_ops_baseline.test` expectation moved from `vfma.v128.f32x4` to `call fma_f32;`. The VFMA
   LIR form stays covered by `lir/simd_avx2` and `check_fma_forms`. Accepted.

## Files changed
- tests/run/simd/fma_fallback/qa_fma_seams.ax
- tests/run/simd/fma_fallback/qa_fma_inline_seam.ax
- tests/run/simd/fma_fallback/qa_fma_cli_feature.ax

VERDICT: PASS round=0
