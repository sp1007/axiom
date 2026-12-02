# unblock-T311 — GNU-ld cross-link regressions from T504 block the P11 gate

## Tóm tắt
T311 (gate phase P11) đã chứng nhận đủ 6 epic P11 (205/205, `WEAK-NATIVE 0`, reqcov/harness/archcheck đạt), nhưng bị
chặn vì lần chạy toàn bộ suite (không selfhost) có một test hỏng ngoài baseline: `link/dll/gnu_ld_run.test`. 7 chương
trình do T504 thêm vào chạy sai khi file `.obj` của axiomc được link bằng GNU ld: (B1) object tham chiếu `__imp_<hàm>`
cho hàm `extern "C"` do chính chương trình định nghĩa; (B2) chương trình `@addr(base + off)` động bị crash 0xC0000005.
Đây là lỗi cài đặt (loại A), không cần ADR.
Quyết định:
- Tạo T504b (backend, sonnet, priority 0 — chạy một mình) sửa cả B1 và B2; tách riêng khỏi T504a (lỗi khác: đặt hàm
  tại địa chỉ không phải literal trên đường tự link). T311 phụ thuộc T504b.
- Tạo T449f (QA, priority 40) mở rộng dòng `compiler/interp` của `tools/affected_map.txt`; T311 không phụ thuộc.
- T311 giữ nguyên công việc trên đĩa; lần gate lại chạy TOÀN BỘ suite kể cả `tests/selfhost/**`.

## Blocker
`_workspaces/reports/T311-report.md`, `_workspaces/reports/phase-P11-review.md` §3–§4: Tier-2 non-selfhost run
`TOTAL 7248 PASS 7211 FAIL 1`, new failure `link/dll/gnu_ld_run.test` (`7/1246` cases), all 7 programs from T504
(`b60c0f32`). The 219 selfhost ids were not run.

## Options considered
1. **Admit the id to `_workspaces/baseline-failures.txt` and pass the gate.** The phase gate needs an empty-or-admitted
   baseline, but admitting a fresh regression in committed code hides it from every later full run. Rejected.
2. **Fold B2 (and B1) into T504a.** T504a is a different defect (self-linked placement of non-literal `@addr fn`),
   locks `compiler/types/types.ax` and `compiler/mir/builder.ax` (serialised behind the running T464), and is priority
   152. Folding would delay the gate fix and blur two acceptance criteria. Rejected.
3. **One new fix task T504b for B1+B2, T311 depends on it (chosen).** Both defects show up in the same oracle, come from
   the same commit and owner, and touch the same object/driver code. Locks `pipeline.ax`, `lir/builder.ax`,
   `obj/writer.ax`, `link/import.ax` — none held by T464, so it can start as soon as the drain finishes. If the fix
   needs types/mir/hir the engineer reports BLOCKED instead of editing T464's files.
4. **Priority.** Priority 0 (architecture-critical, runs alone) vs a normal priority. The main build is not broken, but
   a regression committed on main fails every Tier-2 full run and every phase gate from now on (P11 now, P13 later);
   the error-handling rule "committed regression on main → P0 fix task" applies by analogy. The drain cost is one
   small sonnet task. Chosen: priority 0.
5. **B2 root cause.** The task states the two possible causes (object/runtime relying on self-linker layout vs
   layout-dependent UB in the tests, since the placed address is `fn_addr(foo) + 0x100` inside the code region) and the
   rule for each; editing the oracle or the baseline is out of scope.

## Decision
- New `T504b` (P13, axiom-backend, sonnet/sonnet, priority 0, depends T504; paths: the 7 failing programs +
  `tests/link/gnu_ld_t504`; locks `compiler/driver/pipeline.ax`, `compiler/lir/builder.ax`, `compiler/obj/writer.ax`,
  `compiler/link/import.ax`; covers REQ-OWNER-006, REQ-OWNER-008, REQ-FFI-034). Id is a suffix of T504 (the P13 block
  T500–T549 is full).
- New `T449f` (P11, axiom-qa, sonnet, priority 40, depends T449d; paths `tools/affected_map.txt`): `compiler/interp`
  row selects `tests/conformance/p11` and `tests/run/unsafe` (wall time measured, fallback stated). Suffix of T449d,
  which last changed that row.
- `T311`: depends += T504b; "Resume notes" section (keep attempt-1 work, update the review, re-gate on a fresh
  snapshot with the complete suite including selfhost); `taskctl.py unblock T311` → status todo.
- ROADMAP change log entry. No ADR (TYPE A).
- Checks: `taskctl.py lint` (3 files) OK; `taskctl.py validate` OK (800 tasks); `harness_check.py` HARNESS OK (only
  the standing optional-hook warning); `reqcov.py --strict` COVERAGE OK (gaps 0).

## Risk
- T504b at priority 0 drains the scheduler until T464 (and any running unblock) finishes; intended.
- If B2 turns out to be layout-dependent UB in the T504 tests, T504b rewrites those tests; REQ-OWNER-008 intent must be
  kept (the gate of T504b checks exact stdout in all modes).
- T311's attempt-1 files are uncommitted; they are under T311's `paths:`, so the snapshot carries them on restart.

## Files changed
- _workspaces/tasks/todo/T504b-fix-gnu-ld-crosslink-local-c-callbacks-and-dynamic-addr.md
- _workspaces/tasks/todo/T449f-affected-map-interp-row-covers-oracle-ub-detector-groups.md
- _workspaces/tasks/todo/T311-phase-p11-gate-concurrency-async.md
- _workspaces/tasks/doing/T311-phase-p11-gate-concurrency-async.md
- spec/ROADMAP.md
- _workspaces/reports/unblock-T311.md
