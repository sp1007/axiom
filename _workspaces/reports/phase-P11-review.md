# Phase Review — `P11-concurrency-async` (Concurrency & Async)

## Tóm tắt

Báo cáo thẩm định tại cổng phase `T311` (QA). **Lượt 2 (cổng lại sau `T504b`)**: snapshot `build-snap-T311` trên HEAD
`450e97ca`, trình biên dịch `axiomc2.exe` stage-2 dựng lại từ nguồn (điểm bất động O1, sha256 `9da86461…f8f081`).

1. **Phase 11 đạt mọi tiêu chí thoát**: cả 81 task phụ thuộc đã `done` (kể cả `T504b`); tiêu chí thoát của 6 epic
   `E11.1`–`E11.6` được chứng minh bằng lệnh và kết quả (mục 2). Bộ `tests/conformance/p11` + `tests/perf/p11_executor*`:
   **205/205 PASS, `WEAK-NATIVE 0`** (`--no-cache`, interp + native + native-O1) ở cả lượt 1 và lượt 2.
2. **E11.6 dạng trực tiếp**: `T428a`–`T428f` đã thay 8 cách né F1–F8 bằng test dạng trực tiếp; QA thêm
   `direct_mt_taskgroup_io.ax` (F1, F2, F6, F7 cùng lúc trên `Executor` 2 worker). Thử đột biến kỳ vọng lặp lại với
   trình biên dịch mới → FAIL ở cả 3 chế độ, khôi phục nguyên byte. README `e11_6_async_io` ghi **không còn giới hạn nào**.
3. **Lỗi trong phạm vi P11 đã sửa ở lượt 1**: `litmus_atomic_ptr_tagged_epoch.ax` vi phạm `SPEC-50 AXS-UNS-014` (bộ phát
   hiện `UB-06` của `T542` đúng); đã sửa test, giữ nguyên ý nghĩa litmus.
4. **Toàn bộ suite Tầng 2** (`--no-cache -j 2`, có kiểm baseline), **kể cả 219 id `tests/selfhost/**`**: 7503 id / 7526
   kết quả = `PASS 7487 FAIL 2 SKIP 30 XFAIL 7`. Hai FAIL đều do tải máy (3 agent chạy song song) và **PASS khi chạy lại
   một mình** (`-j 1`, `--timeout-scale 6`): `perf/own_scaling/own_scaling.test` (tỷ lệ thời gian 8,13 > 8,00; chạy riêng
   3/3 PASS, tỷ lệ 5,77; đối chứng trình biên dịch trước T464 cùng lúc cho 8,20 → không hồi quy) và
   `selfhost/stage1/stage1_bootstrap.test` (timeout cố định 300 giây bên trong oracle hết hạn khi máy bận; chạy riêng PASS).
   Không còn id hỏng nào ngoài baseline.
5. **Lỗi chặn của lượt 1 đã hết**: `link/dll/gnu_ld_run.test` **PASS** sau `T504b` (`450e97ca`).
6. `reqcov.py --phase P11-concurrency-async`: 421 yêu cầu đều có task `done`; `reqcov.py --strict`: `gaps: 0`,
   `COVERAGE OK`; `harness_check.py`: `HARNESS OK`; `archcheck.py`: 252 tệp, 0 vi phạm.

Kết luận: **ĐẠT (PASS)** — Phase 11 đạt mọi tiêu chí thoát và suite toàn cục (kể cả selfhost) xanh. Đề xuất không chặn
(mục 6): làm cứng `own_scaling.py` trước nhiễu tải và cho timeout bên trong `stage1_oracle.py` theo `--timeout-scale`.

---

## 1. Scope and inputs

- Dependencies: all 80 `depends` of T311 are in `_workspaces/tasks/done/` (checked one by one): planning `T211`;
  originals `T088`–`T090`; expansion `T400`–`T429`; baseline fixes `T430`–`T449`; follow-ups `T164`, `T421a`,
  `T422a`–`T422c`, `T423a`–`T423f`, `T444a`–`T444c`, `T445a`, `T428a`–`T428f`, `T428r`–`T428w`.
- Specs: `spec/SPEC-30-concurrency.md`, `SPEC-31-atomics.md`, `SPEC-32-threads-sync.md`, `SPEC-33-async.md`,
  `SPEC-34-executors-fibers.md`, `SPEC-35-async-io.md`.
- Compiler under test: `build-snap-T311/build/axiomc2.exe` built by `python tools/build_axiomc.py --out build --root .`
  inside the snapshot (seeded fixed point, `BUILD-AXIOMC OK`, size 9688576, sha256
  `8b573293a1e90bf22f61f8969a6c4c9bf973973350c2ecf111b1ef60b19aa682`, log `_workspaces/artifacts/T311-build.log`).
  HEAD moved from `d682070` to `d0fbcbf` during the gate; that commit only touches the board, `spec/ROADMAP.md` and an
  unblock report (no compiler/std/test source), so the binary matches the refreshed snapshot. (Attempt 1.)
- **Attempt 2 (re-gate):** snapshot refreshed on HEAD `450e97ca` (T464 `ccb32b10` + T504b), 164 bundles regenerated;
  `axiomc2.exe` rebuilt (`BUILD-AXIOMC OK`, FIXED-POINT O1 B==C, STAGE0-GUARD OK incl. Xin chào thế giới, size 9844224,
  sha256 `9da864616c27b36c01217c30ba54d787098daedfa3fb18ef2407f03b04f8f081`, log `_workspaces/artifacts/T311-build-r2.log`).
  All 81 `depends` (now incl. `T504b`) are in `done/`.

## 2. Epic exit criteria (ROADMAP §3 P11)

Command (snapshot): `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --exclude-requires
axiom0-internal --json conformance/p11 perf/p11_executor` → after the litmus fix `TOTAL 205 PASS 205`, `WEAK-NATIVE 0`
(first run `204/205`, see §4.1); the same 205 results are PASS again inside the full non-selfhost run (§3).

| Epic | Exit criterion | Evidence | Result |
|---|---|---|---|
| E11.1 Concurrency semantics (T089, T400–T404) | race conformance suite green | `conformance/p11/e11_1_concurrency`: 9 compile-fail `ui` race/Send/Share/guard-escape tests, 4 `run` tests (3 modes), MIR happens-before golden | 22/22 PASS |
| E11.2 Atomics (T405–T409, T429) | litmus under oracle and native stress | `e11_2_atomics`: MP/SB/LB/RMW/CAS-ABA/tagged-pointer litmus + 3 QA litmus in interp (oracle schedule explorer), native, native-O1; 3 oracle UB tests (race, mixed atomic/ordinary, misaligned) | 32/32 PASS (twice) |
| E11.3 Threads & sync (T090, T410–T414) | native stress suite | `e11_3_threads_sync`: 8-thread Arc/Mutex, RwLock 6R/2W, Condvar+Barrier queue, Once/OnceCell race, MPMC channel drop, scoped threads + panic containment, TLS, negative sync conformance; bundle freshness check | 26/26 PASS (twice) |
| E11.4 Async/await (T088, T415–T419) | async conformance | `e11_4_async`: 9 run (control flow, `?`, custom futures, cancellation drop order, lifecycle trace, poll-after-complete/cancel panics) + 9 `ui` (await outside async, guard/view/mut_view across await, Send bounds, recursive future, not a future, await in drop) | 36/36 PASS |
| E11.5 Executors/fibers (T420–T424) | executor benchmarks + structured-cancellation tests | `e11_5_executors` (cancel trees, sibling failure isolation, cancel race linearization, AsyncMutex cancel, channel cancel safety, fibers in async/threads); `perf/p11_executor` 4 benchmarks with `stderr-contains: BENCH … ops=` in every mode (numbers `tests/perf/p11_executor/results.csv`); `perf/p11_executor_interp_tick` | 28/28 + 13/13 + 6/6 PASS |
| E11.6 Async IO (T425–T428, T428a–f) | async file/socket tests | `e11_6_async_io`: 14 live-std tests, file pipeline/sparse reads, TCP multi-client/backlog/framing, UDP burst, cancellation, timeouts, TaskGroup on 2 workers, timers + IOCP | 42/42 PASS |

Native evidence: every touched/added `run` test compares an exact `stdout:` line; `WEAK-NATIVE 0` on all 205 P11
results. Spot-proof: in the snapshot only, `direct_mt_taskgroup_io.ax` expectation `bytes=36` changed to `bytes=37` →
`TOTAL 3 PASS 0 FAIL 3` (interp, native, native-O1 each `stdout differs at byte 43`), file restored and compared equal
(`cmp`). The T134 canaries `run/intrinsics/assert_false.ax`, `panic_abort.ax` (3 modes) and
`ui/intrinsics/unknown_intrinsic.ax` PASS in the full run; `run/str/hello.ax` (Xin chào thế giới) PASS in 3 modes.

### 2.1 E11.6 direct forms (T428a–T428f)

| Gap (T428 report) | Fix | Direct-form test | Verified |
|---|---|---|---|
| F1 `async fn` locals not address-stable | T428a / ADR-0050 | `direct_slice_io_async_locals.ax`, `direct_mt_taskgroup_io.ax` | PASS ×3 modes |
| F2 oracle listener without backlog | T428c | `tcp_concurrent_connects.ax`, `direct_mt_taskgroup_io.ax` | PASS |
| F3 live `TaskGroup.spawn` not `Send` | T428d | `taskgroup_async_io.ax` (live std; bundle, generator and check test removed) | PASS |
| F4 reactor counter race | T428e | `taskgroup_async_io.ax` (2 workers, `main` polls the reactor) | PASS, no race report |
| F5 awaited operand not dropped | T428b | `direct_race_in_task.ax` | PASS |
| F6 busy workers never turn the reactor | T428e | `direct_mt_taskgroup_io.ax` (2 `yield_now` spinners occupy both workers) | PASS |
| F7 `SocketAddr`/`SleepFuture` not `Send` | T428d | `direct_mt_taskgroup_io.ax` (both live across `.await` in `Executor` tasks) | PASS |
| F8 `Timeout` hangs under `block_on` | T428f | `timeout_adapter_io.ax` | PASS |

The README section "Implementation limits the tests are written around" now says "None" and maps each gap to its
fix and test. Probe made while writing it: a `ReadExactFuture<AsyncTcpStream>` held across `.await` in an
`Executor` task is accepted, which is correct (`unsafe impl<R: Send> Send for ReadExactFuture<R>`,
`std/io/async_io.ax:709`), while user structs with raw-pointer fields are rejected with `AX_ASYNC_FUTURE_NOT_SEND` in
the same positions (local, awaited operand, generic instance) — no Send-checking gap.

## 3. Full suite (Tier 2, `--no-cache -j 2`)

### 3.0 Attempt 2 (final) — complete suite including `tests/selfhost/**`
Resumable script `_workspaces/artifacts/T311-r2-full.sh` in `build-snap-T311` (2026-12-02 22:27 → 2026-12-03 02:34):
`python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --exclude-requires axiom0-internal --baseline
_workspaces/baseline-failures.txt --json --id-file <chunk>` over `axtest --list` (7503 ids: 7284 non-selfhost in 4
chunks of 2000, 219 selfhost in 11 chunks of 20); results `_workspaces/artifacts/T311-r2/`.

| Chunk | Result |
|---|---|
| p11 (`conformance/p11 perf/p11_executor`) | TOTAL 205 PASS 205, WEAK-NATIVE 0, BASELINE OK |
| n00 | TOTAL 2000 PASS 1982 SKIP 18 |
| n01 | TOTAL 2002 PASS 2001 FAIL 1 — `perf/own_scaling/own_scaling.test` |
| n02 | TOTAL 2001 PASS 2001 |
| n03 | TOTAL 1284 PASS 1266 SKIP 11 XFAIL 7 |
| s00–s10 (selfhost, 219 ids) | 239 results: PASS 237, SKIP 1 (`selfhost/drop/drop_oracle.test`, requires axiom0-internal), FAIL 1 — `selfhost/stage1/stage1_bootstrap.test` |
| **Total** | **7526 results: PASS 7487 FAIL 2 SKIP 30 XFAIL 7** (SKIP = `requires axiom0-internal`; XFAIL = the admitted `std/num/*_xfail`) |

- `link/dll/gnu_ld_run.test` (attempt-1 blocker): **PASS** (chunk n00, 220 s).
- T134 canaries (`run/intrinsics/assert_false.ax`, `panic_abort.ax`, `ui/intrinsics/unknown_intrinsic.ax`) and
  `run/str/hello.ax` (Xin chào thế giới) PASS. `weak_native 131` suite-wide (pre-existing, unchanged since fullrun-7),
  0 among P11 results.
- **Both failures are load-induced** (three agents were running; the rule "re-run once alone with `--timeout-scale 6`"):
  - `perf/own_scaling/own_scaling.test`: under load `own(200)=0.486s own(800)=3.953s ratio 8.13 > 8.00`. Alone,
    `axtest -j 1 --timeout-scale 6` 3/3 PASS; direct `own_scaling.py --units 200 --limit 8`: HEAD ratio 5.77 (med 5.54)
    vs pre-T464 compiler `compiler-cache/axiomc2_O1_8711c9902258254e.exe` (exact inputs of `f48fe77b`) ratio 8.20
    (med 8.48) in the same window — no scaling regression from T464/T504b; the single wall-clock ratio is noise near
    the limit (same 8.13 seen in fullrun-2 §4).
  - `selfhost/stage1/stage1_bootstrap.test`: `subprocess.TimeoutExpired` of the oracle's own inner axtest slice
    (`stage1_oracle.py:554`, fixed `timeout=300`, does not follow `--timeout-scale`) after 508 s under load. Alone:
    `TOTAL 1 PASS 1`, `WEAK-NATIVE 0`.
- No failing id outside `_workspaces/baseline-failures.txt` (which lists no ids) → gate rule R9 satisfied.

### 3.1 Attempt 1 (historical)

`build-snap-T311`: `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --exclude-requires
axiom0-internal --baseline _workspaces/baseline-failures.txt --json --id-file _workspaces/artifacts/T311-ids-nonself.txt`
(7248 non-selfhost ids of `axtest --list`; 14:11–16:05):

- `TOTAL 7248 PASS 7211 FAIL 1 SKIP 29 XFAIL 7` (`xpass 0 crash 0 timeout 0`), `NEW FAILURES: link/dll/gnu_ld_run.test`.
- SKIP 29 = `requires axiom0-internal` (excluded for axiomc2). XFAIL 7 = `std/num/{empty_copy,trait_dispatch}_xfail.ax`
  (3 modes each) and `std/num/into_xfail.test` (pre-existing, admitted).
- `weak_native 131` in the whole suite (pre-existing; fullrun-7 also reported 131); 0 among P11 tests.
- `tests/selfhost/**` (219 ids, `T311-ids-self.txt`): started 16:05, stopped 16:14 by QA (see §5) — not evaluated.

## 4. Findings

### 4.1 Fixed in the gate (inside T311 `paths`)
`tests/conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax:216` failed in `interp` with
`AX_UNSAFE_INTERP_UB ... access through a raw pointer not derived from the active mut_view that uniquely locks the
region`. `thread_1_ptr_con(s: mut_view<PtrPubState>, …)` read `(*p).value` where `p` points to `s.node` and was derived
before the `mut_view` — UB-06 by SPEC-50 §214–215 / AXS-UNS-014; the T542 detector is right. Fix: each thread function
now receives a capability for only its own field (`mut_view<Node>` for the publisher, `mut_view<u64>` for the
consumer); the release/acquire pointer-publication check is unchanged. After the fix: `TOTAL 3 PASS 3` (3 modes).
Process note for the architect: the T542 gate's affected set (`compiler/interp` → `tests/std/async`, `tests/ui/async`,
interp-referencing groups) did not include `conformance/p11`; an oracle UB detector change can affect the interp leg of
every run test, so the `compiler/interp` row of `tools/affected_map.txt` should probably select all `run` groups.

### 4.2 Attempt-1 blocker (outside T311 `paths`, owner `axiom-backend`, introduced by T504 `b60c0f32`) — fixed by T504b, PASS in attempt 2
`link/dll/gnu_ld_run.test` (the GNU-ld cross-link oracle: every native program's `.obj` linked by GNU ld must behave
like the self-linked PE) fails reproducibly (also alone, and by running
`python tests/link/dll/gnu_ld_run_oracle.py build/axiomc2.exe <tmp> .` directly): `7/1246 GNU ld cross-linked tests failed`.

- **B1 — `__imp_` reference to a locally defined C-ABI function** (3 cases): `run/ffi/callback_qsort.ax`
  (`undefined reference to __imp_cmp_i32`), `run/ffi/callback_reentrant.ax` (`__imp_cmp_abs`), `run/ffi/opaque_handle.ax`
  (`__imp_twice`). The object references the dllimport thunk symbol of a function the program itself defines; the
  self linker tolerates it, a standard COFF linker does not. Expected: a direct `REL32` to the defined symbol.
- **B2 — `@addr` dynamic base+offset programs crash under GNU ld** (4 cases): `run/unsafe/addr_native/dynamic_base_offset.ax`,
  `qa_overlay_loop.ax`, `qa_text_overlay_intact.ax`, `run/unsafe/oracle_ub/roundtrip_dynamic_base_offset.ax`:
  `gnu.exe rc=3221225477 (0xC0000005) != self.exe rc=0`. The `.obj` relies on something only the self linker provides
  (section placement/relocation of the REQ-OWNER-008 placement data). Not covered by the open T504a (which is about
  non-literal `@addr` on `fn` placement in the self-linked path).

Both were added by T504 (the files' only commit is `b60c0f32`); fullrun-7 (`e7a5d728`, before T504) passed
`gnu_ld_run.test`. Not in `_workspaces/baseline-failures.txt`.

## 5. Decisions made in the gate

- Selfhost chunk stopped: once a failing id outside the baseline was confirmed, the verdict is BLOCKED (R9) whatever
  `tests/selfhost/**` gives; the chunk (219 ids of 5–19 min bundle compiles at `-j 2`, shared machine) would have taken
  an estimated 8–15 h. The re-gate after the fix task runs the complete Tier-2 suite including selfhost.
- The litmus test fix is a test correction inside T311's paths (the test had UB under the spec); it is not a feature or
  compiler change.
- Old E11.6 tests keep their pre-fix shapes (main-owned buffers, `read_buf`/`write_buf`, port instead of address, a
  harmless connect retry); only their stale comments were corrected. They still cover those API forms.
- Extra repeated native stress runs of E11.2/E11.3 were not added beyond the two full passes (P11-only run and full run);
  the re-gate repeats them.

- **Attempt 2:** the selfhost group was run to completion (no early stop). The run was split into resumable chunks
  (`.done` markers) because of the shared machine and account switches. Two load-induced failures were re-run alone
  per the timeout rule and passed; they are recorded as non-blocking follow-ups (§6), not as baseline entries or flaky
  admissions (the root causes are a noise-prone perf threshold and an unscaled inner timeout in test tooling, not
  compiler non-determinism).

## 6. Follow-ups for the architect
1. (Done) Fix task for B1 + B2 → T504b; `link/dll/gnu_ld_run.test` PASS in attempt 2.
2. (Filed as T449f) `tools/affected_map.txt`: widen the `compiler/interp` row (finding 4.1).
3. Non-blocking: harden `tests/perf/own_scaling/own_scaling.py` against host load (single wall-clock ratio vs limit 8;
   failed at 8.13 under load here and in fullrun-2) — CPU time or a load-aware retry — and/or remove the remaining
   superlinear part of `mir_build` (`compiler/mir/builder.ax`).
4. Non-blocking: `tests/selfhost/stage1/stage1_oracle.py:554` inner axtest slices use a fixed 300 s timeout that ignores
   `--timeout-scale`; pass the scale through (e.g. environment variable) or raise it.

## Files changed
- tests/conformance/p11/README.md
- tests/conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax
- tests/conformance/p11/e11_6_async_io/README.md
- tests/conformance/p11/e11_6_async_io/direct_mt_taskgroup_io.ax
- tests/conformance/p11/e11_6_async_io/taskgroup_async_io.ax
- tests/conformance/p11/e11_6_async_io/tcp_multi_client_echo.ax
- tests/conformance/p11/e11_6_async_io/timers_with_io.ax
- tests/conformance/p11/e11_6_async_io/udp_burst_exchange.ax
- _workspaces/reports/phase-P11-review.md

STATUS: COMPLETE round=0
