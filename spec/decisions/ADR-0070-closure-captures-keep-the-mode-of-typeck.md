# ADR-0070 — Closures that give a captured value away: the safety part only takes views away, never adds one

Status: accepted (2026-12-26, architect; owner-delegated decision; unblock of T558i). Type B/C: SPEC-10 AXS-OWN-009 is stated in two steps, SPEC-11 AXS-CAP-009
gets the rule for values with a `Drop` of their own. Affected tasks: T558i, T558m, T558o, new T558q and T558r.
Revisit: yes, after T558r (is "own first, view only when needed" still simpler than one fixed mode?).

## Tóm tắt

Vấn đề: closure `|| w` gọi hai lần thì `w` bị huỷ hai lần. T558i đã sửa được lỗi này, nhưng cả ba lần kiểm tra đều hỏng ở phần *thêm*: cho
`w = step(w)` được gọi nhiều lần bằng cách đổi "closure giữ `w`" thành "closure mượn `w`". Muốn mượn an toàn, compiler phải chứng minh closure
không thoát ra khỏi hàm; mỗi vòng lại lộ ra một đường thoát mới (thread qua closure khác, `Drop` tự mở thread, `async`).

Quyết định:
1. **T558i chỉ làm phần an toàn.** Compiler chỉ được đổi từ "mượn" sang "giữ", không bao giờ đổi ngược lại. Vì vậy không chương trình nào có thêm
   một lần mượn so với hôm nay, và cả lớp lỗi A, D, F không thể xảy ra. Không cần danh sách đường thoát nữa; đoạn mã tìm đường thoát bị bỏ.
2. Chương trình đúng đang chạy hôm nay vẫn chạy: `w = w.step()`, `let old = w; w = step(old);`, `x = None`, đổi chỗ hai biến.
3. `w = step(w)` gọi hai lần vẫn bị từ chối **như hôm nay**, nhưng thông báo ghi sẵn câu cần viết: `let old = w; w = step(old);`.
4. **T558r** (sau) làm cho `w = step(w)` được chấp nhận: giữ trước, chỉ thử mượn khi hàm bị từ chối, và để các phép kiểm tra chung quyết định.
5. **T558q** (gấp, làm được ngay): lỗ hổng có sẵn, một struct có `Drop` đọc biến đã bị huỷ. Compiler hiện coi mọi lần huỷ là "không đọc gì".

Người dùng không phải nhớ thêm quy tắc nào.

## Context

Typeck guesses the mode of each capture: moved into the closure (`CAP_MOVE`) when the variable is a direct argument of a call, else a view or a copy.
The hole of T558i: a body can also move a value out of a capture that is a *view*. Round 0 found these moves in the MIR of the body and raised the capture
to `CAP_MOVE`. This part was never found wrong.

Rounds 1 and 2 also *lowered* captures: `CAP_MOVE` to a view when the body refills the variable (`w = step(w)`), so that it can be called often.
At HEAD such a closure owns `w`, may go anywhere, and is refused at the second call. With a view it may not leave the frame of `w`. The checks that should
notice this are incomplete today: a view reaches a thread through a generic function (T558m), and a drop that runs user code is not counted as a use of the views
in the value (T558q). So every lowered capture opened these older holes for programs that were right. Failures: A (thread through closures, fields, generics),
D (a `Drop` that starts a thread), F (`drop(w)` while a guard still calls the closure).

E (an owned closure in an `async fn` is never dropped) is a different fault: modes were changed after `mir_type_needs_drop_cached` had stored "no drop" for the closure type.

## Options

| Option | Effect on programs | Judgement |
|---|---|---|
| (a) A closure that moves a capture out always owns it, refilled or not | Refuses programs that are right today: `let mut c = \|\| { w = w.next(); }; c(); c(); w.x` (tried with HEAD: right), take-and-replace, swap | rejected: REQ-OWNER-014, and not needed for safety |
| (a') As (a), and calls work on the copy in the closure | Reading `w` afterwards becomes an error; needs a new way to call a closure (environment by pointer) in MIR, LIR, interpreter and async | rejected |
| (b) A view in one obvious case (called by name in the same block, never moved) | A new list of syntax, and `twice(\|\| ..)` stays refused | rejected: a rule to remember; T558r covers it without a list |
| (c) Round 2 plus `Drop` impls as a way out, plus the cache fix | Accepts most programs | rejected: a fourth guess at a complete list. It proves by a second analysis what the ordinary checks must prove anyway |
| (d) Only raise, never lower; make the ordinary checks complete; then allow views that these checks accept | Nothing that is right today is refused, no program gets a new view | **chosen** |

## Decision

**D1 (T558i).** The capture mode chosen by typeck changes in one direction only: `CAP_VIEW`, `CAP_MUT_VIEW` or `CAP_COPY` of a non-`Copy` value becomes `CAP_MOVE` when the MIR of the body
moves the value out and does not put one back on every path. `CAP_MOVE` is final. `ClosureCapture.lent` and the search for ways out (`stay_closure` and what only it uses) do not land.
*Why this is safe:* a closure has a view after T558i only where it has one at HEAD, and fewer of them. So the task cannot create a use after the end of a frame; the holes that views have at HEAD are
closed where they are, for all views, by T558m and T558q.

**D2 (T558i).** Every change of a mode clears the cached answers that depend on it, in the function that writes the mode (`capture_set`), so that no caller can forget it.

**D3 (T558i).** A second call of a closure that owns a variable *and assigns to it* gives the replacement text: ``to call it more than once, move the value into a local first: `let old = w;` and then `w = ..old..` ``.

**D4 (T558q).** Dropping a value uses the views in it when a `Drop` impl that runs can read them. The compiler finds this out from the types (SPEC-11 AXS-CAP-009). It needs no annotation; the message names
the value whose `Drop` reads the variable and says `drop(g);`.

**D5 (T558r, after T558i, T558m, T558n and T558q).** A closure that refills what it gives away owns the variable first. Only when its function is refused because of that is a view tried, and the ordinary checks of the function
decide: no error means view, else the first error stands. So programs accepted before keep their meaning, and there is no second analysis of ways out.

## Consequences

- What the user has to know: nothing. Refused today and still refused until T558r: `w = step(w)` or `drop(w); w = new` in a closure that is called twice or passed as `FnMut`.
- Under `--panic unwind`, `let old = w; w = step(old);` called twice is refused by T558i (HEAD drops twice when `step` panics) until T558o.
- Round 2 accepted `w = step(w)` twice; it was never committed, so nothing is taken from users. The tests move to T558r.
- T558m gets one more route: a `Drop` impl that starts a thread. T558o builds on T558r.
- REQ-OWNER-014 stays covered by T558i, T558m, T558o, T558q, T558r; nothing is dropped, only re-sequenced.

## Sources

SPEC-10 AXS-OWN-009, SPEC-11 AXS-CAP-004 / 009 / 010, ADR-0036 §3, ADR-0059 A4, ADR-0067, REQ-OWNER-014; `_workspaces/reports/T558i-qa.md` rounds 0 to 2, `_workspaces/reports/unblock-T558i.md`.
