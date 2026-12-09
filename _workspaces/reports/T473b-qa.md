# T473b QA report — E12.4 AVX2/FMA3 native YMM/VEX selection, VZEROUPPER

## Round 0

### Scope and method
- Snapshot `build-snap-T473b` (HEAD e984b00 plus the task's changed files; `axiomc2.exe` built 12:12, after the last edit of
  `isel.ax` 11:15 and `frame.ax` 11:08). Main-tree `isel.ax`/`frame.ax` are byte-identical to the snapshot copies (`cmp`).
- `taskctl.py changes T473b` printed 14 `stage` lines (13 files plus the report) and no `REFUSED` line. Files are inside the task's
  `paths:`; `mod.ax`, `lir.ax` and `builder.ax` (locks) are unchanged.
- Gate command (inside the snapshot, `-j 2`):
  `python tools/taskgate.py --task T473b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T473b.json`
  Log: `build-snap-T473b-qa-taskgate.log`. Wall time 8229 s (137 min, under the 240-minute cap; the machine was shared).

### Taskgate result (pasted summary)
`TOTAL 424 PASS 411 FAIL 0 SKIP 13 XFAIL 0` (exit 0, `Failing ids: none`, `BASELINE OK`).

| part | ids | results | PASS | FAIL | SKIP |
|---|---|---|---|---|---|
| own | 9 | 25 | 25 | 0 | 0 |
| affected | 242 | 375 | 362 | 0 | 13 |
| smoke | 36 | 55 | 55 | 0 | 0 |
| total (dedup) | 274 | 424 | 411 | 0 | 13 |

- **Affected-set derivation** (printed by taskgate, rules in `tools/axtest_affected.py`): `compiler/target/x64/{isel,frame}.ax` map to
  `tests/encode`, `tests/lir`, `tests/mc` (map `compiler/target -> ...`) and to the selfhost groups of the touched modules. Because
  `tests/selfhost/generated-files.txt` is in the change set (modified by the harness's bundle regeneration, not by the task), every
  selfhost id was selected through the rule "generated-files.txt is in the test's directory" (108 selfhost ids). `UNMATCHED: none`,
  `UNRESOLVED` and `MAP-NOTE`: none printed. Groups affected: encode 8, lir 71, mc 47, run 10, selfhost 108.
- **Smoke:** 33 groups, one pick each. Always-included cases: `run/str/hello.ax` (Xin chào thế giới), `ui/typeck/type_unknown.ax`
  (compile-fail), `diff/002-arithmetic.ax` and `diff/opt/const_fold.ax` (native vs interp diff), archcheck.
- **archcheck:** clean (270 files, 0 violations). Smoke-list check OK.
- **WEAK-NATIVE:** 3 in the run, all outside the task (`fuzz/qa_seed_test.ax`, `opt/qa_dce_run.ax`; same as the engineer's report);
  0 in the task's own/changed tests.
- **Cache:** CACHED 0, mismatch none (all misses/uncacheable). The 13 SKIPs are in the affected part; the json does not itemise them
  (the runner prints only the total). None of them is an own test (own part: 25 PASS, 0 SKIP).
- `tests/selfhost/*/bundles_current.test` of the affected selfhost groups passed (inside the affected set).

### Acceptance criteria
1. **`tests/lir/simd_avx2` forms/VZEROUPPER:** `check_avx2_forms.test` PASS (own). I read the checker: it builds the object three
   times (no flag, `+avx2`, `+avx2,+fma`), requires YMM/VEX and VFMADD213 forms only when enabled, VZEROUPPER before every `call`/`ret` in
   functions that name a YMM register and none otherwise, and re-assembles every VEX instruction with GNU `as` for byte equality. Met.
2. **`tests/run/simd/avx2_native`:** 8 run tests x {interp, native, native-O1} = 24 PASS, each with exact `stdout:` and `exit:`
   (`avx2_gather_trap` exits 101). WEAK-NATIVE 0. They cover 256-bit int/float arithmetic, variable shifts, permutes, blends, gather
   (in-bounds, inactive OOB lane, high-half trap), FMA bit-identical to the oracle (fused, differs from mul+add) and an 18-vector
   call-heavy test. Met.
3. **Host CPU support:** the report states AVX2 via `IsProcessorFeaturePresent(40)` and FMA by execution. Independently confirmed:
   `avx2_fma` and `avx2_cli_flag` run VFMADD213 natively on this host and match the fused oracle values, which is only possible with FMA3
   hardware. Met.
4. **Selfhost bundles / gate suite / archcheck:** see the taskgate result above. Met.
5. **Report with exact `## Files changed`:** present and matches the `taskctl changes` output. Met.

### Native-evidence spot-proof (step 4a)
Mutated expectations in the snapshot copies only, ran them, then restored the files (restored files `cmp`-identical to the main tree):
- `avx2_permute_blend.ax`: `let sa: [8]usize = [7usize, 0usize, ...` changed to `[6usize, 0usize, ...` (VPERMD lane 0 expectation).
- `avx2_int_ops.ax`: `chk(sr.extract(i) == (x >> c), ...)` changed to `((x >> c) + 1)` (VPSRAVD expectation).
- Command: `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build -j 2 -v avx2_permute_blend avx2_int_ops`
- Result: `TOTAL 6 PASS 0 FAIL 6`; native and native-O1 exit with codes 1 and 8, so the native legs check real lane values.
- The same objdump check confirms native YMM forms are really emitted in my added tests (see below).

### Boundary cross-check: tests I added (step 5)
Run in the snapshot with `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 -v avx2_qa_`:
`TOTAL 9 PASS 9 FAIL 0 SKIP 0, WEAK-NATIVE 0` (3 files x interp/native/native-O1).
- `avx2_qa_shuffle_dyn.ax`: VPERM2I128 with six half-source combinations plus 64-bit swap and a-lo/b-hi; i16 reverse (no native form);
  width-changing shuffles (V128 x2 to V256, V256 to V128); chains mixing native ops with the T473a fallback shifts/shuffles in one function;
  a DYNAMIC extract/insert index inside the avx2 function; a loop with bounds-checked scalar loads (ASSERT MI), a baseline call and native
  YMM ops; bitcast feeding a native op; a struct holding two V256 values passed by value across avx2/baseline calls. Objdump of the
  native exe: 8 `vperm2i128`, 1 `vpermd`, 1 `vpmulld`, 50 `vzeroupper`.
- `avx2_qa_float_edges.ax`: signed zeros, infinities, subnormals, NaN (by `x != x`), ties for f32x8 and f64x4 through VDIVPS/PD, VMULPS/PD,
  VSQRTPS/PD, VROUNDPS/PD, neg/abs; every lane compared bit-for-bit against the same function compiled without avx2, plus hand-known
  results (ceil(-0.7) = -0.0, sqrt(-0.0) = -0.0, 2.5 / -0.0 = -inf, ...). Objdump: vdivps, vsqrtps, 4 vroundps, 3 vroundpd, 17 vzeroupper.
- `avx2_qa_gather_trap_len.ax`: f64x4 gather. First the in-bounds boundary (index = len - 1 and 0 in all lanes) prints
  `gather edge ok`; then an ACTIVE lane 0 with index == len (one past the end, low half) must exit 101 (the engineer's trap test covers a
  high-half lane). Native exit 101 with exact stdout, objdump shows `vgatherdpd`.
- `tests/selfhost/isel/qa_frame_layout_and_verify.ax.in` (extended, returns 312..319): negative and positive cases of
  `X64_VERIFY_ERR_VEX_STATE` (12): size-32 MOV without avx2 (rejected), same MOV with avx2 (accepted), size-32 MOV on a GPR (rejected),
  YMM-flagged vector MI without avx2 (rejected) / with avx2 (accepted), YMM-flagged MI with a GPR operand 0 (rejected), FMA3-flagged FMA
  MI with avx2 only (rejected) / with avx2+fma (accepted). Regenerated the bundle in the snapshot (`gen_isel_tests.py`) and ran
  `selfhost/isel`: `TOTAL 4 PASS 4` (bundles_current, qa_isel_all interp/native/native-O1). This closes the engineer's gap 3.

### Judgement of the three reported gaps
1. **No 32-byte slot / RSP alignment (unaligned forms used): acceptable, with a follow-up.** The Scope bullet asked for aligned slots and
   RSP realignment, but the prologue/epilogue live in `encode.ax`, outside the task's `paths:`. The acceptance checkboxes do not list
   alignment, results are correct at any alignment (VMOVDQU), the choice is documented in the report (no silent semantic choice) and the
   Scope allows a slot-based model consistent with T472. The follow-up must be filed before T473c selects aligned/non-temporal 256-bit
   stores, which require 32-byte alignment (T473c must not assume it).
2. **Pre-existing T472 f64 fma fallback not fused: acceptable for this task, a real defect to track.** Verified independently in the
   snapshot: a baseline `simd_fma(f64x2)` with a = 1+2^-30, b = 1-2^-30, c = -1 prints "unfused" natively and "fused" under `--interp`.
   The non-FMA3 branch in `frame.ax` is untouched by T473b (the diff only adds the `fflag` bit), so it is not caused by this task, and
   the task's FMA3 path (VFMADD213 128/256) is bit-exact against the oracle. It violates SPEC-41 AXS-FLT-014 for any body without `fma`,
   so a fix task is needed (not an xfail of this task).
3. **Verifier rejection path not unit-tested: resolved by QA.** The cases above are added to the selfhost isel template and pass.

### Other checks
- Scope/R7: `bootstrap/axiom0` untouched; changes only in `compiler/target/x64/{isel,frame}.ax` and tests. No `BOOTSTRAP-SHORTCUT`.
- Mode check: all run tests use the default modes (interp, native, native-O1); no `native-after`, no single-mode restriction.
- Shared-file check: no edit of `tools/axtest.py`, CMake, CI scripts, `diag/codes.def` or `driver/pipeline.c`.
- VZEROUPPER: inserted as a pseudo MI before every CALL, RET and ASSERT of a body that touches YMM; masks are empty so liveness/regalloc
  ignore it; the gather's out-of-bounds `ExitProcess` call emits its own `vzeroupper`. No callee is known to be AVX at MI level, so every
  call gets one (conservative; allowed by "not statically known").
- Gather: bounds check of every active lane precedes VGATHERDPS/DPD; indices >= 2^31 take a scalar path (sign-extended VSIB). Reviewed.
- Cache hygiene: my added tests read nothing outside their directory (`nocache` not needed).
- No axiomc2/python test processes of mine remain running; temporary `qa_tmp_*` files were removed.

### Findings
None blocking.

### Follow-ups (for the architect)
1. File an aligned-frame task (encode.ax prologue/epilogue plus a 32-byte aligned base for V256 slots) before T473c; T473c must not select
   aligned or non-temporal 256-bit forms until then.
2. File "T472 fix: exact software f64 simd_fma fallback" (non-FMA3 branch of `frame.ax` is MULPD + ADDPD, not fused; repro in this report,
   judgement 2). Consider adding a baseline-function case to a run test with `// xfail: <fix task>` once filed.
3. Optional: `taskgate` does not itemise the SKIP ids; list them in the JSON so the QA file can name them.
4. Optional: callees known to be AVX-enabled (same module, `@target_feature` containing avx2) still get a VZEROUPPER before the call;
   a later optimisation may skip it.

## Files changed
- tests/run/simd/avx2_native/avx2_qa_shuffle_dyn.ax
- tests/run/simd/avx2_native/avx2_qa_float_edges.ax
- tests/run/simd/avx2_native/avx2_qa_gather_trap_len.ax
- tests/selfhost/isel/qa_frame_layout_and_verify.ax.in

VERDICT: PASS round=0
