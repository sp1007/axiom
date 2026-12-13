# T514e QA

## Round 0

### Scope & Pre-flight Checks
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514e`: exit 0, 0 `REFUSED` lines (18 engineer files + 2 QA tests + reports staged; 3 expected `WARN` outside-paths lines for `std/alloc/arena.ax`, `std/alloc/vec_iter.ax`, `tests/std/project/arena_drop_oracle.py`, none overlapping any other running task).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T514e`: exit 0 (`HEAD 93604de + 19 changed, 3 deleted file(s) of T514e`; `bundles regenerated in build-snap-T514e: 47 generator(s), 163 file(s), 31.9s`).
- Old-path grep across `std/`, `compiler/`, `tests/` in `build-snap-T514e/`: zero active code references to `std.core.arena` or `std.core.iter.adapters.vec_iter` (only a comment in `tests/std/project/arena_drop.test:1`).

### Build & Fixed-Point Verification (in `build-snap-T514e/`)
- `python tools/build_axiomc.py --out build --stage 3`: exit 0 — `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 30778089fe2c2b7d02d802657e79e7732e344f1db802081978cb770386074914` (11196416 bytes).
- `archcheck`: `271 files scanned, 0 violations` (exit 0).

### Acceptance Suites (direct verification in `build-snap-T514e/` with `--no-cache`)
- `std/freestanding_core`: `TOTAL 30 PASS 30 FAIL 0 SKIP 0 XFAIL 0` (includes `spec52_example2_dma.ax` [interp/native/native-O1], `zero_os_imports.test` auditing `std/core`, `std/alloc`, `std/mem` with zero `std/core` `host.heap_*` users, `foreign_dma.ax`, `global_alloc_static_bump.ax`, `ui_dma_*`, and both QA tests).
- `std/project`: `TOTAL 2 PASS 2 FAIL 0 SKIP 0 XFAIL 0`.
- `std/collections`: `TOTAL 14 PASS 14 FAIL 0 SKIP 0 XFAIL 0`.
- `std/arena`: `TOTAL 17 PASS 17 FAIL 0 SKIP 0 XFAIL 0`.

### Native-Evidence Spot-Proof (Step 4a)
- Mutated `build-snap-T514e/tests/std/freestanding_core/spec52_example2_dma.ax` (`return 42i32` -> `return 41i32`) and ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter spec52_example2_dma.ax --verbose`:
  - Mutated: `TOTAL 3 PASS 0 FAIL 3` (`[interp]`, `[native]`, `[native-O1]` all failed with `exit code 41, expected 42`).
  - Restored: `TOTAL 3 PASS 3 FAIL 0` (`[interp]`, `[native]`, `[native-O1]` all passed).
- `WEAK-NATIVE`: `0 in the task's own/changed tests`.

### taskgate T514e (`tools/taskgate.py`)
Command (in `build-snap-T514e/`):
`python tools/taskgate.py --task T514e --compiler build/axiomc2.exe --build-dir build --cache-dir ../_workspaces/artifacts/axtest-cache --exclude-requires axiom0-internal -j 2 --json-out ../_workspaces/artifacts/taskgate-T514e.json`

- root `D:/projects/compiler/new lang/build-snap-T514e`, HEAD `93604de60a37`, compiler `build/axiomc2.exe`, `-j 2`
- planned: 607 ids (own 15, affected 571, smoke 36; deduplicated), 94 under `selfhost/`
- wall time: 8173.4 s (axtest 8123.9 s)
- `archcheck`: clean (`271 files scanned, 0 violations`)
- `smoke-check (tests/smoke.list)`: OK
- `Cache`: `CACHED 0, miss 62, uncacheable 545, stored 49, dep_source exact, mismatch none`

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 15 | 34 | 34 | 0 | 0 | 0 | 0 |
| affected | 571 | 1286 | 1277 | 6 | 3 | 0 | 0 |
| smoke | 36 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 607 | 1347 | 1338 | 6 | 3 | 0 | 0 |

### Triage of 4 Affected-Set Non-Baseline Failures (All Proven Not Caused by T514e)
T514e touches zero files under `compiler/`, so `build/axiomc2.exe` is byte-identical to HEAD `93604de`. Extracting pure HEAD `93604de` `std/` (`git archive 93604de std`) into `build/head_std_root/std` and re-testing:
1. `conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax`: fails identically at pure HEAD `93604de` (`error[AX_CAP_CONFLICT_MUT]` at line 85:24, `bank.tx_byte.val = 0x42u8;`). Pre-existing at HEAD (T514d).
2. `run/opt_bce/opt_bce_engine.test` (`tests/run/opt_bce/qa_round1_soundness_regressions.ax:159`): fails identically at pure HEAD `93604de` (`error[AX_CAP_CONFLICT_MUT]` at line 159:13, `a = Pair { x: 99, y: 99 };`). Pre-existing at HEAD (T514d).
3. `conformance/p15/e15_3_loops_bce/e15_3_loops_bce_oracle.test` (`tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax:344`): fails identically at pure HEAD `93604de` (`error[AX_CAP_CONFLICT_MUT]` at line 344:13, `a = Pair { x: 99, y: 99 };`). Pre-existing at HEAD (T514d).
4. `selfhost/typeck/qa_typeck_all.ax`: crashed transiently (`exit 4294967295`) during parallel `-j 2` run alongside `qa_typeck_traits_all.ax`. Re-run alone with `--no-cache`: `TOTAL 3 PASS 3 FAIL 0` (`[interp]`, `[native]`, `[native-O1]`) both against pure HEAD `93604de` `std/` and against T514e's `std/`.

### Adversarial Tests Added (Step 5)
- `tests/std/freestanding_core/ui_dma_view_while_transfer.ax`: verifies the T514d/T514e borrow-exclusion seam — holding a `mut_view` from `DmaBuffer.as_mut_view()` (imported via `std.mem.DmaBuffer`) across `DmaBuffer.start_transfer()` is statically rejected with `AX_CAP_OUTLIVES_OWNER`.
- `tests/std/freestanding_core/qa_core_atomic_reexport.ax`: exercises the `std.core.atomic` re-export surface (`Atomic`, `AtomicU32`, `AtomicBool`, `Ordering`, `CasResult`, `fence`, `compiler_fence`, `spin_loop_hint`, `is_lock_free`) together with `std.mem.DmaBuffer.as_view()` / `as_mut_view()` under `--profile freestanding` (`exit: 42`, interp + native + native-O1).

### Follow-ups (for architect)
- Pre-existing HEAD `93604de` (T514d) `AX_CAP_CONFLICT_MUT` regressions outside `_workspaces/baseline-failures.txt`:
  - `conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax`
  - `conformance/p15/e15_3_loops_bce/e15_3_loops_bce_oracle.test`
  - `run/opt_bce/opt_bce_engine.test`

### Findings
- None.

## Files changed
- tests/std/freestanding_core/ui_dma_view_while_transfer.ax
- tests/std/freestanding_core/qa_core_atomic_reexport.ax

VERDICT: PASS round=0
