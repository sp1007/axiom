# T473c QA Report

## Round 0

### 1. Change-set & Harness Checks (repo root)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T473c`: exit `0`, 0 `REFUSED` lines (19 staged files: `_workspaces/reports/T473c-report.md`, `_workspaces/reports/T473c-qa.md`, `std/arch/x86_64.ax`, `compiler/mir/builder.ax`, `compiler/lir/builder.ax`, `compiler/interp/interp.ax`, 11 files under `tests/run/simd/arch_x86_64/`, 2 files under `tests/ui/simd/arch_x86_64/`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit `0`).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T473c`: exit `0`, `HEAD e1375bd + 19 changed, 0 deleted`, `bundles regenerated in build-snap-T473c: 47 generator(s), 163 file(s), 31.0s`.

### 2. Per-Task Gate (`taskgate.py` in `build-snap-T473c`)
Command:
```
python tools/taskgate.py --task T473c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out _workspaces/artifacts/taskgate-T473c.json
```
Results:
- Planned: `942 ids (own 8, affected 912, smoke 35; deduplicated), 21 under selfhost/`
- Unmatched changed files: `none`; deferred to periodic full run: 13 selfhost ids (`selfhost/abi/qa_abi_lir_lower.ax`, `selfhost/backend/qa_backend_{interp,native}.ax`, `selfhost/driver/qa_driver_full_{interp,native}.ax`, `selfhost/interp_opt/qa_interp_opt_{interp,native}.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_{diff,smoke}.ax`, `selfhost/opt/qa_opt_pipeline.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_{interp,native}.ax`, `selfhost/verify/qa_verify_pipeline.ax`).
- Smoke: `seed=1160328654` (`smoke-check (tests/smoke.list): OK; est. worst-case draw 28 s`).
- Cache: `CACHED 0, miss 298, uncacheable 629, stored 265, dep_source exact, verification sample seed=572505496 n=15 of 15 hits, mismatch none, rejected {}, producer snapshot`.
- `archcheck`: `clean (exit 0) archcheck: 271 files scanned, 0 violations`.
- `WEAK-NATIVE`: `28 in the run; 0 in the task's own/changed tests`.
- `axtest`: `TOTAL 1819 PASS 1805 FAIL 1 SKIP 13 XFAIL 0` (including `selfhost/abi/bundles_current.test`, `selfhost/lir/bundles_current.test`, `selfhost/mir/bundles_current.test`, `selfhost/lir/qa_lir_from_ax.ax`, `selfhost/mir/qa_mir_builder_and_drop.ax`, `selfhost/interp/qa_interp_all.ax`, `selfhost/drop/qa_drop_all.ax`).
- **Pre-existing failure outside baseline (not caused by T473c)**: `link/dll/gnu_ld_run.test` (`4/1347` GNU ld cross-linked tests failed):
  1. `eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax` (`AX_CAP_CONFLICT_READ` at line 83 — introduced by HEAD~1 `82cbf764` T514h borrow-check fix).
  2. `opt_bce/qa_round1_soundness_regressions.ax` (`AX_CAP_CONFLICT_MUT` at line 159 — introduced by HEAD~1 `82cbf764` T514h).
  3. `simd/fma_fallback/freestanding_f64x2.ax` (`undefined reference to 'main'` — freestanding `@entry pub fn _start()` test from T472a linked against `axiom_rt.obj` by `gnu_ld_run_oracle.py`).
  4. `simd/fma_fallback/freestanding_no_float_import.ax` (same T472a freestanding test).
  None of T473c's own tests failed GNU ld cross-linking, and T473c does not touch borrow checking, freestanding entry points, or `gnu_ld_run_oracle.py`.

### 3. Native-Evidence Check & Spot-Proof
- All native-executed tests under `tests/run/simd/arch_x86_64/` (`stream_prefetch_fences.ax`, `value_intrinsics.ax`, `qa_prefetch_null_and_direct_import.ax`) assert exact `stdout:` bytes in `[interp]`, `[native]`, and `[native-O1]` (`WEAK-NATIVE 0`).
- `check_arch_asm.test` compiles `arch_asm_forms.ax` to COFF and disassembles with `objdump -d -w`, verifying all 11 mnemonics (`prefetcht0`, `prefetcht1`, `prefetcht2`, `prefetchnta`, `movntdq`, `movntps`, `movntpd`, `sfence`, `lfence`, `mfence`, `pause`) in `emit_prefetch_and_nt`.
- **Spot-proof** (in `build-snap-T473c` only, then restored): mutated expected stdout in `tests/run/simd/arch_x86_64/stream_prefetch_fences.ax` from `164\n` to `165\n` and ran `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter stream_prefetch_fences --no-cache --verbose` -> `TOTAL 3 PASS 0 FAIL 3` (`[interp]`, `[native]`, `[native-O1]` all failed at byte 33: expected `165\n`, got `164\n`; `MUTATION_RC=1`), then restored.

### 4. Spec Audit & Adversarial Boundary Tests
- Audited `std/arch/x86_64.ax`, `compiler/mir/builder.ax` (`mb_dotted_is_std_arch_x86_64`, `mb_try_build_x86_64_arch_call`), `compiler/lir/builder.ax` (`lower_atomic_stmt` prefetch/non-temporal vec load/store), `compiler/interp/interp.ax` (`exec_atomic_stmt`), and x64 lowering (`isel.ax` / `frame.ax` locality mapping `0=NTA, 1=T2, 2=T1, 3=T0`). Matches `SPEC-43 AXS-SBE-003`, `AXS-SBE-043`, `AXS-SBE-050..051`, and `ADR-0056`.
- Added 3 adversarial tests in the main tree under `tests/run/simd/arch_x86_64/`, refreshed `build-snap-T473c` via `taskctl.py snapshot T473c`, and re-ran:
  `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter arch_x86_64 --no-cache --verbose -j 2`
  -> `TOTAL 17 PASS 17 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.

### 5. Findings
None.

### 6. Follow-ups (for architect)
- Pre-existing at HEAD `e1375bd8`: `link/dll/gnu_ld_run.test` fails on 4/1347 tests (`eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax` and `opt_bce/qa_round1_soundness_regressions.ax` due to `82cbf764` T514h borrow-check enforcement; `simd/fma_fallback/freestanding_f64x2.ax` and `freestanding_no_float_import.ax` because `gnu_ld_run_oracle.py` links `axiom_rt.obj` for `--profile freestanding` `@entry _start()` tests). Needs baseline entry or fix task.

## Files changed
- tests/run/simd/arch_x86_64/qa_prefetch_null_and_direct_import.ax
- tests/run/simd/arch_x86_64/qa_nt_load_misaligned_16.ax
- tests/run/simd/arch_x86_64/qa_nt_store_null.ax

VERDICT: PASS round=0
