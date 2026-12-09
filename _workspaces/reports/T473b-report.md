# T473b report — E12.4: x86-64 AVX2/FMA3 native YMM/VEX selection and VZEROUPPER

## Summary
Round 0. With `avx2` enabled (from `@target_feature` or `--target-feature`), 256-bit vector operations now
compile to native VEX.256 instructions. Operations with no single-instruction YMM form keep the T473a
two-halves fallback. With `fma` enabled, `simd_fma` compiles to VFMADD213PS/PD (VEX.128 and VEX.256).
Every body that touches YMM runs VZEROUPPER before each CALL, RET and ASSERT (the panic call). The MI
verifier rejects illegal YMM/VEX state.

### Instruction selection (`compiler/target/x64/isel.ax`)
- **Entry point.** `isel_lower_vec_ymm` is tried first in `isel_lower_vec_wide` when the body's feature
  mask has AVX2 (bit 2048). If it returns false (no native form), the T473a halves code runs unchanged.
- **Values.** Values stay in their 32-byte frame slots (the slot model of T472/T473a). Each YMM MI loads
  its operands into YMM0..YMM3 and stores the result back, so no YMM value is live in a register across
  an MI boundary or a call. This is what lets VZEROUPPER be inserted at any MI boundary.
- **Operations with a native form:**
  - load/store (MOV size 32 → VMOVDQU);
  - splat (VBROADCASTSS/SD, VPBROADCASTB/W/D/Q);
  - and/or/xor/andn;
  - add/sub for every element type;
  - mul for float, i16 and i32;
  - div for float;
  - variable shifts with wrap-around counts:
    - VPSLLVD/Q and VPSRLVD/Q (lane width ≥ 32);
    - VPSRAVD (32-bit lanes).
  - integer min/max (8/16/32-bit lanes);
  - saturating add/sub (8/16-bit lanes);
  - sqrt and floor/ceil/trunc/round for floats;
  - not, neg, abs;
  - select (VPBLENDVB, VBLENDVPS, VBLENDVPD, with the byte mask widened by VPMOVSX*);
  - shuffles:
    - 128-bit-granular → VPERM2I128;
    - single source, 32-bit lanes → VPERMD;
    - single source, 64-bit lanes → VPERMQ.
  - high-half extract (VEXTRACTI128) and insert (VINSERTI128);
  - f32x8/f64x4 gather (VGATHERDPS/DPD);
  - FMA, only when the body also has `fma`.
- **New packed-imm flags:** `X64_VEC_FLAG_YMM` (1<<41) and `X64_VEC_FLAG_FMA3` (1<<42).
- **New pseudo kinds:** YMM_HI (0xF2), YMM_SET_HALF (0xF3) and VZEROUPPER (0xF4).
- **VZEROUPPER insertion.** `X64MIBody.touches_ymm` is set by the YMM path. `isel_insert_vzeroupper`
  runs at the end of both isel entry points (raw and opt). It inserts a VZEROUPPER pseudo MI before every
  CALL, RET and ASSERT. The pseudo MI has empty def/use masks, so liveness and regalloc ignore it.
  - It lives in isel rather than in an emit loop because the production object path (driver
    `session.ax`/`pipeline.ax`) encodes instruction by instruction.
  - No callee is statically known to be AVX at MI level, so every call gets one.
  - The gather's own out-of-bounds `ExitProcess` call also gets one.

### Encoding and verification (`compiler/target/x64/frame.ax`)
- **Encoder.** New section "11c. AVX2 / FMA3 whole-YMM forms" (`avx2_encode_mi_vec_inst`,
  `avx2_emit_vec_binop`/`unop`/`vsplat`/`vselect`/`vshuffle`, `avx2_emit_gather`). It uses the VEX
  emitters of `encode.ax` (T471). A MOV of size 32 is encoded as VMOVDQU / VMOVAPS ymm.
- **Gather.**
  - Every active lane is bounds-checked first; an active out-of-bounds lane traps with exit 101.
  - The 64-bit indices are then narrowed to a dword index vector and VGATHERDPS/DPD runs with the
    widened mask.
  - Any active index ≥ 2^31 takes a per-lane scalar path, because VSIB indices are sign-extended.
- **FMA in 128-bit bodies.** In an `fma` body the 128-bit FMA MI is VFMADD213 VEX.128.
- **Verifier.** `x64_verify_vex_inst` adds `X64_VERIFY_ERR_VEX_STATE` (12) to `x64_verify_checked`. It
  rejects:
  - a size-32 MOV or a YMM-flagged vector MI in a body without AVX2;
  - a YMM MI whose operand 0 is not an XMM register (stores excepted);
  - an FMA3-flagged MI in a body without `fma`.

  As with the other verifier codes, a failure triggers the `x64_verify` assert, i.e. an internal error.

## Host CPU check (AVX2 / FMA)
- **CPU:** Intel Core i7-4800MQ (Haswell).
- **AVX2:** `IsProcessorFeaturePresent(PF_AVX2_INSTRUCTIONS_AVAILABLE = 40)` returns 1 (AVX = 1,
  AVX-512F = 0), queried through Python `ctypes.windll.kernel32`.
- **FMA:** checked by execution. `tests/run/simd/avx2_native/avx2_fma.ax` and `avx2_cli_flag.ax` run
  VFMADD213PS/PD (VEX.128 and VEX.256) natively. Their results are bit-identical to the oracle's fused
  results (-2^-60 = 0xBC30000000000000, -2^-26 = 0xB2800000), whereas mul+add would give 0. Haswell
  is the first Intel generation with both AVX2 and FMA3.

## Tests
- **`tests/lir/simd_avx2/`** — `avx2_forms.ax`, `check_avx2_forms.py`, `check_avx2_forms.test`.
  - The object is built three times: no flag, `--target-feature=+avx2`, `--target-feature=+avx2,+fma`.
  - **AVX2 forms:** each of 29 forms has a `base_*` and an `avx2_*` function.
    - `avx2_*` must use the YMM mnemonic in every build.
    - `base_*` must contain no YMM register and no `vzeroupper` without a flag, and must use the YMM
      mnemonic with `+avx2`.
  - **FMA forms:** each of 4 FMA forms has a `base_*`, an `avx2_*` and an `fma_*` function.
    - `fma_*` must use VFMADD213 (on YMM for 256-bit) in every build.
    - `avx2_*` and `base_*` must use it only with `+avx2,+fma`.
  - **VZEROUPPER placement:**
    - In every function that names a YMM register, each `call`/`ret` must be preceded by a `vzeroupper`,
      with no YMM instruction in between.
    - Functions without YMM must have none.
    - `vz_call` must have at least 3 (one call, two returns).
  - **Bytes:** every VEX instruction found is re-assembled with GNU `as` and must give the same bytes.
- **`tests/run/simd/avx2_native/`** — 8 run tests, all checked with stdout and exit code:
  - `avx2_int_ops` — integer arithmetic, variable shifts (counts 0..68, wrapping), min/max,
    saturating ops, abs/not.
  - `avx2_float_ops` — float arithmetic, sqrt, neg/abs, floor/ceil/trunc/round, splat, high-lane
    extract and insert, all compared bit for bit.
  - `avx2_permute_blend` — VPERMD/VPERMQ/VPERM2I128, the fallback mix, and blends for f32/f64/i64/i16/u8.
  - `avx2_gather` — in-bounds gathers; inactive out-of-range lanes; empty mask.
  - `avx2_gather_trap` — an active out-of-bounds lane in the high half exits with 101.
  - `avx2_fma` — f32x8, f64x4, f32x4 and f64x2 fused results, bit-exact against the oracle.
  - `avx2_call_heavy` — 18 i32x8 + f32x8 + 2 f64x4 values live across baseline, avx2 and printing
    calls; native output checked against a scalar reference.
  - `avx2_cli_flag` — `--target-feature=+avx2,+fma` with no attribute; `main` itself uses
    VPMULLD/VPSLLVD/VPADDUSB/VFMADD213PD (checked with objdump).

## Deviations / notes
- **No 32-byte slot or RSP alignment.** The Scope asks for 32-byte-aligned V256 slots and RSP realigned to
  32. This was not done:
  - Slots are addressed relative to RBP, and the prologue/epilogue (`x64_emit_prologue_size`, `add rsp`)
    live in `encode.ax`, which is outside this task's paths. Realigning would need a separate aligned
    base register.
  - Instead, every 256-bit memory access uses the unaligned forms (VMOVDQU/VMOVUPS/VMOVUPD). These are
    correct at any alignment, and cost little on Haswell and later.
  - Non-temporal 256-bit stores (which require alignment) are not selected.
  - Proposed follow-up: an aligned-frame task (encode.ax prologue, RBX- or RSP-based aligned area).
- **No YMM register allocation.** YMM values are not register-allocated (no `REG_CLASS_VEC256`). They use
  the slot model that T472/T473a use for Vec128; the Scope allows "or slot-based model consistent with
  T472". Because nothing lives in YMM across MIs, the Win64 rule that the upper halves of YMM6–15 are
  volatile is respected trivially.
- **Pre-existing bug: the f64 SSE2 fma fallback is not fused (found here, not fixed).** The non-FMA3 f64
  `simd_fma` fallback in `frame.ax` (from T472, used by baseline and by avx2-without-fma bodies) is
  MULPD + ADDPD. Its comment says "Dekker exact product + TwoSum", but it does not fuse. For
  a=1+2^-30, b=1-2^-30, c=-1 it gives 0 where the oracle gives -2^-60.
  - The f32 fallback is fine: it forms the product exactly in f64.
  - `avx2_fma.ax` therefore compares the avx2-without-fma body only on an exact lane.
  - A correct software f64 fma (exact product plus correctly rounded three-term sum, with
    overflow/subnormal handling) is a separate piece of work. Proposed follow-up task: "T472 fix — exact
    software f64 fma fallback".
- **Gather OOB message.** The trapping-lane test checks only the exit code (101). Natively, the bounds
  check that fires is the MIR-level ASSERT, which prints the oracle's `index out of bounds` message.
- **Verifier negative path not unit-tested.** The VEX-state rejection is exercised only positively (every
  avx2 build passes it). A negative MI-level test needs the selfhost isel/backend bundles
  (`tests/selfhost/**`), which are outside this task's paths.

## Test results
All runs were made in `build-snap-T473b`, refreshed from HEAD e984b00 plus the 13 changed files of this
task; the main-tree copies are byte-identical to the snapshot.

**Build:** `python tools/build_axiomc.py --out build` passed:
- STAGE1 OK, SEED-A OK, STAGE2 OK, STAGE3 OK;
- FIXED-POINT (O1) OK, sha256 f83012f6…;
- STAGE0-GUARD OK (6 smoke programs, including "Xin chào thế giới").

**Tests under `axiomc2.exe`, `-j 2`:**

| Run | Total | Pass | Fail | WEAK-NATIVE |
|-----|-------|------|------|-------------|
| Own tests (`run/simd/avx2_native`, `lir/simd_avx2`) | 25 | 25 | 0 | 0 |
| Affected groups (`run/simd lir/simd conformance/p12 abi/win64_simd encode mir/simd`) | 774 | 774 | 0 | 0 |
| `--affected compiler/target/x64/isel.ax compiler/target/x64/frame.ax` | 146 | 146 | 0 | 0 |
| `bundles_current` (every `tests/selfhost/*/bundles_current.test`) | 34 | 34 | 0 | 0 |
| `--smoke` | 57 | 57 | 0 | 3 |

- The 25 own tests are the 8 run tests in 3 modes each plus the forms check. The forms check prints
  AVX2-FORMS PASS.
- The `--affected` run includes the selfhost backend, driver, encode, isel and obj_link_driver ids.
- The 3 WEAK-NATIVE entries in the smoke run come from tests outside this task's paths:
  `fuzz/qa_seed_test.ax` (native and native-O1) and `opt/qa_dce_run.ax` (native).

**Archcheck:** `tools/archcheck.py` scanned 270 files with 0 violations.

## Files changed
- compiler/target/x64/isel.ax
- compiler/target/x64/frame.ax
- tests/lir/simd_avx2/avx2_forms.ax
- tests/lir/simd_avx2/check_avx2_forms.py
- tests/lir/simd_avx2/check_avx2_forms.test
- tests/run/simd/avx2_native/avx2_int_ops.ax
- tests/run/simd/avx2_native/avx2_float_ops.ax
- tests/run/simd/avx2_native/avx2_permute_blend.ax
- tests/run/simd/avx2_native/avx2_gather.ax
- tests/run/simd/avx2_native/avx2_gather_trap.ax
- tests/run/simd/avx2_native/avx2_fma.ax
- tests/run/simd/avx2_native/avx2_call_heavy.ax
- tests/run/simd/avx2_native/avx2_cli_flag.ax
- _workspaces/reports/T473b-report.md

STATUS: COMPLETE round=0
