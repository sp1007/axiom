# T428b Report — Drop the awaited sub-future when its `.await` completes (AXS-ASY-043 item 3)

## Summary
Implemented `SPEC-33 AXS-ASY-043` item 3 in `compiler/mir/async_lower.ax`: when an awaited sub-future returns `Poll.Ready(val)` in `bb_ready_k`, after restoring live locals, moving the output out into `dest_place`, and setting `(*self).state_tag = 0xFFFF_FFFEu32`, `bb_ready_k` now terminates with `MIR_TERM_DROP` on `(*_1).(subfut_field_idx)` targeting `resume_bb` instead of `MIR_TERM_GOTO`.

### Key invariants verified
- **Ready-path drop (`AXS-ASY-043` item 3):** `mir_drop_elaborate` expands `drop((*_1).(subfut_field_idx))` into the sub-future's full recursive `Drop` glue (calling `Drop.drop` and dropping fields in reverse order), simplifies it to a plain `goto resume_bb` when the sub-future needs no drop, and turns it into a no-op state-tag switch when the sub-future is a completed `async fn` coroutine (`STATE_COMPLETED = 0xFFFF_FFFFu32`).
- **State-tag discipline & cancellation glue (`AXS-ASY-044`):** `(*_1).0` is set to `0xFFFF_FFFEu32` (`STATE_PANICKED`/`STATE_CANCELLED`) before dropping `(*_1).(subfut_field_idx)`. Dropping a suspended coroutine in state `k + 1` via `drop_expand_coroutine` (`compiler/mir/drop.ax`) drops only `(*self).sub_fut_k` and live locals at `SP_k` in reverse order, never double-dropping any previously completed sub-future.
- **Synchronous `block_on` parity:** `block_on(fut)` and `spawn_local` / `block_on` of an `async fn` awaiting `fut` now produce the exact same drop count (`1`).
- **E11.6 async I/O cancellation inside tasks:** Removed the `block_on` in `main` ("follow-up F5") workaround from `tests/conformance/p11/e11_6_async_io/cancel_token_reads.ax` so TCP/UDP `CancelRace` reads run inside spawned tasks while preserving its exact `stdout:`. Added `tests/conformance/p11/e11_6_async_io/direct_race_in_task.ax` covering `CancellationToken` TCP read race, `with_io_timeout_ms` TCP read race, and token-cancelled file read inside spawned tasks with zombie reclamation (`zombies=0`, `reclaimed=3`, `inflight=0`).
- **Pre-existing trace test updated:** `tests/run/async/oracle_trace/qa_branch_suspend_cancel_trace.ax` had the pre-fix bug baked into its `// stdout:` (missing `branch_yield_drop=10` and `branch_yield_drop=20` after `y1.await` and `y2.await` completed). Updated its `// stdout:` to the AXS-ASY-043-compliant output (lock widened in `2c294b2b`).

## HEAD Failure Reproductions (before fix, HEAD `930c131d`)
Tested with HEAD Stage 1 compiler (`build-snap-T428b/build/axiomc1.exe`, sha256 `54b915a756b9a9ff`):
- `run/async/await_operand_drop/basic_repro.ax` (`interp`, `native`, `native-O1`): FAIL — expected `async_task=7:1`, actual `async_task=7:0` (`block_on` dropped once, `async fn` dropped 0 times).
- `run/async/await_operand_drop/loop_and_branch_await.ax` (`interp`, `native`, `native-O1`): FAIL — expected `loop=10:4 branch=20:2`, actual `loop=10:0 branch=20:0`.
- `run/async/await_operand_drop/ready_vs_pending.ax` (`interp`, `native`, `native-O1`): FAIL — expected `ready_async=11:1`, actual `ready_async=11:0`.
- `run/async/await_operand_drop/nested_async_drop_order.ax` (`interp`, `native`, `native-O1`): FAIL — expected `leaf_drop\ninner2_drop\n...`, actual `inner2_drop\n...` (`leaf_drop` never ran).
- `run/async/await_operand_drop/suspended_drop_once.ax` (`interp`, `native`, `native-O1`): FAIL — expected `ready0_drop\npend1_drop\n...`, actual `pend1_drop\n...` (`ready0_drop` never ran).
- `conformance/p11/e11_6_async_io/direct_race_in_task.ax`: `[interp]` FAIL — expected `reclaimed=3`, actual `reclaimed=0`; `[native]` & `[native-O1]` TIMEOUT (90s) because un-dropped I/O futures never cancelled their in-flight ops.

## Build & Fixed-Point Verification (`build-snap-T428b/`)
- Command: `python tools/build_axiomc.py --out build --root . --stage 2`
- `STAGE1 OK`: `axiomc1.exe` (`35516928` bytes, `sha256=5c48a5608df931ca`)
- `SEED-A (O1) OK`: `axiomc_A.exe` (`9538560` bytes, `sha256=4849e36a7a2769b2`)
- `STAGE2 (O1) OK`: `axiomc2.exe` (`9538560` bytes, `sha256=4849e36a7a2769b2`)
- `STAGE3 (O1) OK`: `axiomc3.exe` (`9538560` bytes, `sha256=4849e36a7a2769b2`)
- `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 4849e36a7a2769b24388be51e67626aab5fb6f11c9cf9e62aeea2da885979485`
- `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke programs (`O1`, incl. `Xin chào thế giới`).

## Test & Gate Results (`build-snap-T428b/`)
- **Targeted tests** (`--filter run/async/await_operand_drop --filter conformance/p11/e11_6_async_io/direct_race_in_task --filter conformance/p11/e11_6_async_io/cancel_token_reads --no-cache -j 2 --verbose`):
  - `TOTAL 21 PASS 21 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all PASS in `interp`, `native`, `native-O1`).
- **Required suites** (`--filter run/async --filter mir/async --filter std/async --filter conformance/p11 --filter selfhost/mir --filter bundles_current -j 2`):
  - `509/512` passed on initial run (`WEAK-NATIVE 0`); the sole 3-mode diff was `run/async/oracle_trace/qa_branch_suspend_cancel_trace.ax` (pre-fix stdout). After updating its `// stdout:` and syncing snapshot, `qa_branch_suspend_cancel_trace.ax` passed `3/3` (`interp`, `native`, `native-O1`, `--no-cache`, `WEAK-NATIVE 0`).
- **Taskgate** (`python tools/taskgate.py --task T428b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428b.json`):
  - `TASKGATE T428b exit=0`
  - `axtest`: `TOTAL 450 PASS 448 FAIL 0 SKIP 2 XFAIL 0` (own: `18/18`, affected: `393/395` with 2 skipped, smoke: `57/57`)
  - `WEAK-NATIVE`: `0` in own/changed tests (`3` in unrelated run tests)
  - `Baseline`: `BASELINE OK`, `Failing ids: none`
  - `archcheck`: `clean (exit 0) — 252 files scanned, 0 violations`
  - `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 56 s`
- **Hygiene (main repo root):**
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428b`: `0 REFUSED` (all 10 changed files cleanly staged).
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed
- `compiler/mir/async_lower.ax`
- `tests/run/async/await_operand_drop/basic_repro.ax`
- `tests/run/async/await_operand_drop/loop_and_branch_await.ax`
- `tests/run/async/await_operand_drop/ready_vs_pending.ax`
- `tests/run/async/await_operand_drop/nested_async_drop_order.ax`
- `tests/run/async/await_operand_drop/suspended_drop_once.ax`
- `tests/conformance/p11/e11_6_async_io/direct_race_in_task.ax`
- `tests/conformance/p11/e11_6_async_io/cancel_token_reads.ax`
- `tests/run/async/oracle_trace/qa_branch_suspend_cancel_trace.ax`

## Status
STATUS: COMPLETE round=0
