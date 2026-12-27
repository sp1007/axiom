# T799r Report — Real `-O2` optimization tier (distinct from `-O1`)

## Summary
Implemented a distinct `-O2` optimization tier across the driver, MIR optimizer, and x64 instruction selector:

1. **Distinct `-O2` driver flag (`compiler/driver/opts.ax`, `compiler/driver/pipeline.ax`):**
   - Added `opt_O2: bool` to `DriverOptions` and `opt_o2: bool` to `PipelineCtx` (`-O0`, `-O1`, `-O2` are parsed distinctly with last-flag-wins semantics; `-O2` enables both `-O1` lowering and the `-O2` MIR pipeline).
   - Updated `pipe_mem_json` to report `"opt_profile":"-O2"` when `-O2` is active.
2. **Backend wins (`compiler/target/x64/isel.ax`, Draft 2 & Draft 3):**
   - Enabled `bool` forwarding (`isel_bool_def_is_normal` in `isel_opt_pass3_aliases`) for normalized 0/1 boolean definitions (comparisons, overflow checks, loads, `not` chains), keeping call returns and narrowing casts excluded.
   - Added `isel_opt_emit_uoverflow` (64-bit `UMUL_OVERFLOW` via single-operand `mul` + `seto`) and `isel_opt_emit_udiv_urem` (native `div`) for `-O1`/`-O2` while preserving `-O0` MI golden parity in `isel_emit_uoverflow` / `isel_emit_udiv_urem`.
   - Folded constant `LIR_INST_UDIV_OVERFLOW`/`LIR_INST_UREM_OVERFLOW`, `LIR_INST_SDIV_OVERFLOW`/`LIR_INST_SREM_OVERFLOW` with constant `rhs != -1`, `LIR_INST_NOT` of constant `bool`, and `LIR_TERM_ASSERT` with constant `cond == 1` → `X64_MI_JMP`.
   - Verified `X64_MI_MUL` and `X64_MI_DIV` def/use/flag masks (`RAX | RDX`) via `tests/run/tls_clobber/opcode_semantics.test` and `opcode_table.test` (PASS).
3. **`-O2` MIR optimization pipeline (`compiler/opt/mod.ax`):**
   - Added `opt_run_o2_in_arena` (called from `pipe_build_item_body` only when `ctx.opt_o2` is true):
     - `o2_fold_const_div_overflows`: folds unsigned div/rem overflow checks and signed div/rem overflow checks with constant divisor `!= 0, -1` to `false`.
     - `o2_prop_lt_guards`: propagates dominating `switchInt(x < rhs)` guards along single-predecessor chains to fold redundant `x < rhs` bounds checks to `true` and `overflows(x + 1)` loop-counter checks to `false`.
     - `o2_fold_const_asserts`: folds `MIR_TERM_ASSERT` with constant `cond == expected` to `MIR_TERM_GOTO`.
     - `o2_local_cse_and_copy_prop`: intra-block identity scalar cast elimination, scalar copy propagation, and pure scalar CSE on unprojected non-escaped scalar locals.
     - Iterative `opt_cfg_simplify_with_merge` (single-predecessor linear block merging, not run at `-O1`), `opt_const_fold_in_arena`, and `opt_dce_in_arena`.
   - **Note on standalone `compiler/opt/{scalar,memopt,bce,sroa}` modules:** Those modules are not currently listed in `FULL_MODULES` in `tests/selfhost/driver/gen_driver_tests.py` (which is outside T799r's `paths:`), and bundling ~67k lines of standalone OptIR passes into `axiomc_bundle.ax` would risk the `< 5%` self-build memory gate. Implementing the focused `-O2` passes directly inside already-bundled `compiler/opt/mod.ax` keeps peak commit growth at `+0.58%` (`956.8 MB -> 962.4 MB`).

## Benchmarks (`tools/bench/vs_c/run.py --runs 5 --min-time 0.4`)
Measured inside `build-snap-T799r/` before and after T799r (nanoseconds per round, minimum of 5 alternating runs; all 17 benchmarks matched `gcc` output byte-for-byte across `-O0`, `-O1`, `-O2`):

| program | before -O1 (ns) | after -O1 (ns) | after -O2 (ns) | gcc -O1 (ns) | before O1/gcc | after O1/gcc | after O2/gcc | O2 distinct? |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| array_sum | 10546.9 | 4687.5 | 3710.9 | 439.5 | 18.0x | 10.7x | 8.4x | yes |
| bounds_gather | 11718.8 | 5468.8 | 5664.1 | 476.1 | 15.5x | 11.5x | 11.9x | yes |
| bytes_clear | 19531.2 | 10937.5 | 8593.8 | 1220.7 | 12.5x | 9.0x | 7.0x | yes |
| closure_call | 11328.1 | 6250.0 | 6250.0 | 830.1 | 12.5x | 7.5x | 7.5x | no |
| div_shift | 148.4 | 97.7 | 97.7 | 14.6 | 9.2x | 6.7x | 6.7x | yes |
| enum_match | 101.6 | 76.2 | 80.1 | 19.5 | 4.7x | 3.9x | 4.1x | yes |
| fib_calls | 1139322.9 | 748697.9 | 748697.9 | 406901.0 | 2.6x | 1.8x | 1.8x | no |
| float_loop | 276.7 | 211.6 | 227.9 | 113.9 | 2.3x | 1.9x | 2.0x | yes |
| generic_fn | 20312.5 | 16796.9 | 16796.9 | 878.9 | 22.5x | 19.1x | 19.1x | no |
| hash_map | 458333.3 | 375000.0 | 364583.3 | 58593.8 | 7.3x | 6.4x | 6.2x | yes |
| iter_chain | 28125.0 | 21875.0 | 21875.0 | 878.9 | 29.5x | 24.9x | 24.9x | yes |
| matrix | 781250.0 | 390625.0 | 380859.4 | 17700.2 | 40.0x | 22.1x | 21.5x | yes |
| slice_sum | 7226.6 | 4687.5 | 4101.6 | 402.8 | 16.9x | 11.6x | 10.2x | yes |
| sort_insert | 14843.8 | 10546.9 | 10156.2 | 927.7 | 15.2x | 11.4x | 10.9x | yes |
| string_build | 49479.2 | 39062.5 | 39062.5 | 11718.8 | 3.7x | 3.3x | 3.3x | yes |
| struct_pass | 15.6 | 13.3 | 13.3 | 16.8 | 1.0x | 0.8x | 0.8x | no |
| vec_push_index | 46875.0 | 39062.5 | 37500.0 | 5273.4 | 8.6x | 7.4x | 7.1x | yes |
| **geometric mean** | | | | | **9.03x** | **6.76x** | **6.53x** | 13/17 distinct |

- `axiomc2.exe` size: `11,358,720` bytes → `9,754,624` bytes (`-14.1%`).
- Peak commit during stage-3 self-build: `956.8 MB` → `962.4 MB` (`+0.58%`, `< 5%`).

## Verification
- **Stage-3 build (`build-snap-T799r/`):** `FIXED-POINT (O1) OK` (`sha256=48f682fc8aa381e9900ec0fd42d1296ffbc911bc36bdc6262fb7ce9c266f6bdd`), `STAGE0-GUARD OK`.
- **Differential fuzzing (`fuzz_native.py` seeds 1..300 across `--interp`, `-O0`, `-O1`, `-O2`):** `300 programs (interp/-O0/-O1/-O2), 0 differences`.
- **Targeted `axtest.py`:** `tests/run/opt_o2_pipeline` (PASS), `tests/run/tls_clobber` (PASS, incl. `opcode_semantics.test` & `opcode_table.test`), `tests/run/slot_to_register` (PASS), `tests/conformance/p15` (PASS), `tests/mc` (PASS, incl. updated `-O2` golden `mc/isel_peephole/isel_peephole_mi.ax [mi]` shrunk from 3937B to 2519B). Total 336/336 PASS.
- **`axtest.py --smoke`:** 59/59 PASS.
- **`archcheck.py`:** 293 files scanned, 0 violations.
- **`harness_check.py`:** `HARNESS OK`.

## Files changed
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/opt/mod.ax
- compiler/target/x64/isel.ax
- tests/mc/isel_peephole/isel_peephole_mi.mi
- tests/run/opt_o2_pipeline/bool_forward.ax
- tests/run/opt_o2_pipeline/o2_distinct_and_equiv.py
- tests/run/opt_o2_pipeline/o2_distinct_and_equiv.test
- tests/run/opt_o2_pipeline/u64_mul_div_bounds.ax
- tests/run/opt_o2_pipeline/u64_mul_overflow_trap.ax

STATUS: COMPLETE round=0
