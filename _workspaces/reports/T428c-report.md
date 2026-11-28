# T428c Report — Oracle TCP Listener Backlog and Accept Queue

## Summary
Implemented the deterministic FIFO TCP listener backlog and pending-accept queue in `compiler/interp/oracle.ax` so the interpreter async I/O oracle models the native TCP listener contract (`listen(sock, 128)` in `std/sys/windows/iocp.ax`) instead of a single `pending_accept_op` slot. Removed the `gate` handshake workaround ("follow-up F2") from `tests/conformance/p11/e11_6_async_io/tcp_multi_client_echo.ax` and added regression and conformance tests covering backlog ordering, multiple outstanding accepts, accept cancellation, listener close, and truly concurrent connects.

## HEAD (`3e20219f`) Failure Repros (Before Fix)
Built unmodified HEAD `3e20219f` Stage 1 (`build-snap-T428c/build/axiomc1.exe`, `sha256=a5cfb67006ae8510`) and ran all 6 new/updated tests (`--no-cache -j 2 --verbose`):

| Test | `interp` (HEAD) | `native` (HEAD) | `native-O1` (HEAD) |
|---|---|---|---|
| `tests/std/net/oracle_listener_backlog/backlog_before_accept.ax` | **TIMEOUT** (15s) | PASS | PASS |
| `tests/std/net/oracle_listener_backlog/accepts_before_connects.ax` | **TIMEOUT** (15s) | PASS | PASS |
| `tests/std/net/oracle_listener_backlog/cancel_accept_preserves_queue.ax` | **TIMEOUT** (15s) | PASS | PASS |
| `tests/std/net/oracle_listener_backlog/close_with_queued_and_pending.ax` | **TIMEOUT** (15s) | PASS | PASS |
| `tests/conformance/p11/e11_6_async_io/tcp_concurrent_connects.ax` | **TIMEOUT** (20s) | PASS | PASS |
| `tests/conformance/p11/e11_6_async_io/tcp_multi_client_echo.ax` (no gate) | **TIMEOUT** (90s) | PASS | PASS |

All 6 ordering-dependent tests timed out in `--interp` on HEAD `3e20219f` while passing in `native` and `native-O1`.

## Implementation Summary
In `compiler/interp/oracle.ax` (canonical Axiom syntax, `SPEC-00 §9` self-host subset):
- Added `ORACLE_AIO_TCP_BACKLOG = 128`, bumped `ORACLE_AIO_MAX_HANDLES` to `512` (so a full backlog of 128 connections = 256 stream handles + listener fits cleanly), and added `OracleAioPendingAccept` and `OracleAioQueuedConn` circular FIFO queues on `OracleAioHandle` (replacing `pending_accept_op` / `pending_accept_reactor`).
- Added queue helpers `oracle_aio_accept_push`, `oracle_aio_accept_pop`, `oracle_aio_accept_cancel`, `oracle_aio_backlog_push`, and `oracle_aio_backlog_pop` with dynamic growth and FIFO preservation on removal.
- `aio_submit_connect` (akind 13): pairs with the oldest outstanding accept op if any; else queues the established server stream into the listener's backlog if `backlog_len < 128`; else fails the connect op with `-7i64` (`IoError.ConnectionRefused`, matching native `WSAECONNREFUSED` / `STATUS_CONNECTION_REFUSED`). Also cleans up partial handle allocation on OOM.
- `aio_submit_accept` (akind 12): pops and delivers the oldest queued connection from the listener's backlog immediately if non-empty; else enqueues the accept op in submission order.
- `aio_cancel` (akind 5): removes only the matching accept op from the listener's `accept_ops` queue while preserving all other queued accept ops and queued connections, completing the cancelled op with `-6i64` (`IoError.Cancelled`).
- `aio_close` (akind 20) & `oracle_aio_free_handle_resources` / `oracle_aio_cleanup`: on listener close, fails every queued accept op with `-6i64` and drops every queued connection (freeing each server stream handle, clearing its client peer's `peer_handle`, and invoking `oracle_aio_deliver_pending_recv` so clients see EOF without hanging). Both `accept_ops` and `backlog` buffers are freed in `oracle_aio_free_handle_resources` (called by both `aio_close` and `oracle_aio_cleanup`).

## Build & Fixed-Point Verification (`build-snap-T428c/`)
Command: `python tools/build_axiomc.py --out build --root . --stage 2`
- `axiomc1.exe`: 35,055,104 bytes, `sha256=958222d28ff5f6ff`
- `axiomc2.exe` == `axiomc3.exe`: 9,387,520 bytes, `sha256=b5a8ff1e3e54247cc42abc4f1606f6fda0529155074c80b313f7b1572899498b`
- `FIXED-POINT (O1) OK`
- `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`

## Test & Gate Results (`build-snap-T428c/`, `build/axiomc2.exe`, `-j 2`)
1. **Targeted tests** (`--filter std/net/oracle_listener_backlog --filter conformance/p11/e11_6_async_io/tcp_concurrent_connects --filter conformance/p11/e11_6_async_io/tcp_multi_client_echo --no-cache -j 2 --verbose`):
   - `TOTAL 18 PASS 18 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all 6 tests PASS in `interp`, `native`, and `native-O1`).
2. **Required suites** (`--filter std/async --filter std/net --filter conformance/p11 --filter run/async --filter selfhost/interp --filter bundles_current -j 2`):
   - `TOTAL 501 PASS 501 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`, `exit=0`.
3. **Taskgate** (`python tools/taskgate.py --task T428c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428c.json`):
   - `TASKGATE T428c exit=0`
   - `TOTAL 164 PASS 164 FAIL 0 SKIP 0 XFAIL 0` (own 15/15, affected 106/106, smoke 58/58)
   - `BASELINE OK`
   - `WEAK-NATIVE: 13 in the run; 0 in the task's own/changed tests`
   - `archcheck: clean (exit 0) archcheck: 252 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK`
4. **Hygiene checks (main repo root)**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428c`: exit 0, 0 `REFUSED` (7 changed files + report staged cleanly).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).

## Files changed
- `compiler/interp/oracle.ax`
- `tests/conformance/p11/e11_6_async_io/tcp_concurrent_connects.ax`
- `tests/conformance/p11/e11_6_async_io/tcp_multi_client_echo.ax`
- `tests/std/net/oracle_listener_backlog/accepts_before_connects.ax`
- `tests/std/net/oracle_listener_backlog/backlog_before_accept.ax`
- `tests/std/net/oracle_listener_backlog/cancel_accept_preserves_queue.ax`
- `tests/std/net/oracle_listener_backlog/close_with_queued_and_pending.ax`

## Status
STATUS: COMPLETE round=0
