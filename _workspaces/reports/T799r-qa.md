# T799r QA Report

## Round 0

### Summary
Gate **PASS** on snapshot `build-snap-T799r/` (rebuilt Stage-3 on exact `HEAD 1755406` + T799r). All acceptance criteria, adversarial soundness audits, fresh-seed differential fuzzing across `--interp`/`-O0`/`-O1`/`-O2`, independent `vs_c` benchmarks, `memgate`, `archcheck`, `harness_check`, fixed-point, and `stage0-guard` checks pass.

### Change-set & Scope Check
- Command: `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799r`
- Result: exit 0, 0 `REFUSED` lines. Stages T799r's 10 files + `_workspaces/reports/T799r-report.md` + `_workspaces/reports/T799r-qa.md` + 2 QA adversarial test files under `tests/run/opt_o2_pipeline/`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in `build-snap-T799r/`): `HARNESS OK` (exit 0).

### Stage-3 Fixed-Point & Stage0-Guard (`build-snap-T799r/`)
- Command: `python tools/build_axiomc.py --stage 3 --cache-dir "../_workspaces/artifacts/compiler-cache"`
- Result:
  - `STAGE2 (O1) OK`: `9,760,256` bytes, `sha256=a1db28bd94c0abce`, `peak_ws=971.0MB`, `peak_commit=963.5MB`
  - `STAGE3 (O1) OK`: `9,760,256` bytes, `sha256=a1db28bd94c0abce`, `peak_ws=969.0MB`, `peak_commit=962.8MB` (`+0.6%` vs `956.8 MB`, `< 5%`)
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == a1db28bd94c0abcec562fdf110f2140bcc95bef58271473d44d6d7cfe8ff78c5`
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 7 smoke programs (O1, incl. Xin chào thế giới).

### Task Gate (`tools/taskgate.py` in `build-snap-T799r/`)
- Command: `python tools/taskgate.py --task T799r --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "../_workspaces/artifacts/compiler-cache" --json-out "../_workspaces/artifacts/taskgate-T799r.json"`
- Scope: 537 planned ids (own 5, affected 510, smoke 37; deduplicated; 16 under `selfhost/`; 6 heavy selfhost bundles deferred to periodic full run; 0 unmatched changed files).
- Smoke draw: `seed=478625129` (always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 34 group picks).
- Initial run: `TOTAL 867 PASS 854 FAIL 1 SKIP 12 XFAIL 0` — the sole failure was a `u64` addition overflow bug in our newly added `tests/run/opt_o2_pipeline/qa_adversarial_o2.py` (`c = u64::MAX` added directly to `d`). Fixed to XOR accumulation in the main tree, refreshed snapshot (`taskctl.py snapshot T799r`), and re-ran `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal tests/run/opt_o2_pipeline`:
  - `TOTAL 11 PASS 11 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `archcheck`: clean (`293 files scanned, 0 violations`, exit 0).
- `smoke-check (tests/smoke.list)`: OK.
- `WEAK-NATIVE`: `0 in the task's own/changed tests`.

#### `memgate` (`tools/memgate.py`, corpus small, milestone M2)
| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---:|---:|---:|---|---|
| `b1_hello_O0` | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.4 (-9.6 %) | `rss_mb<=32` | PASS |
| `b1_hello_O1` | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | `rss_mb<=32` | PASS |
| `b2_json_fmt_O1` | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.1 (-3.9 %) | `rss_mb<=64` | PASS |
| `b3_intrinsic_ops_O1` | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.6 (-2.4 %) | `rss_mb<=128` | PASS |
| `b4_gen_large_O1` | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.1 (-15.3 %) | `rss_mb<=192` | PASS |

`MEMGATE PASS (5 workload(s))`

### Adversarial Codegen & Optimizer Soundness Audit
1. **`isel_bool_def_is_normal` (`compiler/target/x64/isel.ax:8335-8355`):**
   - Verified `LIR_INST_LOAD` of 1-byte unsigned `bool` always zero-extends to 64 bits via `SHL 56` + `SHR 56` (`isel.ax:6998-7004`); comparisons and overflow checks emit `SETCC` + `AND 1`; `LIR_INST_NOT` chains (up to 4 steps) emit `XOR 1`, preserving upper-56-bit zeros. Call returns (`LIR_INST_ABI_RESULT`), narrowing casts, and non-bools return `false`.
   - `isel_opt_pass3_aliases` requires non-escaped single-store slot (`slot_st_base[s] == 1`), same basic block, matching epoch (invalidated by calls, atomics, inline asm, volatile mem), single-def `st_vv` in the same block, and non-cross-BB `dv`.
2. **`mul` / `div` replacement & clobber masks (`isel.ax`, `frame.ax`):**
   - Verified `X64_MI_MUL` and `X64_MI_DIV` in `frame.ax` have def mask `0x00000005u32` (`RAX | RDX`), appropriate use masks (`RAX | op0` for `MUL`; `RAX | RDX | op0` for `DIV`), and flag-clobber markings (`frame.ax:2392, 2457, 2477, 2592, 4548, 4558`).
   - Verified `tests/run/tls_clobber/opcode_semantics.test` and `opcode_table.test` PASS in `taskgate`.
   - Verified constant-divisor folding preserves `i64::MIN / -1`, `i64::MIN % -1`, `i8::MIN / -1`, `i8::MIN % -1`, `u64 / 0`, `u64 % 0`, and 64-bit `u64` mul overflow traps (`2^32 * 2^32`, `2^63 * 2`, `(2^64-1) * 2`) with exit 101 across `--interp`, `-O0`, `-O1`, `-O2`.
3. **`-O2` MIR pipeline (`compiler/opt/mod.ax:opt_run_o2_in_arena`):**
   - Verified `o2_compute_scalar_safe_locals` excludes static/TLS/const, non-scalar, `MIR_RVALUE_REF` (sole address-of rvalue in `compiler/mir/mir.ax`), atomic, and inline-asm locals.
   - Verified `o2_fold_const_div_overflows` preserves div-by-zero checks and signed `rhs == -1` overflow checks.
   - Verified `o2_prop_lt_guards` only follows single-predecessor `GOTO`/`ASSERT` chains (never crossing calls/drops), stops on sync barriers and writes to `x`/`y`, and preserves overflow traps when `x` is mutated or address-taken.
   - Verified `o2_local_cse_and_copy_prop` is strictly intra-block, skips `DIV`/`REM` binary ops, and invalidates on writes, barriers, and `StorageLive`/`StorageDead`.
4. **Fresh-seed differential fuzzing (in `build-snap-T799r/`):**
   - `python tools/bench/vs_c/fuzz_native.py --axiomc build/axiomc2.exe --std-root std --seed 500 --count 100`: `100 programs, 0 differences`.
   - Wrapper over `fuzz_native.gen(s)` for seeds `600..699` across `--interp`, `-O0`, `-O1`, `-O2`: `100 programs (seeds 600..699, interp/-O0/-O1/-O2), 0 differences`.
5. **Independent `vs_c` benchmark verification (`build-snap-T799r/`):**
   - Command: `python tools/bench/vs_c/run.py --axiomc build/axiomc2.exe --std-root std --runs 3 --min-time 0.25`
   - Result: 13/17 benchmarks distinct from `-O1`; geometric mean `ax -O2 / gcc -O1 = 6.42x` (target `<= 6.5x`), `matrix = 20.97x` (`<= 25x`), `sort_insert = 10.53x` (`<= 12x`), `bytes_clear = 7.04x` (`<= 12x`), `div_shift = 6.21x` (`<= 7x`).
6. **Native-evidence spot-proof (Step 4a):**
   - Mutated `tests/run/opt_o2_pipeline/bool_forward.ax` in `build-snap-T799r/` (`15 4950` -> `15 9999`) and ran `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache tests/run/opt_o2_pipeline/bool_forward.ax`:
     - Observed `FAIL` on `[interp]`, `[native]`, and `[native-O1]` (`TOTAL 3 PASS 0 FAIL 3`). Restored file afterward.

### Findings
None (0 FAIL findings).

### Follow-ups (non-blocking notes)
1. **Stage-1 stub list refresh:** `build_axiomc.py` logged `WARNING: build_axiomc: the reduced stage-1 bundle failed (axiomc1: stage-1 stub reached #00457); rebuilding stage 1 from the complete bundle` before succeeding with `STAGE0-GUARD OK`. Regenerating the stub list (`python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`) in a follow-up will restore the faster reduced stage-1 build.
2. **Defensive hardening in `o2_prop_lt_guards` (`compiler/opt/mod.ax`):** Initializing `preds[0] = 1u32` (accounting for the implicit function entry edge to `bb0`) and checking `(*st).place.proj_count == 0` before taking `dst_ty_v` from `dst_lv` would make the pass resilient to future MIR shapes (currently unreachable because `bb0` has no back-edges and MIR lowers `<` to a fresh `bool` temp).

## Files changed
- tests/run/opt_o2_pipeline/qa_adversarial_o2.py
- tests/run/opt_o2_pipeline/qa_adversarial_o2.test

VERDICT: PASS round=0
