# E11.6 — Async File, Socket & Timer Conformance Suite (`tests/conformance/p11/e11_6_async_io`)

Governing specification: `spec/SPEC-35-async-io.md` (Phase 11, Epic E11.6, Task `T428`, `REQ-ASY-155`, `REQ-CONC-153`).
Implementation under test: `std/io/async_io.ax`, `std/fs/async_file.ax`, `std/net/mod.ax`, `std/async/{reactor,timer,timeout,cancel,group,executor}.ax`
(T426 IOCP reactor + timer wheel, T427 AsyncRead/AsyncWrite, AsyncFile, loopback AsyncTcp/Udp; follow-up fixes T428a–T428f).

Every test is a plain run test that imports the live std modules (`use std.asyn...`, `use std.net...`), so it
exercises exactly the code in `std/`; the directory has no generated bundle (T428d removed the last one together with
`gen_tests.py`, `src/` and `check_conformance_bundles.test`). Every test is `modes: interp native` (the runner adds
`native-O1`), runs on the loopback interface only, and compares an exact `stdout:` line, so the native IOCP leg is
proven against the deterministic oracle by observable output. A failed internal check returns a non-zero exit code (or
prints `ERR ...`) instead of the expected line. Files written by a test go to `build/` and are removed again.

| Test | Rules | What it proves |
|---|---|---|
| `file_pipeline_tasks.ax` | AXS-AIO-010..012, 031, 033 | Three-stage `AsyncFile` pipeline run as concurrent local tasks: four overlapped positional writers, four read-XOR-write transform tasks (chunk i -> chunk 3-i of a second file), sequential `read_exact` verification, EOF read returns 0 bytes, fallible `close().await`. |
| `qa_file_sparse_short_read.ax` | AXS-AIO-010/011/033 | A positional write beyond the end extends the file, a straddling read returns the short count, the gap reads as zeros, a read at the end returns 0 bytes. |
| `tcp_multi_client_echo.ax` | AXS-AIO-030..032, 040/041 | One `AsyncTcpListener`, four simultaneous connections of different message lengths; an accept task spawns one echo task per connection; exact echo, half-close then EOF as a 0-byte read. |
| `tcp_concurrent_connects.ax` | AXS-AIO-030/031 | Four clients spawned before the accept loop is first polled race into the listener backlog (T428c, F2 direct form). |
| `tcp_framing_split.ax` | AXS-AIO-031, 043 | Length-prefixed frames (including an empty frame and a byte-at-a-time trickled frame) over `split()` halves with three tasks (writer, echo server owning both halves, reader); `UnexpectedEof` on the header read is the clean end of stream. |
| `udp_burst_exchange.ax` | AXS-AIO-050..052 | Burst of eight datagrams of distinct length from one `AsyncUdpSocket` to another, boundaries/lengths/content preserved, per-datagram acknowledgements to the sender address (order-insensitive checks). |
| `direct_slice_io_async_locals.ax` | AXS-AIO-012, AXS-ASY-005, ADR-0050 | Slice `read`/`read_exact`/`write_all`/`recv_from`/`send_to` on streams, sockets and buffers that are locals of the spawned `async fn` (T428a, F1 direct form). |
| `cancel_token_reads.ax` | AXS-AIO-005, REQ-ASY-157/158 | `CancellationToken` cancels in-flight TCP and UDP reads through a select-style `CancelRace`; a read on the already cancelled token is refused at once; reactor drains to 0 in-flight; data sent after the cancellation reaches fresh reads intact. |
| `direct_race_in_task.ax` | AXS-ASY-043, AXS-AIO-005/023 | `CancelRace` and `with_io_timeout_ms` awaited directly inside spawned tasks; every awaited operand is dropped on `Ready`, so all three zombies are reclaimed (T428b, F5 direct form). |
| `timeout_reads_buffer_safety.ax` | AXS-AIO-005, 023 | `with_io_timeout_ms` cancels an IoBuf read, a slice read and a UDP `recv_from`; sentinel heap buffers and stack buffers stay untouched while the zombie ops unwind and data arrives; zombie accounting (`zombie_count == 0`, three reclaimed); a file read future dropped right after submission is memory safe and a re-read is exact. |
| `timeout_adapter_io.ax` | AXS-EXEC-024, AXS-AIO-005 | The generic `std.asyn.timeout` adapter around pending socket and file reads under `LocalExecutor.block_on` registers its deadline in the timer wheel and never hangs natively (T428f, F8 direct form). |
| `taskgroup_async_io.ax` | AXS-AIO-040..043 + SPEC-34 | Live-std `TaskGroup<i64>` on a two-worker `Executor` (T428d F3, T428e F4 direct forms): echo server + client complete with exact values while `main` observes the reactor counters without a race report; a straggler blocked in a UDP `recv_from` is cancelled by `cancel_all` (one `Cancelled` child, destination buffer never written). |
| `direct_mt_taskgroup_io.ax` | AXS-AIO-030..043, SPEC-34 | QA test of the T311 phase gate: on a two-worker `Executor`, three clients holding a `SocketAddr` and a `SleepFuture` across `.await` (F7) connect concurrently into the backlog of a busy echo server (F2) and do slice I/O on `async fn` locals (F1), while two `yield_now` spinners keep both workers busy (F6). |
| `timers_with_io.ax` | AXS-AIO-020..023 | Timer wheel and IOCP completions on one executor wake in deadline/completion order and never before their deadline; `Interval.every_ms` ticks; `with_io_timeout_ms` completing early leaves no timer behind. |

Requirement traceability: `REQ-ASY-155` and `REQ-CONC-153` are covered by the suite (see `// covers:` in each file).

Timing margins: tests that compare wake order use gaps of at least 90 ms between the events and only lower-bound
elapsed times, so they stay deterministic on the shared development machine.

## Implementation limits the tests are written around

None. The eight gaps found while writing the suite (`_workspaces/reports/T428-report.md`, F1–F8) are fixed and each has
a direct-form test that runs in interp, native and native-O1 (verified by the P11 phase gate T311,
`_workspaces/reports/phase-P11-review.md`):

| Gap | Fix task | Direct form |
|---|---|---|
| F1 raw pointers to `async fn` locals not stable across `.await` | T428a (ADR-0050) | `direct_slice_io_async_locals.ax`, `direct_mt_taskgroup_io.ax` |
| F2 oracle listener without backlog | T428c | `tcp_concurrent_connects.ax`, `direct_mt_taskgroup_io.ax` |
| F3 live `TaskGroup.spawn` rejected as not `Send` | T428d | `taskgroup_async_io.ax` (live std, no bundle) |
| F4 reactor counters raced between workers | T428e | `taskgroup_async_io.ax` (two workers, `main` observes the reactor) |
| F5 awaited operand not dropped on `Ready` | T428b | `direct_race_in_task.ax` |
| F6 busy multi-worker `Executor` never turned the reactor | T428e | `direct_mt_taskgroup_io.ax` (also `tests/std/async/executor_reactor_mt/`) |
| F7 `SocketAddr` / `SleepFuture` not `Send` for the native checker | T428d | `direct_mt_taskgroup_io.ax` (also `tests/run/async/send_futures_executor/`) |
| F8 `Timeout` around pending I/O hangs natively under `block_on` | T428f | `timeout_adapter_io.ax` |

Some older tests keep their original shapes (buffers owned by `main`, owned-buffer `read_buf`/`write_buf`, the
port instead of a `SocketAddr`, a harmless `connect` retry loop); these are still valid programs and are kept as
additional coverage of those API forms, not as workarounds.

One rule is language semantics, not a limit: a future that keeps a raw-pointer local alive across `.await` is `!Send`
(SPEC-30, SPEC-33 AXS rule on live-across state), so tasks spawned on the multi-worker `Executor` receive addresses of
memory owned by `main` as `usize` and turn them back into pointers in a non-async helper or inside the I/O call. The
std I/O futures themselves are `Send` (`unsafe impl` with a documented justification; `ReadExactFuture<R>` and
`WriteAllFuture<W>` when the stream is `Send`).
