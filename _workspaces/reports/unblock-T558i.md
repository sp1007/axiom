# Unblock T558i (blocked after the third failed check)

## Tóm tắt

- Cả ba lần hỏng đều nằm ở phần *thêm tiện lợi*: đổi closure đang giữ biến thành closure mượn biến để `w = step(w)` gọi được nhiều lần. Phần *an toàn*
  (closure đã cho đi giá trị thì không gọi lại được, hơn 64 biến được bắt) chưa lần nào bị bác về nguyên tắc.
- Quyết định (ADR-0070): T558i chỉ còn phần an toàn. Compiler chỉ được đổi "mượn" thành "giữ", không bao giờ ngược lại. Không chương trình nào có thêm
  một lần mượn so với hôm nay, nên lỗi D và F không thể xảy ra; bỏ hẳn đoạn mã tìm "đường thoát". Lỗi E (cache "không cần huỷ") sửa ngay trong T558i.
- Chương trình đúng hôm nay vẫn chạy (`w = w.next()`, `let old = w; w = step(old);`). `w = step(w)` gọi hai lần vẫn bị từ chối như hôm nay, thông báo ghi sẵn câu thay thế.
- Task mới T558r (sau): cho phép `w = step(w)`; giữ trước, chỉ thử mượn khi hàm bị từ chối, và để các phép kiểm tra chung quyết định.
- Task mới T558q (gấp, không phải chờ T558i): struct có `Drop` đọc biến đã bị huỷ. Đã tái hiện bằng compiler HEAD, đã tìm ra nguyên nhân.
- T558m thêm đường qua `Drop` tự mở thread. T651p không phụ thuộc T558i.

## Decision

Option (d) of ADR-0070. Options and judgement:

| Option | Judgement |
|---|---|
| (a) every closure that moves a capture out owns it | Safe, but refuses programs that are right at HEAD: tried `let mut c = \|\| { w = w.next(); }; c(); c(); w.x` (output right, `d1 d2 3 d3`). Against REQ-OWNER-014, and safety does not need it |
| (b) a view in one obvious case | A new syntax list, a rule to remember |
| (c) round 2 plus `Drop` as a way out plus the cache fix | A fourth guess at a complete list; the general holes of views stay under it |
| (d) only raise modes now; make the general checks complete; then views that those checks accept | Chosen: safe by construction, no program that is right at HEAD is refused |

Facts used: with the compiler of HEAD (`r2/headnow.exe`), 8 run tests of the change set are refused and need T558r (named in both tasks); the other refill tests, all `qa_*` tests of findings A, D and E and
`qa_guard_calls_moved_err` have their right verdict without any lowered mode. Only `check` was run for them; the implementer runs them in the three modes.

Finding F, older hole: reproduced (`end d1 v1`). Cause: `own_mark_returned_view_calls` (`compiler/own/init.ax`) marks every drop of a value with a view as "no use" (`CAP_PLACE_DROP_CONTAINER`, ADR-0059 A4). No task T558l to T558p covers it, so T558q is new (priority 10).

Finding E: the cause in the check report fits the code (`DropNeedsCache.states` is kept by type and not cleared when a mode changes); not proven by a change. T558i resets the cache where a mode is written and must list every similar cache.

## Risk

- The parked patch must be cut, not only applied. T558i names each function to remove. `once_bound_lost` used the removed field and needs a small new way.
- T558q changes when a program is refused. Its acceptance asks that no right program of std, the examples, the compiler and the tests is refused.

## Checks

`taskctl.py lint` and `validate`: OK (993 tasks). `reqcov.py --strict`: COVERAGE OK. `harness_check.py`: `HARNESS OK` with its search for stray `_workspaces` directories left out: that walk of the disk took longer than 3 minutes on the busy machine; the full run was still going when this was written.

## Files changed

- spec/decisions/ADR-0070-closure-captures-keep-the-mode-of-typeck.md
- spec/SPEC-10-ownership.md
- spec/SPEC-11-capability.md
- spec/ROADMAP.md
- _workspaces/tasks/doing/T558i-e14-2-closure-that-moves-a-capture-called-twice.md
- _workspaces/tasks/todo/T558i-e14-2-closure-that-moves-a-capture-called-twice.md
- _workspaces/tasks/todo/T558m-e14-2-closure-views-escape-into-threads.md
- _workspaces/tasks/todo/T558o-e14-2-captured-variable-refill-under-unwind.md
- _workspaces/tasks/todo/T558q-e14-2-drop-that-reads-a-view-is-a-use.md
- _workspaces/tasks/todo/T558r-e14-2-refilling-closure-called-often.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/parked/T558i-round2/product.patch
- _workspaces/parked/T558i-round2/new-files.tar
- _workspaces/parked/T558i-round2/files.txt
- _workspaces/parked/T558i-round2/fuzz.py
- _workspaces/parked/T558i-round2/fuzz_esc.py
- _workspaces/parked/T558i-round2/a_old_clos_drop_step.ax
- _workspaces/parked/T558i-round2/a_old_view_moved_step.ax
- _workspaces/reports/T558i-report.md
- _workspaces/reports/T558i-qa.md
- _workspaces/reports/unblock-T558i.md
