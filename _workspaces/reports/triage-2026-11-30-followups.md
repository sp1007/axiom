# Triage 2026-11-30 — QA follow-ups accumulated by the autopilot (2026-11-29/30)

## Tóm tắt
- **Baseline khẩn:** `selfhost/stage1/stage1_bootstrap.test` hỏng sẵn trên HEAD sạch (b724186a trở đi): bước
  `check --json` so axiom0 (đã đóng băng) với axiomc1 trên `tests/ui/resolve/ui_tests.ax` — axiom0 báo 5 chẩn đoán,
  axiomc1 báo 6 (thêm `AX_NAME_UNRESOLVED` trong đối số generic, do T428m sửa resolver). axiomc đúng; axiom0 đúng với
  phạm vi đóng băng của nó. Đã thêm id vào `_workspaces/baseline-failures.txt` với task sửa **T548**.
- **Quyết định cho T548:** oracle parity chỉ so những file UI mà chính axiom0 thoả các chú thích `//~` của file; file nào
  axiom0 không thoả được coi là "post-freeze" và bị bỏ qua (có in ra), như quy tắc của T547. Không sửa axiom0, không
  sửa test, không có danh sách tên file.
- **Quyết định cho T428s (oracle `aio_wait` chờ vô hạn):** không còn trả 0 ngay; nhường cho luồng oracle khác đến khi có
  sự kiện, nếu không còn gì chạy được thì báo deadlock qua `sched_report_deadlock` có sẵn.
- Tạo 10 task (T548, T549, T428r–T428w, T449d, T449e); sáu task P11 (T428r–T428w) được thêm vào `depends` của gate T311.
- Ghi quyết định trực tiếp vào spec: ADR-0050 Phụ lục A (bố cục cờ drop của `async fn` theo T428h), tham chiếu ở SPEC-33
  AXS-ASY-044, SPEC-34 AXS-EXEC-012 mục 4 (quy tắc công bằng reactor/executor theo T428e).
- `taskctl validate` OK (796 task), `harness_check` HARNESS OK, `reqcov --strict` COVERAGE OK.

## Tasks created (id → finding)
| Id | Owner / model | Finding |
|----|---------------|---------|
| T548 | axiom-qa / sonnet, prio 15 | Baseline fix: stage-1 parity oracle skips UI files whose `//~` expectations the frozen axiom0 fails (T428l-qa FU1). Baseline line added with this id. |
| T549 | axiom-semantics / sonnet | `optir_verify_contract` reads uninitialised `preds[]` under `force_verify_fail` (`pred_count=999999`): bound-check first; remove the opt_escape special case; typed load of `MemOptStats` in `opt_static_summary_alias_probe.ax.in:228` + grep of 5 other probe templates (T545-qa F1/F2). |
| T428r | axiom-semantics / opus | Interp: `Str` pointer handed to a host intrinsic → `AX_UNSAFE_INTERP_UB` (`println("x")`, `std/io/io.ax:68`); then flip `one_string_type_io_env.ax` to `modes: interp native` (T428l-qa FU2). |
| T428s | axiom-semantics / opus | Oracle `aio_wait` with `timeout_ns < 0` returns 0 immediately (spurious wakeup); decision written into the task (T428f-qa rule 3). Depends on T428f. |
| T428t | axiom-semantics / opus | Oracle never records SPEC-33 AXS-ASY-050 `CANCEL_DROP`; hook on the coroutine drop glue, poll-after-cancel panic (T428k-qa). |
| T428u | axiom-stdlib / sonnet | `vec_with_capacity<S>` fails for any struct `S`: `std/alloc/vec.ax` uses bare `Vec` in generic fns (T428l report FU2). |
| T428v | axiom-frontend / sonnet | `use std.fs...` with other std modules → `AX_NAME_DUPLICATE` on fs.ax host imports; `use std.fs.exists` alone is `AX_NAME_UNRESOLVED_IMPORT` at HEAD e49ab731 (architect's repro); root cause resolver vs std to be decided in the task (T428l report FU4). |
| T428w | axiom-semantics / opus | False `AX_TYPE_UNREACHABLE` after a `match` with a `return` arm and an empty `{}` arm (T428e report). Depends on T461b (same `typeck.ax`). |
| T449d | axiom-qa / sonnet | taskgate records result kind (FAIL/TIMEOUT/CRASH/XPASS) + output tail per failing id (T428h-qa, T545-qa F3); `affected_map.txt` maps `compiler/interp` to the async groups (T428k-qa). |
| T449e | axiom-qa / sonnet | `build_axiomc.py` can build a Debug axiom0 under a Release manifest after the QA gcc cmake command → stage-1 stack overflow (T428l-qa FU3). |

Not filed:
- T428h "interp negative-literal argument" defect: already fixed by T428k (`param_at_tag_offset.ax`, T428k-report §root cause).
- T428l report FU5 (snapshot omits lock-only files not in `## Files changed`): harness behaviour introduced on purpose on
  2026-11-18 (CLAUDE.md history); engineers must list every edited lock file. No task.
- T428f-qa's proposed SPEC-34 AXS-EXEC-024 sentence: belongs to T428f (running); fold in when T428f is accepted.
- T428e report follow-ups "locked `TimerWheel.is_empty`" and "`aio_submit_*` before `register_op`": hygiene, harmless per
  the report (orphan table); left for the next std/async task touching those files (timer.ax is T428f's now).

## Spec edits (applied directly)
- `spec/decisions/ADR-0050-async-address-observable-locals-in-place.md`: Addendum A — which `async fn` locals keep drop
  flags in the state, field layout, lowering → elaboration marker contract, cancellation glue (T428h-qa follow-up).
- `spec/SPEC-33-async.md` AXS-ASY-044 item 2: cross-reference to ADR-0050 Addendum A.
- `spec/SPEC-34-executors-fibers.md` AXS-EXEC-012 item 4: reactor fairness / no-starvation rule (T428e report sentence +
  decisions: interval 32, one blocking turn owner, FIFO local pop on the 61-poll tick, `block_on` 1 ms cap, locked
  counters, orphan-event table).

## Board / roadmap
- `T311` depends += T428r, T428s, T428t, T428u, T428v, T428w.
- `spec/ROADMAP.md` change log row 2026-11-30.

## Files changed
- _workspaces/baseline-failures.txt
- _workspaces/tasks/todo/T548-fix-stage1-parity-oracle-skips-files-axiom0-fails-own-expectations.md
- _workspaces/tasks/todo/T549-fix-optir-verify-contract-bounds-and-probe-typed-loads.md
- _workspaces/tasks/todo/T428r-fix-interp-str-pointer-to-host-intrinsic-std-io-env.md
- _workspaces/tasks/todo/T428s-fix-oracle-aio-wait-infinite-timeout-never-blocks.md
- _workspaces/tasks/todo/T428t-oracle-cancel-drop-lifecycle-event-axs-asy-050.md
- _workspaces/tasks/todo/T428u-fix-std-vec-with-capacity-bare-generic-vec.md
- _workspaces/tasks/todo/T428v-fix-std-fs-import-with-other-std-modules.md
- _workspaces/tasks/todo/T428w-fix-typeck-false-unreachable-after-match-return-and-empty-arm.md
- _workspaces/tasks/todo/T449d-taskgate-failure-kind-stderr-tail-and-interp-async-affected-map.md
- _workspaces/tasks/todo/T449e-build-axiomc-stage0-build-type-matches-manifest.md
- _workspaces/tasks/todo/T311-phase-p11-gate-concurrency-async.md
- spec/ROADMAP.md
- spec/decisions/ADR-0050-async-address-observable-locals-in-place.md
- spec/SPEC-33-async.md
- spec/SPEC-34-executors-fibers.md
- _workspaces/reports/triage-2026-11-30-followups.md
