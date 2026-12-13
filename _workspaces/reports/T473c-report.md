# T473c report

## Summary
Implemented `std.arch.x86_64` explicit architecture intrinsics (`SPEC-43 AXS-SBE-003`, `AXS-SBE-043`, `AXS-SBE-050..051`, `ADR-0056`) with end-to-end MIR, LIR, x86-64 machine-code, and MIR interpreter lowering:

- **`std/arch/x86_64.ax`** (`module std.arch.x86_64`):
  - Cache prefetch hints (`pub unsafe fn`): `prefetch_t0`, `prefetch_t1`, `prefetch_t2`, `prefetch_nta`.
  - Non-temporal streaming stores & load (`pub unsafe fn`): `store_nontemporal_i128`, `store_nontemporal_f32x4`, `store_nontemporal_f64x2`, `store_nontemporal256_i256`, `store_nontemporal256_f32x8`, `load_nontemporal_i128`.
  - Safe hardware fences & spin-wait hint: `sfence`, `lfence`, `mfence`, `pause` (wrapping `std.mem.mmio.{write_barrier, read_barrier, memory_barrier}` and `std.sync.atomic.spin_loop_hint` as fallback bodies, and also lowered directly in MIR for inline emission).
  - Pure value-to-value SIMD intrinsics over `std.simd`: `paddb_128`, `pmaddwd_128`, `pshufb_128`, `@target_feature("avx2") vpaddd_256`, `@target_feature("avx2,fma") vfmadd213_ps256` (so T473a/T473b instruction selection and T476 `@target_feature` legality checks apply).
- **`compiler/mir/builder.ax`**:
  - Added `mb_dotted_is_std_arch_x86_64` and `mb_try_build_x86_64_arch_call` alongside `mb_try_build_volatile_call`.
  - Design rationale (no edits to `compiler/mir/mir.ax`, `compiler/verify/verifier.ax`, `compiler/opt/dce.ax`, or `compiler/mir/async_lower.ax`):
    - `sfence`/`lfence`/`mfence` lower to existing `MIR_STMT_ATOMIC` (`MIR_HW_FENCE` with `MIR_HW_FENCE_SFENCE`/`LFENCE`/`MFENCE`), and `pause` lowers to `MIR_ATOMIC_SPIN_HINT`.
    - `store_nontemporal_*` / `load_nontemporal_i128` lower to `MIR_STMT_ATOMIC` (`MIR_VOLATILE_STORE` / `MIR_VOLATILE_LOAD`) with `fail_ord` (`rvalue.borrow_kind`) = `1u8`.
    - `prefetch_nta/t2/t1/t0` lower to `MIR_STMT_ATOMIC` (`MIR_VOLATILE_STORE`) with `fail_ord` = `2u8..5u8` (encoding locality `0..3` = `NTA/T2/T1/T0`), `use_op = ptr`, and `lhs = Const(0u8)`.
    - Every downstream MIR pass (`verifier.ax`, `dce.ax`, `const_fold.ax`, `async_lower.ax`) already validates and tracks operand/destination liveness for `MIR_VOLATILE_LOAD` / `MIR_VOLATILE_STORE` without rejecting `fail_ord`.
- **`compiler/lir/builder.ax`**:
  - Extended `lower_atomic_stmt` to lower `fail_ord in 2u8..=5u8` on `MIR_VOLATILE_STORE` to `LIR_INST_PREFETCH` (`index = fail_ord - 2`), and `fail_ord == 1u8` on `MIR_VOLATILE_LOAD` / `MIR_VOLATILE_STORE` to chunked `LIR_INST_VLOAD` / `LIR_INST_VSTORE` with `LIR_MEM_FLAG_NONTEMPORAL | LIR_MEM_FLAG_ALIGNED` (reaching existing `PREFETCH*` and `MOVNT*` selection in `isel.ax`/`frame.ax`).
- **`compiler/interp/interp.ax`**:
  - Extended `exec_atomic_stmt`: prefetch evaluates its pointer operand and returns as a no-op (never trapping on cache-hint addresses per `AXS-SBE-003`); non-temporal loads/stores (`fail_ord == 1u8`) validate via `interp_validate_raw_ptr` with alignment `al = sz` (`16` bytes for 128-bit, `32` bytes for 256-bit), trapping with `AX_UNSAFE_INTERP_UB` (exit `125`) on misalignment, null, or out-of-bounds access (`AXS-SBE-050`).

## Files changed
- std/arch/x86_64.ax
- compiler/mir/builder.ax
- compiler/lir/builder.ax
- compiler/interp/interp.ax
- tests/run/simd/arch_x86_64/stream_prefetch_fences.ax
- tests/run/simd/arch_x86_64/value_intrinsics.ax
- tests/run/simd/arch_x86_64/nt_store_misaligned_16.ax
- tests/run/simd/arch_x86_64/nt_store_misaligned_32.ax
- tests/run/simd/arch_x86_64/nt_store_oob.ax
- tests/run/simd/arch_x86_64/arch_asm_forms.ax
- tests/run/simd/arch_x86_64/check_arch_asm.py
- tests/run/simd/arch_x86_64/check_arch_asm.test
- tests/ui/simd/arch_x86_64/unsafe_required.ax
- tests/ui/simd/arch_x86_64/target_feature_mismatch.ax

## Tests
All builds and tests were run in `build-snap-T473c` (HEAD `e1375bd` + T473c changes only):
- `python tools/build_axiomc.py --out build --stage 3`: `FIXED-POINT (O1) OK` (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == 30778089fe2c2b7d02d802657e79e7732e344f1db802081978cb770386074914`), `STAGE0-GUARD OK`.
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter arch_x86_64 --verbose --no-cache`: `TOTAL 12 PASS 12 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (covers `stream_prefetch_fences.ax` and `value_intrinsics.ax` in interp/native/native-O1, `nt_store_misaligned_16/32.ax` and `nt_store_oob.ax` exit 125 in interp, `check_arch_asm.test` verifying `prefetcht0/t1/t2/nta`, `movntdq/movntps/movntpd`, `sfence/lfence/mfence`, `pause` via `objdump -d`, and UI tests `unsafe_required.ax` & `target_feature_mismatch.ax`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter bundles_current --verbose`: `TOTAL 34 PASS 34 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke --baseline _workspaces/baseline-failures.txt -j 2`: `TOTAL 55 PASS 55 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, `WEAK-NATIVE 0`.
- `python tools/archcheck.py` (in `build-snap-T473c`): `271 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T473c`: clean (15 staged files matching `## Files changed` + report).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

## Follow-ups
- Optional backend follow-up in `compiler/target/x64/frame.ax` (`avx2_encode_mi_vec_inst`, outside T473c's paths/locks): emit 256-bit `VMOVNTDQ`/`VMOVNTPS`/`VMOVNTPD ymm` when `LIR_MEM_FLAG_NONTEMPORAL` is set on a YMM `X64_MI_VEC_STORE` inside an `@target_feature("avx2")` body (currently `avx2_encode_mi_vec_inst` uses `vmovdqu`/`vmovups` ymm, while baseline callers split 256-bit non-temporal stores into two 128-bit `MOVNTDQ`/`MOVNTPS` instructions).

STATUS: COMPLETE round=0
