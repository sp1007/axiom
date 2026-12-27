# T799s QA Report

## Round 0

### Scope & Audit Summary
Gated T799s (`E18.8 — Fused checked arithmetic (add; jo panic), cold panic outlining, and shorter x64 instructions`) exclusively inside `build-snap-T799s/`.

**What passed:**
- **Stage-3 fixed-point & binary size (`build-snap-T799s/`):**
  - `python tools/build_axiomc.py --stage 3` -> `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 5825228ae1ddeb507c17be98ce8cc3c66effc3d55a231ba0026a99b66870897b (7172096 bytes)`, `STAGE0-GUARD OK`.
  - Binary size: `9,751,552` bytes (pre-T799s) -> `7,172,096` bytes (**`-26.45%`**, exceeds `>= 10%` target).
  - Note: reduced stage-1 bundle hit `axiomc1: stage-1 stub reached #00457` and fell back cleanly to the complete stage-1 bundle (non-blocking; stub list can be refreshed with `tools/bootstrap.py --record-stage1-stubs`).
- **Benchmarks (`tools/bench/vs_c/run.py --axiomc build/axiomc2.exe --std-root std --only array_sum,slice_sum,closure_call,matrix,fib_calls --runs 5 --min-time 0.4`):**
  - `array_sum`: `1367.2 ns / 402.8 ns` = **3.4x** (`<= 5x` PASS)
  - `slice_sum`: `1318.4 ns / 402.8 ns` = **3.3x** (`<= 5x` PASS)
  - `closure_call`: `3222.7 ns / 830.1 ns` = **3.9x** (`<= 5x` PASS)
  - `matrix`: `131835.9 ns / 18310.5 ns` = **7.2x** (`<= 10x` PASS)
  - `fib_calls`: `553385.4 ns / 406901.0 ns` = **1.4x** (`<= 1.7x` PASS)
- **Differential fuzzing (`tools/bench/vs_c/fuzz_native.py --axiomc build/axiomc2.exe --std-root std --seed 700 --count 150`):**
  - `150 programs, 0 differences` across `--interp`, `-O0`, `-O1`.
- **Flags preservation & encoding audit (`encode.ax`, `frame.ax`, `isel.ax`, `objemit.ax`, `session.ax`):**
  - `mi_flags_effect` classifies `X64_MI_ASSERT` as `FLAGS_USE` and `X64_MI_MOVZX`/`X64_MI_MOVSX` as `FLAGS_PRESERVE`; `x64_flags_are_dead_after` stops on `FLAGS_USE`, so `xor r32, r32` narrowing never clobbers flags before `X64_MI_ASSERT`.
  - `X64_MI_MUL` declares `RAX | RDX` in `mi_inst_phys_def_mask`.
  - `tests/run/tls_clobber/opcode_semantics.test` (GNU `objdump` verification) PASSes for all opcodes `< 100` (including `X64_MI_MOVZX = 74`, `X64_MI_MOVSX = 75`, and 32-bit `X64_MI_XOR`).
  - Manual `objdump -d` on `-O1` `hot_loop_checked_arith.ax` confirms fused `add $0x1,%r11; jb <cold_stub>`, `cmp $0x80,%r11; jae <cold_stub>`, `mov $0xffffffff80000000,%rdx` (`x64_mov_ri_sx32`), and `movslq %ecx,%rcx` (`x64_movsxd_rr`) decode cleanly.
  - `--panic unwind` + LIFO `Drop` order verified on signed overflow trap (`-O0` and `-O1` both emit `start\ndrop:2\ndrop:1\n`, stderr `panic: arithmetic overflow`, exit `101`).
- **Native-evidence spot-proof (step 4a):**
  - Mutated `tests/run/opt_fused_checks/hot_loop_checked_arith.ax` expected stdout in `build-snap-T799s/` (`158720` -> `158721`), ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter "run/opt_fused_checks/hot_loop_checked_arith"` -> all 3 legs (`[interp]`, `[native]`, `[native-O1]`) FAILED at byte 5 (`TOTAL 3 PASS 0 FAIL 3`, `WEAK-NATIVE 0`), then restored.
- **Own + QA adversarial tests (`tests/run/opt_fused_checks/`):** All 11 tests (8 task tests + 3 QA adversarial tests) PASSED across all modes, `WEAK-NATIVE 0`.
- **Checks:** `taskctl.py changes T799s` exit 0 (0 `REFUSED`), `harness_check.py` `HARNESS OK`, `archcheck.py` `293 files scanned, 0 violations`, `memgate` `MEMGATE PASS` (5 workloads, milestone M2).

### Findings (FAIL — 3 findings)

1. **F1 — `encode/encode_tables_current.test` FAIL (out-of-date generated encode table):**
   - **Location:** `compiler/target/x64/encode.ax` vs `tests/encode/axiom/gnu_as_vectors.ax`.
   - **Expected vs Actual:** `encode/encode_tables_current.test` requires `tests/encode/axiom/gnu_as_vectors.ax` to contain a verbatim up-to-date copy of `compiler/target/x64/encode.ax` regenerated via `python tools/gen_encode_tests.py`. After T799s edited `encode.ax`, `gnu_as_vectors.ax` was not regenerated.
   - **Repro:** `python tools/axtest.py --compiler build/axiomc2.exe --filter "encode/encode_tables_current.test"` -> `FAIL: verbatim copy of compiler/target/x64/encode.ax in tests/encode/axiom/gnu_as_vectors.ax does not match compiler/target/x64/encode.ax on disk. Run python tools/gen_encode_tests.py to regenerate.`
   - **Fix:** Add `tests/encode/axiom/gnu_as_vectors.ax` to T799s's `paths:` (or lock it), run `python tools/gen_encode_tests.py`, and list it in `## Files changed`.

2. **F2 — `-O0` golden parity broken in 4 selfhost test suites (8 failing legs):**
   - **Location:** `compiler/target/x64/encode.ax` (`x64_emit_panic_sequence`, line 2452), `compiler/target/x64/frame.ax` (`x64_emit_mi_body_mc`, lines 7460-7534), `compiler/backend/session.ax` (`backend_emit_mi_body_full_obj`, lines 3882-3910), `compiler/driver/stages/objemit.ax` (`driver_emit_build_mi_body_obj`, lines 534-654).
   - **Expected vs Actual:** Selfhost `-O0` golden tests compare emitted `-O0` machine code / COFF / PE bytes against `axiom0` (`gen_isel_tests.py`, `gen_backend_tests.py`, `gen_driver_tests.py`). T799s kept `-O0` peephole encodings unchanged for `-O0` golden parity, but applied cold panic outlining and the 5-byte `mov edx, msg_len` in `x64_emit_panic_sequence` unconditionally (even at `-O0`).
   - **Failing tests in `taskgate.py`:**
     - `selfhost/isel/qa_isel_all.ax` (`[interp]`, `[native]`, `[native-O1]`): `FAIL qa_isel_diff_golden`
     - `selfhost/backend/qa_backend_interp.ax` (`[interp]`): `FAIL qa_backend_unit`
     - `selfhost/backend/qa_backend_native.ax` (`[native]`, `[native-O1]`): `FAIL qa_backend_unit`
     - `selfhost/driver/qa_driver_full_native.ax` (`[native]`, `[native-O1]`): `FAIL qa_driver_commands_b`
   - **Fix:** Preserve `-O0` inline panic emission + 7-byte `mov rdx, imm32` when `opt_level == 0` (or when `X64_MI_ASSERT` has `op_count < 2`, i.e., unoptimized `-O0` lowering), and enable cold panic outlining + 5-byte `mov edx, msg_len` at `-O1`/`-O2` (or update the `-O0` golden contract only if explicitly approved, though preserving `-O0` parity with `axiom0` is cleaner and matches how `peep_opt_bb_inst` is already gated).

3. **F3 — Missing target-block check in `isel_operands_match_for_reuse` (latent cross-block stale-value soundness bug):**
   - **Location:** `compiler/target/x64/isel.ax`, `isel_operands_match_for_reuse` (lines 8770 and 8789).
   - **Expected vs Actual:** Both the `isel_vreg_slot_load` branch (`bbb`) and the `isel_vreg_indexed_load` branch (`lbb2`) extract the defining basic block of `op_next`, but neither checks `bbb == target_v` or `lbb2 == target_v`. If `op_next` was loaded from the same slot/indexed address in an earlier block (or earlier in `cur_bb` before an intervening store to that slot/memory), `isel_operands_match_for_reuse` checks only `bba == cur_bb` and `no_clobber_from(cur_bb, idxa + 1)` and falsely returns `true`, reusing the post-store arithmetic result for a pre-store operand.
   - **Fix:** Pass `target_v: u32` into `isel_operands_match_for_reuse` and require `bbb == target_v` (slot-load branch) and `lbb2 == target_v` (indexed-load branch).

### `taskgate.py` Summary Block
Command (inside `build-snap-T799s/`):
```
python tools/taskgate.py --task T799s --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T799s.json"
```
- Planned: `461` ids (`own 11`, `affected 433`, `smoke 37`; deduplicated), `14` under `selfhost/`; deferred `2` (`selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`).
- Cache: `CACHED 0, miss 209, uncacheable 252, stored 189, dep_source exact, mismatch none`.
- `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`.
- `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`.
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 47 s`.
- `MEMGATE PASS (5 workload(s), milestone M2)`:
  - `b1_hello_O0`: 0.13 MiB (+1.7%), RSS 9.6 MB (-16.5%) PASS
  - `b1_hello_O1`: 0.13 MiB (+1.7%), RSS 9.7 MB (-17.1%) PASS
  - `b2_json_fmt_O1`: 13.31 MiB (-0.2%), RSS 35.9 MB (-7.0%) PASS
  - `b3_intrinsic_ops_O1`: 17.63 MiB (+0.2%), RSS 56.6 MB (-4.1%) PASS
  - `b4_gen_large_O1`: 8.34 MiB (+1.5%), RSS 49.6 MB (-17.7%) PASS
- `axtest`: `TOTAL 741 PASS 720 FAIL 9 SKIP 12 XFAIL 0` (exit 1).
- `TASKGATE T799s exit=1 (new failures outside the baseline: encode/encode_tables_current.test selfhost/backend/qa_backend_interp.ax selfhost/backend/qa_backend_native.ax selfhost/driver/qa_driver_full_native.ax selfhost/isel/qa_isel_all.ax)`.

## Files changed
- tests/run/opt_fused_checks/qa_fused_widths_and_imm.ax
- tests/run/opt_fused_checks/qa_trap_stderr.ax
- tests/run/opt_fused_checks/qa_trap_bounds_stderr.ax

VERDICT: FAIL round=0

## Round 1

### Scope & Verification Summary
Re-gated T799s inside refreshed `build-snap-T799s/` (HEAD `0649f1e` + 20 changed files; 47 generators, 163 files regenerated; `build/axiomc2.exe` `7,180,800` bytes = `-26.36%` vs `9,751,552` baseline, sha256 `4a41e69c8d7ee0bc1a02ae9f177dd8504f8b62d0e69c4b95d499773de5c1b2b4`).

**Round 0 findings verified FIXED in code & `taskgate.py`:**
- **F1 (`encode/encode_tables_current.test`):** Verified `compiler/target/x64/encode.ax` is verbatim inside `tests/encode/axiom/gnu_as_vectors.ax`; `encode/encode_tables_current.test` **PASS**.
- **F2 (`-O0` golden parity):** Verified `!body.is_opt` preserves inline panic + 7-byte `mov rdx, msg_len` (`x64_emit_panic_sequence`) in `encode.ax`/`frame.ax`/`objemit.ax`/`session.ax`, and gates multi-pass all-GPR `peephole_fold_allocated_moves` on `is_opt`. All 4 Round 0 selfhost suites now **PASS** (`selfhost/isel/qa_isel_all.ax`, `selfhost/backend/qa_backend_interp.ax`, `selfhost/backend/qa_backend_native.ax`, `selfhost/driver/qa_driver_full_native.ax`).
- **F3 (`isel_operands_match_for_reuse` soundness):** Verified `target_v: u32` parameter added and checked (`bbb == target_v`, `lbb2 == target_v`) across all 4 call sites in `compiler/target/x64/isel.ax`.

### Remaining Finding (FAIL — 1 finding)

1. **F4 — `encode/axiom/gnu_as_vectors.ax` FAIL (3 legs: `[interp]`, `[native]`, `[native-O1]`) due to stale `AX0-FIX-ENC-MOVX-REX` xfail in `tools/gen_encode_tests.py`:**
   - **Location:** `tools/gen_encode_tests.py` (lines 471-473, 497-499) and generated `tests/encode/axiom/gnu_as_vectors.ax` (batches 14 and 16).
   - **Root cause:** T799s **fixed** the missing `0x40` REX byte for `spl`/`bpl`/`sil`/`dil` in `x64_movzx_rr` and `x64_movsx_rr` (`compiler/target/x64/encode.ax`), so Axiom now emits the exact GNU `as` bytes (`66 40 0f b6 c4`, `40 0f b6 c4`, etc.). However, `tools/gen_encode_tests.py` still tags those vectors with `xfail_task = "AX0-FIX-ENC-MOVX-REX"` and emits `xfail_chk3`/`xfail_chk4` asserting the **old broken** bytes without `0x40` (`66 0f b6 c4`, `0f b6 c4`, ...).
   - **Fix:** Update `tools/gen_encode_tests.py` so the `AX0-FIX-ENC-MOVX-REX` xfail applies only to the `bootstrap/axiom0` C vector suite (not the Axiom selfhost `gnu_as_vectors.ax`, which now matches GNU `as`), add `tools/gen_encode_tests.py` to T799s's `paths:` (or lock it), and regenerate `tests/encode/axiom/gnu_as_vectors.ax`.

### `taskgate.py` Summary Block (Round 1)
Command (inside `build-snap-T799s/`):
```
python "..\.claude\skills\axiom-tasks\scripts\build_locked.py" -- python tools/taskgate.py --task T799s --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T799s-r1.json"
```
- Planned: `463` ids (`own 11`, `affected 433`, `smoke 38`; deduplicated), `14` under `selfhost/`; deferred `2` (`selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`).
- Cache: `CACHED 0, miss 210, uncacheable 253, stored 190, dep_source exact, mismatch none`.
- `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`.
- `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`.
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 63 s`.
- `MEMGATE PASS (5 workload(s), milestone M2)`:
  - `b1_hello_O0`: 0.13 MiB (+1.7%), RSS 9.7 MB (-15.7%) PASS
  - `b1_hello_O1`: 0.13 MiB (+1.7%), RSS 9.8 MB (-16.2%) PASS
  - `b2_json_fmt_O1`: 13.31 MiB (-0.2%), RSS 35.7 MB (-7.5%) PASS
  - `b3_intrinsic_ops_O1`: 17.63 MiB (+0.2%), RSS 56.6 MB (-4.1%) PASS
  - `b4_gen_large_O1`: 8.34 MiB (+1.5%), RSS 49.6 MB (-17.7%) PASS
- `axtest`: `TOTAL 745 PASS 730 FAIL 3 SKIP 12 XFAIL 0` (exit 1).
- `TASKGATE T799s exit=1 (new failures outside the baseline: encode/axiom/gnu_as_vectors.ax)`.

VERDICT: FAIL round=1

## Round 2

### Scope & Verification Summary
Re-gated T799s inside refreshed `build-snap-T799s/` (HEAD `0649f1e` + 21 changed files; 47 generators, 163 files regenerated; `build/axiomc2.exe` `7,180,800` bytes = `-26.36%` vs `9,751,552` baseline, sha256 `4a41e69c8d7ee0bc1a02ae9f177dd8504f8b62d0e69c4b95d499773de5c1b2b4`).

- **F4 (`tools/gen_encode_tests.py` + `tests/encode/axiom/gnu_as_vectors.ax`):** Verified minimal 2-line diff adding `ax_fixed=(xfail_task is not None)` for the `AX0-FIX-ENC-MOVX-REX` vectors in `x64_movzx_rr`/`x64_movsx_rr`. Confirmed regenerated `tests/encode/axiom/gnu_as_vectors.ax` replaces `xfail_chk4` (missing REX) with strict GNU `as` `chk5` (with `0x40` REX byte), while keeping the `bootstrap/axiom0` C xfail intact.
- **`encode/axiom/gnu_as_vectors.ax`:** **PASS** (41.6s, all 10,211 vectors match exact GNU `as` bytes).
- **`encode/encode_tables_current.test`:** **PASS**.
- **All Round 0 selfhost suites (`selfhost/isel/qa_isel_all.ax`, `selfhost/backend/qa_backend_interp.ax`, `selfhost/backend/qa_backend_native.ax`, `selfhost/driver/qa_driver_full_native.ax`):** **PASS**.
- **F1–F4 all verified fixed; 0 remaining findings.**

### `taskgate.py` Summary Block (Round 2)
Command (inside `build-snap-T799s/`):
```
python "..\.claude\skills\axiom-tasks\scripts\build_locked.py" -- python tools/taskgate.py --task T799s --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T799s-r2.json"
```
- Planned: `463` ids (`own 11`, `affected 433`, `smoke 38`; deduplicated), `14` under `selfhost/`; deferred `2` (`selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`).
- Cache: `CACHED 250, miss 32, uncacheable 253, stored 12, dep_source exact, verification sample seed=371727128 n=20 of 178 hits, mismatch none, rejected {}, producer snapshot`.
- `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`.
- `Baseline: BASELINE OK`, `Failing ids: none`.
- `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`.
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 51 s`.
- `MEMGATE PASS (5 workload(s), milestone M2)`:
  - `b1_hello_O0`: 0.13 MiB (+1.7%), RSS 9.6 MB (-16.5%) PASS
  - `b1_hello_O1`: 0.13 MiB (+1.7%), RSS 9.8 MB (-16.2%) PASS
  - `b2_json_fmt_O1`: 13.31 MiB (-0.2%), RSS 35.9 MB (-7.0%) PASS
  - `b3_intrinsic_ops_O1`: 17.63 MiB (+0.2%), RSS 56.6 MB (-4.1%) PASS
  - `b4_gen_large_O1`: 8.34 MiB (+1.5%), RSS 49.6 MB (-17.7%) PASS
- `axtest`: `TOTAL 745 PASS 733 FAIL 0 SKIP 12 XFAIL 0` (exit 0).
- `TASKGATE T799s exit=0`.

VERDICT: PASS round=2
