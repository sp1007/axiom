# T428b QA Report (round 0)

## Audit
- **`compiler/mir/async_lower.ax` (`bb_ready_k`):** Verified against SPEC-33 `AXS-ASY-043` item 3 and `AXS-ASY-044`. After restoring live locals and moving the `Poll.Ready` output into `dest_place`, `bb_ready_k` transitions `(*_1).0 = 0xFFFF_FFFEu32` (`STATE_PANICKED`/`STATE_CANCELLED`) *before* terminating with `MIR_TERM_DROP` on `(*_1).(subfut_field_idx)` targeting `resume_bb` (with `drop_unwind` wired to `cleanup_bb` when present and `MIR_DROP_FLAG_NONE`). Because `state_tag` is transitioned out of `k + 1` prior to dropping `sub_fut_k`, cancellation glue (`drop_expand_coroutine`) never double-drops a completed sub-future.
- **`tests/conformance/p11/e11_6_async_io/cancel_token_reads.ax`:** Confirmed the `block_on` in `main` ("follow-up F5") workaround is removed; TCP, UDP, and pre-cancelled TCP `CancelRace` reads now run inside spawned tasks (`tcp_raced_read`, `udp_raced_read`) with `// stdout:` completely unchanged.
- **`tests/run/async/oracle_trace/qa_branch_suspend_cancel_trace.ax`:** Confirmed diff is strictly the two previously missing `branch_yield_drop=10` and `branch_yield_drop=20` lines after `y1.await` and `y2.await` complete (matching widened lock).
- **Protected / out-of-scope files:** Confirmed `README.md`, `tests/conformance/p11/e11_6_async_io/README.md`, `docs/`, and `bootstrap/axiom0/` are untouched.

## Adversarial Test Added
- `tests/run/async/await_operand_drop/qa_loop_and_cancel_drop_once.ax` (`// modes: interp native`, `// covers: REQ-ASY-058 REQ-ASY-018`, exact `// stdout:`):
  - Runs a loop of 3 `Drop` sub-futures (`remaining_pending = 0, 1, 2`) inside a single `async fn` with a live `LocalGuard`, then suspends on a 4th `ForeverPendingSub` and drops the coroutine mid-await.
  - Proves each completed loop sub-future drops once on `Poll.Ready` (no re-drop across iterations or on cancel) and the 4th suspended sub-future drops once on cancel followed by `LocalGuard` (`counts=1:1:1:1:1`).

## Independent Verification (`build-snap-T428b/` on HEAD `49193b49` + T428b)
- **Stage 2 / Fixed-Point Build** (`python tools/build_axiomc.py --out build --root . --stage 2`):
  - `STAGE1 OK`: `axiomc1.exe` (`35516928` bytes, `sha256=8cfeb4374f259f88`)
  - `SEED-A (O1) OK` / `STAGE2 (O1) OK` / `STAGE3 (O1) OK`: `9538560` bytes
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == dc2983fff7791d4d0fa362626c50273ad23d3b8cb3f272d47dbfaee0ea2e5357`
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke programs (`O1`, incl. `Xin chào thế giới`).
- **Targeted `axtest`** (`--filter run/async/await_operand_drop --filter conformance/p11/e11_6_async_io/direct_race_in_task --filter conformance/p11/e11_6_async_io/cancel_token_reads --filter run/async/oracle_trace/qa_branch_suspend_cancel_trace --no-cache -j 2 --verbose`):
  - `TOTAL 27 PASS 27 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 9 tests PASS in `interp`, `native`, `native-O1`).
- **Live Mutation Spot-Proof** (`build-snap-T428b/tests/run/async/await_operand_drop/qa_loop_and_cancel_drop_once.ax`):
  - Mutated `counts=1:1:1:1:1` -> `counts=9:9:9:9:9`: `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1`, `WEAK-NATIVE 0`).
  - Restored byte-identical: `TOTAL 3 PASS 3 FAIL 0` (`interp`, `native`, `native-O1`, `WEAK-NATIVE 0`).
- **Taskgate** (`python tools/taskgate.py --task T428b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428b-qa.json`):
  - `TASKGATE T428b exit=0`
  - `axtest`: `TOTAL 452 PASS 450 FAIL 0 SKIP 2 XFAIL 0`
  - `WEAK-NATIVE`: `0` in own/changed tests (`3` in unrelated run tests)
  - `Baseline`: `BASELINE OK`, `Failing ids: none`
  - `archcheck`: `clean (exit 0) — 252 files scanned, 0 violations`
  - `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 28 s`
- **Main Repo Hygiene**:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428b`: `0 REFUSED`.
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed
- `tests/run/async/await_operand_drop/qa_loop_and_cancel_drop_once.ax`

## Verdict
VERDICT: PASS round=0
