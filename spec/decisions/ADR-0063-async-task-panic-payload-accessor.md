# ADR-0063 — Async task panic capture: payload-less `Panicked` variants, `task_panic(cx)` kept, follow-up split

Status: accepted (2026-12-17, architect, unblock of T536). Class: TYPE C (std API shape differs from SPEC-34
AXS-EXEC-007 item 2; affected spec and tests listed below). Revisit: yes (low risk — the variant payload can be added
later in one migration task if a consumer needs pattern-matching on the payload).

## Tóm tắt

T536 (bắt panic của task async qua `catch_unwind` ở `tcb_poll_fn`) đã viết xong và chạy đúng ở native, nhưng bị chặn
vì bộ thông dịch MIR (oracle) báo `unresolved function call` khi gọi `catch_unwind` trong bất kỳ chương trình nào có
hàm `@lang("host_intrinsic")` — mọi chương trình `std.async` đều có. Đây là gốc rễ của T577, nên T577 được mở rộng
phạm vi, nâng ưu tiên, và T536 phụ thuộc T577. Mã dở của T536 được cất ở `_workspaces/parked/T536-wip/`.
Hai quyết định: (1) giữ `task_panic(cx)` làm API tường minh (báo lỗi hợp tác không cần panic, vẫn dùng được với
`--panic abort`); (2) chấp nhận `TaskResult.Panicked` / `TaskError.Panicked` không mang payload; payload lấy qua
`panic_error()` / `failure_panic()`. Lý do: đổi variant phá ~50 file test/bundle đang `match`, trong khi thông tin
vẫn truy cập được. SPEC-34 AXS-EXEC-007 được ghi chú theo quyết định này.
Hai lỗi mới tách thành task riêng: T536a (native: `async fn` panic sau `.await` không drop biến cục bộ — hạ async ở
`compiler/mir`) và T536b (`--panic abort`: panic trên worker của `Executor` đa luồng bị runtime luồng "nuốt", tiến
trình treo thay vì thoát 101). T536 không chờ hai task này; test của T536 tránh hai trường hợp đó. Gate P13 (T313)
phụ thuộc cả hai.

## Context

- T536 report: the std side is complete (`tcb_poll_fn` polls through `catch_unwind<Poll<T>>` with a capture-less
  trampoline; payload stored in the task slot). Native O0/O1 pass; 43 interp legs of `tests/std/async/**` fail with
  `panic: unresolved function call` because the interpreter cannot run `catch_unwind` when a
  `@lang("host_intrinsic")` fn is in the program (minimal repro: `use std.core.host.thread_yield` +
  `catch_unwind<u32>(probe)`). T577's `Box` repro pulls in `std.core.host` too, so it is the same root.
- SPEC-34 AXS-EXEC-007 item 2 writes `TaskResult.Panicked(TaskPanic)` / `TaskError.Panicked(TaskPanic)`. The existing
  variants (T421/T422) carry no payload, and ~50 test files and selfhost/std bundles outside T536's paths match on them.
- `task_panic(cx)` (T422) is the cooperative failure report; T536's scope allowed keeping or removing it.
- Two further defects found by T536, both outside `std/async`'s capture logic:
  1. native `async fn`: a panic after `.await` drops none of the state-resident locals (live across or created after
     the await) — async lowering cleanup under unwind (`compiler/mir/async_lower.ax`), SPEC-34 AXS-EXEC-007 item 2
     "drops initialized task-local resources".
  2. `--panic abort`: a panic on an `Executor` worker thread is contained by the thread runtime's per-thread panic hook
     (T538, `std/sys/windows/thread.ax` `win_thread_panic_contain`), so only the worker ends and the joiner waits
     forever; AXS-EXEC-007 item 1 requires process exit 101.

## Options

1. Payload shape: (a) change the variants to `Panicked(TaskPanic)` inside T536 — touches ~50 files outside its paths,
   large churn, collides with the bundle regeneration; (b) keep payload-less variants and expose the payload through
   accessors (`TaskHandle.panic_error()`, `LocalTaskHandle.panic_error()`, `TaskGroup.failure_panic()`,
   `task_panic_error(raw)`); (c) add a new variant alongside — two ways to say the same thing.
2. `task_panic(cx)`: keep as documented explicit API, or remove and migrate ~45 tests.
3. Ordering of the new bugs: make T536 wait for them, or let T536 land with tests that avoid the two cases and let the
   fixes depend on T536 (they need its capture path for their own `spawn_local` / `Executor` repros).

## Decision

1. **(b)**. `TaskResult.Panicked` and `TaskError.Panicked` stay payload-less. The panic payload (`PanicError`) of a
   task ended by a caught panic is reachable through `panic_error()` on the handle and `failure_panic()` on the group;
   both return `None` for a task ended through `task_panic(cx)`. This satisfies REQ-ASY-019 ("explicit task failure
   representation upon joining or awaiting"). SPEC-34 AXS-EXEC-007 item 2 carries a note pointing here.
2. **Keep `task_panic(cx)`** as an explicit API: it ends the task as `Panicked` without a payload and without
   unwinding, and is the only containment available under `--panic abort`.
3. **T536 does not wait** for the two new defects. Its tests use hand-written `Future` impls (no `async fn` with an
   await before the panic) and `LocalExecutor` for the abort-mode case. New tasks:
   - **T577** (widened): root cause in the interpreter for `catch_unwind` with any `@lang("host_intrinsic")` fn
     present; priority 12; T536 depends on it.
   - **T536a** (axiom-semantics, opus): async-lowering drop of state-resident locals on unwind; depends on T536.
   - **T536b** (axiom-stdlib, opus): `--panic abort` panic on an `Executor` worker exits the process with 101 (native
     and interp); the decided mechanism is that executor worker threads opt out of the thread runtime's per-thread
     panic containment, so the hook returns and `axiom_panic` exits 101 (under `--panic unwind` the `catch_unwind` in
     `tcb_poll_fn` catches first, so containment is never reached); depends on T536.
   - **T313** (P13 gate) depends on T536a and T536b.

## Consequences

- Affected spec: `spec/SPEC-34-executors-fibers.md` AXS-EXEC-007 (note added). Tests: none change; the new tests live
  in `tests/std/async/panic_capture` (T536), `tests/std/async/panic_after_await` (T536a),
  `tests/std/async/abort_worker_panic` (T536b), `tests/run/catch_unwind_host_intrinsic` (T577).
- The T536 work in progress is parked at `_workspaces/parked/T536-wip/` (files at their repo-relative paths, plus
  `std-async.diff` against `BASE`); the re-run of T536 copies it back and re-runs the gate.

## Sources

`_workspaces/reports/T536-report.md`; `spec/SPEC-34-executors-fibers.md` AXS-EXEC-007; `spec/SPEC-54-panic-unwinding.md`;
ADR-0042 §2; REQ-ASY-019, REQ-ASY-051; T538 (`std/sys/windows/thread.ax` panic hook).
