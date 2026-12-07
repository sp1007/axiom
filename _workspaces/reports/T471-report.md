# T471 Report — E12.4: x86-64 0F38/0F3A Opcode Maps & 2-Byte/3-Byte VEX Machine Encoder

STATUS: COMPLETE round=0

## Summary
Extended `compiler/target/x64/encode.ax` (and re-exports in `compiler/target/x64/mod.ax`) with full `0F 38` and `0F 3A` opcode map support, 2-byte (`C5`) and 3-byte (`C4`) `VEX` prefix encoding (`SPEC-43 AXS-SBE-030..032`, `SPEC-04 AXS-EXT-053`), `VZEROUPPER`, FMA3, 4-operand `is4` blend, VSIB gather, non-temporal streaming stores, and cache prefetch instructions:

1. **YMM registers & opcode map constants (`compiler/target/x64/encode.ax`)**:
   - Added `REG_YMM0`..`REG_YMM15` (`32..47`), `AX_REG_YMM0`..`AX_REG_YMM15`, `x64_reg_is_ymm`, `x64_ymm_reg_name`, and updated `x64_reg_unit` / `x64_reg_name` to handle both XMM (`16..31`) and YMM (`32..47`) registers.
   - Added opcode map (`X64_MAP_LEGACY`, `X64_MAP_0F`, `X64_MAP_0F38`, `X64_MAP_0F3A`), mandatory prefix (`X64_PFX_NONE/66/F3/F2`), and VEX field (`X64_VEX_PP_*`, `X64_VEX_M_*`, `X64_VEX_L128/L256`, `X64_VEX_W0/W1`) constants.
2. **Legacy `0F 38` & `0F 3A` opcode map emitters (`AXS-SBE-030`)**:
   - Added `x64_emit_map_escape`, `x64_simd_emit_rr/rri/rm/rmi` enforcing strict architectural byte order `[Prefix] -> [REX.W/R/X/B] -> [0F | 0F 38 | 0F 3A] -> Opcode -> ModRM -> [SIB] -> [Disp] -> [Imm8]`.
   - Implemented SSSE3/SSE4.1 `0F 38` emitters: `PSHUFB`, `PMULLD`, `PBLENDVB`, `BLENDVPS`, `BLENDVPD`, `PTEST`, `PCMPEQQ`, `PMOVSX*` (`BW/BD/BQ/WD/WQ/DQ`), `PMOVZX*` (`BW/BD/BQ/WD/WQ/DQ`), `PMINSB/SD/UW/UD`, `PMAXSB/SD/UW/UD`.
   - Implemented SSE4.1 `0F 3A` emitters: `ROUNDPS`, `ROUNDPD`, `BLENDPS`, `BLENDPD`, `PBLENDW`, `PINSRB/D/Q`, `PEXTRB/D/Q`, `INSERTPS`.
3. **2-byte (`C5`) & 3-byte (`C4`) VEX prefix emission (`AXS-SBE-031`)**:
   - Implemented `x64_emit_vex` with deterministic shortest-form selection: emits 2-byte `C5` iff `mmmm == 0F (1)`, `W == 0`, `~X == 1`, `~B == 1`, and 3-byte `C4` otherwise.
   - Implemented `x64_vex_emit_rr/rri/rm/rmi`, 4-operand `is4` emitters `x64_vex_emit_rrrr/rrmr`, and VSIB addressing helper `x64_emit_vsib_modrm_disp` / `x64_vex_emit_vsib` (properly handling `xmm4`/`ymm4` and `xmm12`/`ymm12` vector index registers).
   - Implemented `x64_vzeroupper` (`C5 F8 77`), AVX/AVX2 moves, packed float/int arithmetic, logic, permutes (`VPERMD`, `VPERMQ`), variable shifts (`VPSLLVD/Q`, `VPSRLVD/Q`, `VPSRAVD`), 4-operand blends (`VBLENDVPS/PD`, `VPBLENDVB`), VSIB gathers (`VGATHERDPS/DPD`), and FMA3 (`VFMADD213PS/PD/SS/SD`, `VFMADD132PS/PD`, `VFMADD231PS/PD`).
4. **Non-temporal streaming stores & prefetch (`AXS-SBE-003`)**:
   - Implemented `MOVNTDQ`, `MOVNTPS`, `MOVNTPD`, `VMOVNTDQ`, `VMOVNTPS`, `VMOVNTPD`, and `PREFETCHNTA`/`PREFETCHT0`/`PREFETCHT1`/`PREFETCHT2` (alongside existing `x64_sfence`).
5. **Byte-exact GNU `as` oracle test suite (`tests/encode/simd_vex/`) & table sync**:
   - Added `tests/encode/simd_vex/{coff_stub.ax.in,encode_simd_vex.py,encode_simd_vex.test}` verifying 110 byte-exact vectors against live GNU `as` + `objcopy` and executing the live `compiler/target/x64/encode.ax` in `--interp`, native `-O0`, and native `-O1`.
   - Regenerated `tests/encode/axiom/gnu_as_vectors.ax` via `python tools/gen_encode_tests.py` so `encode/encode_tables_current.test` passes.

## Verification
- Stage 3 build (`python tools/build_axiomc.py --out build-T471 --stage 3`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 52dbc6e1bf1d81d466f0a1a596c881e3d97e700157dbf124184f83f2fa8e7d6c`
  - `STAGE0-GUARD OK`
- Targeted encode tests (`python tools/axtest.py --compiler build-T471/axiomc2.exe --exclude-requires axiom0-internal encode/simd_vex encode/encode_tables_current.test encode/axiom/gnu_as_vectors.ax`):
  - `TOTAL 5 PASS 5 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`; `ENCODE-SIMD-VEX PASS 110 gnu_as=checked`)
- Smoke suite (`python tools/axtest.py --compiler build-T471/axiomc2.exe --exclude-requires axiom0-internal --smoke`):
  - `TOTAL 59 PASS 58 FAIL 1` (the single failure `link/lib/coff_lib.test` is caused by unrelated uncommitted T541 changes in `compiler/mir/builder.ax` in the shared working tree — `undefined symbol 'helper_compute'`; clean snapshot QA will isolate T471).
- `python tools/archcheck.py`: `archcheck: 260 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T471`: 0 REFUSED
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Files changed
- compiler/target/x64/encode.ax
- compiler/target/x64/mod.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/encode/simd_vex/coff_stub.ax.in
- tests/encode/simd_vex/encode_simd_vex.py
- tests/encode/simd_vex/encode_simd_vex.test
