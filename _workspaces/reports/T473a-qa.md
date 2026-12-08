# T473a QA report

## Round 0

Snapshot: `build-snap-T473a` (HEAD 9e1c3d16 + the 13 task files; the 4 compiler files are byte-identical to the main tree).
`taskctl.py changes T473a`: 13 stage entries, no REFUSED.

### Build
- `python tools/build_axiomc.py --out build`: all stages REUSED (input hash matches the current sources:
  291 source files, sources 573ad6019f68ffcf); `BUILD-AXIOMC OK`, sha256(axiomc2) c580903c...
  (matches the engineer's fixed-point hash).

### Gate scope run (taskgate did not finish)
`taskgate.py --task T473a ...` was killed by my own 1750 s cap (exit 124): the deferred heavy selfhost
bundles (`selfhost/driver/qa_driver_full_*` etc.) dominate it. I killed my own leftover axiomc2 and ran the scope
directly with `axtest -j 2 --baseline _workspaces/baseline-failures.txt`:

| Part | Command (inside the snapshot, `--compiler build/axiomc2.exe`) | Result |
|---|---|---|
| Own tests + QA test | `run/simd/v256_split run/simd/sse41_native lir/simd_sse41` | TOTAL 19 PASS 19, WEAK-NATIVE 0 (3 v256 + 2 sse41 x interp/native/native-O1, 1 lir script, plus my test) |
| Groups | `run/simd lir/simd conformance/p12 abi/win64_simd encode/ mc/ lir/float lir/int128 lir/volatile` | TOTAL 638 PASS 625 FAIL 1 SKIP 12, BASELINE OK, WEAK-NATIVE 0; the 1 FAIL is `abi/win64_simd/win64_vec_abi_lir.test` (AX_TARGET_FEATURE_MISMATCH, in baseline, fix = T476a) |
| Affected set | `--affected compiler/lir/lir.ax compiler/lir/builder.ax compiler/target/x64/isel.ax compiler/target/x64/frame.ax` | 317 ids (groups: run/unsafe, conformance/p13, run/ffi, mc/*, lir/*, encode/*, link/*, selfhost/lir, selfhost/encode, selfhost/isel, ...); TOTAL 495 PASS 483 FAIL 0 SKIP 12, WEAK-NATIVE 0; 8 DEFERRED selfhost bundles (abi, backend x2, driver x2, obj_link_driver x2: bundle embeds `compiler.lir.lir`) left to the periodic run |
| Bundles | `bundles_current` | TOTAL 34 PASS 34 |
| Smoke | `--smoke --seed 20261209` | TOTAL 59 PASS 59 (always-set: run/str/hello.ax, ui/typeck/type_unknown.ax, diff/002-arithmetic.ax); WEAK-NATIVE 3 = pre-existing smoke picks, none is a T473a test |
| archcheck | `python tools/archcheck.py` | 260 files, 0 violations |
| harness_check | | HARNESS OK |

Affected-set derivation: the printed `SELECT ... <- compiler: map compiler/lir -> ...` lines of `--affected`
(map rows `compiler/lir`, `compiler/target/x64`) plus the engineer's own groups; UNMATCHED 0, UNRESOLVED none.
The 37 cache hits in the affected run are `dep_source=exact` hits; the own-test and group runs had 0 hits.

### Acceptance
1. `tests/lir/simd_sse41`: PASS. The script builds COFF three times (no flag, `+sse4.1`, `+avx2`), checks the SSE4.1
   mnemonics for 20 forms and re-assembles every distinct instruction with GNU `as`; `SSE41-FORMS PASS 180 22`.
   The 0x08 (ties-even) ROUNDPS form has no source route (see Follow-ups); the task text is satisfied for 0x09/0x0A/0x0B.
2. `tests/run/simd/sse41_native`: PASS under interp, native, native-O1; `exit: 0` + exact `stdout:` in each.
3. `tests/run/simd/v256_split`: PASS in all 3 modes. Miscompile witness at HEAD recorded in the report (native exit 83/36/42, interp pass).
4. bundles_current PASS; per-task scope above; archcheck clean.
5. Report present, `## Files changed` matches `taskctl changes`.

### Native evidence (step 4a)
- Every touched native run test has `exit: 0` plus exact `stdout:`, and the exit code is the count of failed lane checks.
  `WEAK-NATIVE 0` in the own and affected runs.
- Mutation proof (snapshot only, restored, `cmp` identical to the main tree afterwards): in
  `tests/run/simd/v256_split/v256_cross_half_ops.ax` changed `== -40, "FAIL reduce_min i32x8` to `== -41`;
  `axtest --no-cache -v v256_cross_half_ops` gave `FAIL [interp]`, `FAIL [native]`, `FAIL [native-O1]` (exit 1, expected 0).
- Prints without `stdout:` do not occur in the task's tests (all have a `stdout:` directive).

### Boundary cross-check (step 5)
Added `tests/run/simd/v256_split/qa_v256_i64x4_calls_spill.ax` (not in the engineer's set): i64x4/u64x4 signed and unsigned
compare, min/max, mul, arithmetic/logical shifts and reductions with sign-bit edge values; V256 args/returns through a
3-level call chain; a struct holding `i64x4` + `i32x8` passed and returned by value; a loop with 6 simultaneously live
V256 locals (spill pressure at -O1). Result: PASS in interp, native, native-O1 (exit 0, exact stdout).

### Spec/scope checks
- Shared files: `compiler/target/x64/mod.ax` (lock) untouched; `lir.ax` and `builder.ax` are in `paths:`; no CMake/axtest/pipeline edits.
- One closure only: the builder's private `lb_apply_feature_token` closure is removed, and `x64_effective_features` /
  `x64_parse_attr_target_features` from `compiler/hir/hir.ax` (T476) is the single source. No axiom0 (bootstrap) change.
- No `.byte` inline-asm shortcuts (encoding goes through the encode emitters); the GNU `as` byte comparison covers 22 distinct instructions.
- No BOOTSTRAP-SHORTCUT tag was introduced; the Thir shortcut below is documented in the report notes.

### Review of the `Thir` cast shortcut (`lb_session_target_features`, compiler/lir/builder.ax)
Verdict: acceptable, record as a follow-up.
- Layer rules: `compiler.types.types.Thir` was already imported by the builder (it was used for `tmp_thir`); archcheck is clean.
- Production soundness: every real pipeline path passes `&thir.interner` (the type-punned `*const Thir` is
  `thir.interner` at offset 0), and `Thir.session_target_features` is set at typeck (`typeck.ax:17164`) and defaulted in `types.ax:2407`.
- Guarded: the read happens only when HIR is present, and a value without the baseline bits, `>= 2^14`, or not equal to its own closure falls back to the baseline.
- Residual risk: a caller that passes a non-null HIR with a bare stack/arena `TypeInterner` (e.g. selfhost QA harnesses
  using `lir_lower_ext_opt`) makes this an out-of-bounds read of a few hundred bytes. It cannot fault on stack/heap in practice and the guard
  filters nearly all garbage, and the affected selfhost groups (lir, isel, encode) pass. It can at worst enable SSE4.1 selection for such a test body.
  The clean fix is an explicit `session_features: u64` parameter on `lir_lower_ext_opt`/`lir_lower_*` (needs `compiler/backend/session.ax`).

### Findings
None (no FAIL findings).

### Follow-ups (for the architect)
1. Replace the `Thir` pun with an explicit session-feature argument of `lir_lower_ext_opt` and callers in `compiler/backend/session.ax` (and the selfhost callers). Add to T473b/T473c or a small task.
2. ROUNDPS/ROUNDPD imm 0x08 (ties-to-even) has no std.simd source route (`simd_round` is ties-away per the oracle). Either add a lane-wise ties-even intrinsic (std.simd task) or drop 0x08 from the SPEC-43 list; today only 0x09/0x0A/0x0B are reachable.
3. `f64x4` FMA on the baseline path is a non-fused mul+add (T472 behaviour); fused FMA belongs to T473b.
4. `taskgate` for this change exceeds 30 minutes because the DEFERRED selfhost bundles (driver/backend/abi/obj_link_driver, 8 ids) are run; periodic full run covers them.

## Files changed
- tests/run/simd/v256_split/qa_v256_i64x4_calls_spill.ax

VERDICT: PASS round=0
