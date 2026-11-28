# T428c QA Report — Oracle TCP Listener Backlog and Accept Queue (Round 0)

## Audit Summary
Independently audited `_workspaces/tasks/doing/T428c-fix-oracle-tcp-listener-backlog-and-accept-queue.md`, `_workspaces/reports/T428c-report.md`, `git diff -- compiler/interp/oracle.ax tests/conformance/p11/e11_6_async_io/tcp_multi_client_echo.ax`, and all tests under `tests/std/net/oracle_listener_backlog/` and `tests/conformance/p11/e11_6_async_io/tcp_concurrent_connects.ax`.

- **Oracle backlog & accept queue (`compiler/interp/oracle.ax`)**:
  - `ORACLE_AIO_TCP_BACKLOG = 128` and `ORACLE_AIO_MAX_HANDLES = 512`.
  - Circular FIFO queues `accept_ops` (`OracleAioPendingAccept`) and `backlog` (`OracleAioQueuedConn`) with dynamic growth and FIFO preservation.
  - `aio_submit_connect` (akind 13): pairs with the oldest pending accept op if any; otherwise enqueues into `backlog` up to cap 128; beyond 128 fails with `-7i64` (`IoError.ConnectionRefused`, matching native). Partial handle allocation on OOM is cleaned up cleanly.
  - `aio_submit_accept` (akind 12): pops and immediately completes with the oldest queued backlog connection if non-empty; otherwise enqueues the accept op in submission order.
  - `aio_cancel` (akind 5): `oracle_aio_accept_cancel` removes only the matching accept op from `accept_ops` (shifting subsequent elements left with wrap-around modulo `cap` to preserve FIFO order) and leaves queued connections and all other pending accept ops intact; completes the cancelled op with `-6i64` (`IoError.Cancelled`).
  - `aio_close` (akind 20) & `oracle_aio_free_handle_resources` / `oracle_aio_cleanup`: closing a listener fails every queued accept op with `-6i64` and drops every queued connection (freeing each server stream handle, clearing client `peer_handle`, and invoking `oracle_aio_deliver_pending_recv` so clients observe EOF/reset without hanging). Both `accept_ops` and `backlog` heap buffers are freed in `oracle_aio_free_handle_resources` (invoked by both `aio_close` and `oracle_aio_cleanup`).
- **Conformance & scope hygiene**:
  - `tests/conformance/p11/e11_6_async_io/tcp_multi_client_echo.ax`: `gate` handshake workaround and `yield_now` import removed cleanly while preserving exact `// stdout:`.
  - `tests/conformance/p11/e11_6_async_io/README.md`, `docs/`, and `bootstrap/` are untouched.
- **Snapshot & compiler parity (`build-snap-T428c/`)**:
  - `build-snap-T428c/build/axiomc2.exe` SHA256: `B5A8FF1E3E54247CC42ABC4F1606F6FDA0529155074C80B313F7B1572899498B` (exact match to report).
  - `compiler/interp/oracle.ax` SHA256: `C199ADEBBB6D039D1757C755E793D64AB15D57884DB56F70A82AAD6CDDE6C912` (byte-identical between main repo and `build-snap-T428c/`).

## QA Adversarial Test
Added `tests/std/net/oracle_listener_backlog/qa_cancel_middle_and_backlog_grow.ax` (`modes: interp native`, exact `// stdout: OK qa_cancel_middle_and_backlog_grow 61 62 10 745 88\n`):
- **Wave 1 (middle-accept cancellation)**: posts 3 pending accepts (`a0`, `a1`, `a2`), cancels the **middle** op `a1`, then connects 2 clients (`61`, `62`) and verifies `a0` receives `61` and `a2` receives `62` in strict FIFO order.
- **Wave 2 (backlog dynamic growth past initial cap 8)**: on the same listener, completes 10 connects before posting any accept (forcing `oracle_aio_backlog_push` resize `8 -> 16`), then accepts all 10 and verifies strict FIFO ordering (`70..79`, `fifo_ok=10`, `sum=745`).
- **Wave 3 (tail-accept cancellation)**: on the same listener, posts 2 pending accepts (`b0`, `b1`), cancels the **tail** op `b1`, connects 1 client (`88`) and verifies `b0` receives `88`.

## Verification Evidence (`build-snap-T428c/`, `build/axiomc2.exe`, `-j 2`)
1. **Targeted tests** (`--filter std/net/oracle_listener_backlog --filter conformance/p11/e11_6_async_io/tcp_concurrent_connects --filter conformance/p11/e11_6_async_io/tcp_multi_client_echo --no-cache -j 2 --verbose`):
   - `TOTAL 21 PASS 21 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 7 tests PASS in `interp`, `native`, and `native-O1`).
2. **Live mutation spot-proof** (on `build-snap-T428c/tests/std/net/oracle_listener_backlog/qa_cancel_middle_and_backlog_grow.ax` only):
   - Mutated expected stdout `745 88\n` -> `745 99\n`: `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all FAIL at byte 50; exit 1).
   - Restored byte-identical (`SHA256=CB75941F3981CDDF13441FFCDDDF4D1312AA8A0BFB6732D82224EE534E87D334`, `HASH_MATCH=True`): `TOTAL 3 PASS 3 FAIL 0`, `WEAK-NATIVE 0` (exit 0).
3. **Taskgate** (`python tools/taskgate.py --task T428c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428c.json`):
   - `TASKGATE T428c exit=0`
   - `TOTAL 161 PASS 161 FAIL 0 SKIP 0 XFAIL 0` (own 18/18, affected 109/109, smoke 55/55)
   - `BASELINE OK`
   - `WEAK-NATIVE: 13 in the run; 0 in the task's own/changed tests`
   - `archcheck: clean (exit 0) archcheck: 252 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK`
4. **Required suites** (`--filter std/async --filter std/net --filter conformance/p11 --filter run/async --filter selfhost/interp --filter bundles_current -j 2`):
   - `TOTAL 504 PASS 504 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`, `exit=0`.
5. **Hygiene checks (main repo root)**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428c`: exit 0, 0 `REFUSED`.
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).

## Files changed
- `tests/std/net/oracle_listener_backlog/qa_cancel_middle_and_backlog_grow.ax`

## Verdict
VERDICT: PASS round=0
