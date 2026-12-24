# unblock-T558a, cycle 2: a bare type parameter is copied exactly as at HEAD; the tracking is removed

## Tóm tắt
- **Bỏ phần theo dõi giá trị (khoảng 650 dòng)** trong `compiler/own/init.ax`. Thay bằng một quy tắc nhỏ: trong thân hàm generic, giá trị có kiểu
  đúng bằng một tham số (`T`), hoặc mảng, tuple, union `@repr(C)` của nó, không được coi là `Copy`, giống hệt HEAD. `W<T>` là `Copy` khi có ràng buộc.
- **Đề xuất ban đầu chưa đủ.** Chỉ áp quy tắc khi hàm có ràng buộc tới trait có kiểu liên kết thì vẫn lọt: năm chương trình thử không có ràng buộc
  đó mà bản hiện tại chấp nhận còn HEAD từ chối; bốn trong số đó drop hai lần. Vì vậy quy tắc áp cho mọi tham số kiểu, và mã cũng đơn giản hơn.
- **Bảo đảm:** kiểu nào HEAD không coi là `Copy` thì bản mới cũng không, nên không sinh drop hai lần mới từ đây.
- **Phần còn hở như HEAD:** `W { v: s.get() }` dùng hai lần; `T: Copy` trần chưa dùng được hai lần. Cả hai giao cho T599, có test `xfail`.
- **T599** thành task an toàn bộ nhớ: ưu tiên 10, Opus, chỉ chờ T558a. Phần cú pháp `S.Item` trong chữ ký hàm tách ra T599c.
- **T651b (Linux) không còn chờ T558a.** 12 dòng trong `pipeline.ax` thành task nhỏ T558k, tự nó đã có ích: `build` từ chối thân mặc định move hai lần như `run`.

## Decision
| Option | Verdict |
|---|---|
| Round 2 tracking, repaired | Rejected. Four routes lose a value (F11), valid code is refused (F12), and it exists only because of a typing defect that T599 removes |
| QA's change (1): the rule applies when an associated type is among the bounds | Rejected as stated. The confusion does not need such a bound (below) |
| **Change (1) for every type parameter, without any "reach" condition** | **Chosen.** Smaller, exactly HEAD's answer, and it can be argued instead of tested case by case |
| T599 first, then T558a | Rejected. It leaves the holes F1-F7 and the plain `W<R>` double drop open for longer |

**Why the bound does not matter.** `s.again()` with a concrete `s: S` and `again` a default method that returns `Self.Item` has the type of parameter 0 of the *enclosing* function;
with `impl<T> Src for W<T>` it takes the type argument of the receiver, so any parameter can be hit. Probes, HEAD (`build-base`) against round 2 (`3aa5975a`), in
`_workspaces/parked/T558a-round2/probes`:

| Probe | HEAD | round 2 |
|---|---|---|
| `item_first_param_double_drop`: `f<T: Copy>`, no other bound | `AX_MOVE_USE_AFTER_MOVE` | builds, drops twice |
| `item_second_param_double_drop`: `f<A, U: Copy>` | `AX_MOVE_USE_AFTER_MOVE` | builds, drops twice |
| `item_array_bound_double_drop`, `item_tuple_bound_double_drop`: `dupw([item])` with `X: Copy` | `AX_TRAIT_UNSATISFIED_BOUND` | builds, drops twice |
| `item_leak_first_param` | `AX_MOVE_USE_AFTER_MOVE` | builds, never drops |
| `head_item_wrapped_double_drop`, `head_item_concrete_double_drop` | drops twice | drops twice |

QA did not see these because its analysis assumed that a trait with an associated type is among the bounds.

**The argument for soundness against HEAD.** With the rule, `type_is_copy` says yes only where HEAD's says yes: a parameter is never `Copy` on its own, arrays, tuples, unions and closures follow
their parts, and for `@derive(Copy)` types HEAD always says yes while the new answer has conditions. So the ownership check accepts no copy that HEAD rejects. The same holds for the solver's `Copy` bound.
I read this from the code; it is not built. The next gate checks it with the probes.

**What users keep and lose.** `W<T>` with `T: Copy` works as specified, also in closures (F8), beside associated types (F9) and in `fold` (F12). A bare `t: T` with `T: Copy` used twice stays an error, as at HEAD.
That was no acceptance criterion of T558a (they speak of `W<T>`); round 1 added it. T599 makes it work.

**Two valid programs of HEAD stay refused** and do not count against the next gate. Both are rare, named in ADR-0067 and closed by T599:
- `limit_item_copy_wrapped`: an `Item` that is `Copy`, got through a default method in `f<T>` without a bound, wrapped in `W` and passed to `need<X: Copy>`. It looks like a `W<T>` without the bound.
- `limit_default_body_closure`: a closure in a trait default method that passes a bare `T: Copy` by value and is called twice. `build` accepts it at HEAD, `run` already refuses it. The per-instance check makes both agree.


## Linux: T651b no longer waits for T558a
| Option | Verdict |
|---|---|
| **The 12 lines as a task of their own (T558k)** | **Chosen.** They are correct alone: `run` makes the same call on the same bodies at HEAD, and all names are imported already. They close a double drop: a default body with `eat(u.v); eat(u.v)` builds with `build-base` and drops twice; the compiler with the block rejects it |
| Take the lines out of the main tree, put them back at the end | T558a could not be gated while T651b holds `pipeline.ax`, so a safety fix would wait for a long task |
| Keep the dependency | Linux waits for a task that has failed three gates |

No file mixes two tasks: after T558k is committed, neither T558a nor T651b has uncommitted lines of the other. T651b also needs `compiler/lir/builder.ax`, which T651e is editing, so it starts after T558k **and** T651e.

## T599 and T592
The dependency T599 -> T592 was not real: T592 repairs operator results in `check_binary`, T599 the identity of associated types. The order is now reversed, because an operator can return `Self.Output`. T599 is split: the wrong
types (opus, opus, priority 10) stay in T599, the spelling `S.Item` in free functions is T599c (sonnet, gate opus, priority 12). T599 removes the rule for bare parameters, the five `xfail` tests and both limits.

## What the next agents do
| Task | Work |
|---|---|
| T558k (sonnet, gate opus) | Code is in the main tree. Check that the diff of `pipeline.ax` is only this hunk, write tests, snapshot, build, gate |
| T558a (opus, opus) | "Round 3" of the task file: one helper, three call places, about 500 lines less, tests as listed. No `pipeline.ax`. Build only when T558k is in HEAD. The orchestrator may start it with `start --force` during the gate of T558k |
| T651b (sonnet, gate opus) | Unchanged scope; starts after T558k and T651e; priority 10, so it takes `pipeline.ax` before T591, T558j and T799b |
| T796 | After T558a, on the HEAD of that moment |
| T558i, then T599 | After T558a; same files, one after the other |
| T558j | After T558i; shares `pipeline.ax` with T651b |
| T799b | Priority 13: Linux uses `pipeline.ax` first; other gates have the written exception for `b2_json_fmt_O1` |

## Risks
- If the gate of T558a fails once more, the task is parked (this was the second cycle). The verdict rule in the task file says what counts as a failure.
- T599 may find std or test programs that rely on the mix-up (`poll` does). Its size is an estimate; if it grows, split by phase (typeck first, then MIR and interpreter), not by syntax.
- The rule for bare parameters was not built, only read against the code.

## Checks
Probes ran with `build-snap-T558a/build-base/axiomc2.exe` (HEAD without T528a and T558b) and `build-snap-T558a/build/axiomc2.exe` (round 2). No compiler was built and no product code was changed.
`taskctl.py unblock T558a`: done. `taskctl.py validate`: OK (963 tasks). `harness_check.py`: HARNESS OK (one known warning, optional hook). `reqcov.py --strict`: COVERAGE OK, 0 gaps.

## Files changed
- _workspaces/reports/unblock-T558a.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T558a-e14-2-conditional-copy-generic-instances.md
- _workspaces/tasks/todo/T558i-e14-2-closure-that-moves-a-capture-called-twice.md
- _workspaces/tasks/todo/T558j-e14-2-closures-in-trait-default-methods.md
- _workspaces/tasks/todo/T558k-e14-2-instance-move-check-in-build.md
- _workspaces/tasks/todo/T591-e14-6-ownership-checks-trait-default-bodies.md
- _workspaces/tasks/todo/T592-e14-6-overloaded-operator-result-type.md
- _workspaces/tasks/todo/T599-e14-6-associated-type-projection-free-functions.md
- _workspaces/tasks/todo/T599c-e14-6-associated-type-in-free-function-signatures.md
- _workspaces/tasks/todo/T651b-e16-9-driver-wiring-target-x86-64-linux.md
- _workspaces/tasks/todo/T796-e18-8-stage1-tests-on-axiomc2-refresh-stub-list.md
- _workspaces/tasks/todo/T799b-e18-8-std-growth-against-the-memory-ratchet.md
- spec/ROADMAP.md
- spec/SPEC-10-ownership.md
- spec/decisions/ADR-0067-move-out-of-views.md
- _workspaces/parked/T558a-round2/probes/default_body_bare_param_ok.ax
- _workspaces/parked/T558a-round2/probes/head_big_item_wrong_contents.ax
- _workspaces/parked/T558a-round2/probes/head_item_concrete_double_drop.ax
- _workspaces/parked/T558a-round2/probes/head_item_type_mismatch.ax
- _workspaces/parked/T558a-round2/probes/head_item_wrapped_double_drop.ax
- _workspaces/parked/T558a-round2/probes/item_array_bound_double_drop.ax
- _workspaces/parked/T558a-round2/probes/item_first_param_double_drop.ax
- _workspaces/parked/T558a-round2/probes/item_leak_first_param.ax
- _workspaces/parked/T558a-round2/probes/item_second_param_double_drop.ax
- _workspaces/parked/T558a-round2/probes/item_tuple_bound_double_drop.ax
- _workspaces/parked/T558a-round2/probes/limit_default_body_closure.ax
- _workspaces/parked/T558a-round2/probes/limit_item_copy_wrapped.ax
- _workspaces/parked/T558a-round2/probes/self_capture_ok.ax


---

# unblock-T558a — per-instance ownership check in `build`; soundness defects of HEAD get tasks

## Tóm tắt
- **T558a được gỡ chặn (vòng 1).** Chọn cách bổ sung `compiler/driver/pipeline.ax` vào `paths` và thêm phụ thuộc T528a, vì T528a đang sửa
  file này. Khi T528a xong, T558a chỉ còn chèn đoạn mã 12 dòng đã thử, build lại và chạy gate. Không giảm tiêu chí nghiệm thu.
- **Bảo vệ phần đã làm:** khoảng 55 file của T558a chưa commit. Sáu task khác (T058, T499m, T531, T571, T573, T578) có thể sẵn sàng trong lúc
  chờ và sửa trùng file, nên giờ đều phải chờ T558a.
- **Lỗi an toàn bộ nhớ có sẵn ở HEAD, đã tái hiện bằng chương trình nhỏ:**
  - Move ra khỏi `view` hoặc `mut_view` trong mã an toàn: drop hai đến ba lần (T588, T589, T590).
  - Thân mặc định của phương thức trait không được kiểm tra: ngoài drop hai lần, `build` còn chấp nhận hàm trả về view tới biến đã chết (T591).
  - `[mut_view(x); 2]` tạo hai quyền ghi vào cùng một biến (T593).
- **Kết quả toán tử:** chỉ sai với `impl` generic. Giá trị không được drop (rò rỉ, không phải drop hai lần), và cả chương trình đúng cũng bị từ chối (T592).
- **Quy tắc mới (ADR-0067):** không được move ra khỏi `view`; với `mut_view` phải gán lại trước khi hàm kết thúc. **Nên xem lại:** mã người dùng
  viết `match p.r { Option.Some(q) => ... }` qua view sẽ phải đổi thành `match view(p.r)`.
- T563 (ưu tiên 13) sẽ chạy sau các task an toàn bộ nhớ này, vì chúng có ưu tiên 11 và 12 và sửa cùng file.
- Không yêu cầu nào bị bỏ.

## Decision for T558a
| Option | Verdict |
|---|---|
| Add `pipeline.ax` to `paths`, depend on T528a | **Chosen.** The block is written and was tested in the A+B build of the report. The dependency also covers the case that T528a is requeued with half-done edits in the file, which path overlap alone would not |
| Same, without the dependency | A snapshot of T558a could then contain unfinished edits of T528a |
| Split the block into a new task, accept T558a now | T558a without the block accepts a double drop that HEAD rejects |
| Forbid `Copy` bounds in `Drop` impls | Rejects valid programs and leaves the second gap of option A open |
| Move the check into `mir_drop_elaborate` | It has neither the item nor a diagnostic sink; its callers are outside the paths too |

Further changes to T558a: the block and its mutation test are in Scope and Acceptance. Four std files that were audited without a change left `paths`; `std/core/iter/iter.ax` overlapped
the running T559a. The model stays opus for both roles.

**Uncommitted edits.** I checked every open task whose `paths` or `locks` overlap T558a. Those that did not wait for T528a or T558a were T058, T499m, T531, T571, T573, T578 (and T568, T579
through them); the first six now depend on T558a. The running tasks T558b, T559a and T794 do not overlap. T528a overlaps only in `pipeline.ax`, where T558a has no edit yet.

## Reproduction
Compiler: `build-snap-T794/build/axiomc2.exe`, sha256 `ca3e0393...`, identical to T558a's and T558b's HEAD builds; std of HEAD `ca4bba63`. No compiler was built; probe programs ran one at a time from the
scratchpad. Interp and native agree unless stated.

| Defect | Result | Task |
|---|---|---|
| 1. Move out of a `view` | Confirmed, and wider than reported: also `match`/`if let`, slice elements, stored views, generic `dup<T>`, twice in a row and in a loop (three drops) | T589; T588 first, because `match view(x)` does not compile and is the replacement |
| 1b. Move out of a `mut_view` without a new assignment | Confirmed: never assigned, assigned on one path, read while moved out, panic with `--panic unwind` | T590 |
| 2. Default bodies of traits | Confirmed: double drop with a generic argument type. Not reported before: capability checks are missing too, so a dangling view and an aliased `mut_view` build | T591 |
| 3. Operator result never dropped | Confirmed for generic impls only; a concrete impl is correct. Cause: `check_binary` returns the declared return type without substitution. Valid programs are rejected for the same reason | T592 |

I searched the board for each; no open or done task covers them. T445 (done) allowed moves out of `mut_view` with re-initialisation but did not require it.

## Other follow-ups
| Item | Decision |
|---|---|
| T558a 3: `[R; 2]` gives an internal error | T593. Also found: `[mut_view(x); 2]` is accepted (aliasing), and `let a = s[i]` never drops the other elements |
| T558a 4: `I.Item` | T599. In my program `S.Item` in a free function is not resolved at all; I did not reproduce the reported `AX_VERIFY_CALL_SIGNATURE` |
| T558a 5: slow `check` | T595. Reproduced: 2.5 s at depth 12, 63 s at depth 16; the time is in the own stage |
| T558a 6: errors printed twice | in T591 |
| T558a 7: `axtest_cache.prune` slow | no task: not reproduced, no effect on results, `--cache-dir` avoids it |
| T558b: tuple-struct patterns | T597 |
| T558b: `[N]T` with const `N` | T598. Also found: `[t; N]` gives an array with the wrong length; native panics on a valid index and `run` exits 127 without a message |
| T558b: `Clone` of large arrays expands per element | no task: code size only, no wrong result |
| T558b: `non_const_init_err.ax` fails | T596 and a baseline line. The compiler is right (SPEC-60 AXS-CTM-032); the test expectation is old |
| T794: stub list, `stage1_bootstrap` | T796, after T794, T558a and T558b |
| Plain non-`Copy` structs can still be duplicated | T594, low priority: breaks the rule, not memory safety |

## Order and models
T528a -> T558a -> T588 -> T589 -> T590 -> T593; T591 after T558a; T592 after T558a and T558b. T588 to T591 are opus/opus (ownership rules). T592, T593 and T598 are sonnet with an opus gate; the others are sonnet/sonnet.
T596 is ready now and touches only tests. T594 has the path `compiler`, so nothing else in the compiler runs beside it.

## Risks
- T589 and T590 may report bodies in std or compiler that rely on the old behaviour; I did not measure how many. Both tasks own `std`; for a compiler file the orchestrator extends the paths.
- P14's id block (T550-T599) is now full; later P14 tasks need suffix ids.
- T558a's gate must run again on a HEAD with T528a; the numbers in its report come from a tree without it.

## Checks
`taskctl.py lint` on all new and rewritten task files: OK. `taskctl.py validate`: OK (923 tasks). `harness_check.py`: HARNESS OK. `reqcov.py --strict`: COVERAGE OK, 0 gaps.
No file under the paths of T558b, T794, T528a or T559a and no source file of T558a was edited.

## Files of cycle 1 (already committed)
* `_workspaces/reports/unblock-T558a.md`
* `_workspaces/baseline-failures.txt`
* `_workspaces/tasks/todo/T058-dyn-trait-vtables-and-dynamic-dispatch.md`
* `_workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md`
* `_workspaces/tasks/todo/T323-phase-p23-gate-v1-0-conformance-freeze-release.md`
* `_workspaces/tasks/todo/T499m-split-driver-pipeline-stages.md`
* `_workspaces/tasks/todo/T531-e13-7-image-overlay-hir-mir-oracle-module-map.md`
* `_workspaces/tasks/todo/T558a-e14-2-conditional-copy-generic-instances.md`
* `_workspaces/tasks/todo/T571-e14-5-typeck-mir-index-autoderef-view-mut-view.md`
* `_workspaces/tasks/todo/T573-e14-1-sandboxed-comptime-asset-embedding-embed-bytes-str.md`
* `_workspaces/tasks/todo/T578-e14-1-comptime-cache-in-const-evaluator-production.md`
* `_workspaces/tasks/todo/T588-e14-6-match-on-view-scrutinee-binds-views.md`
* `_workspaces/tasks/todo/T589-e14-6-reject-move-out-of-view.md`
* `_workspaces/tasks/todo/T590-e14-6-mut-view-move-requires-reinit.md`
* `_workspaces/tasks/todo/T591-e14-6-ownership-checks-trait-default-bodies.md`
* `_workspaces/tasks/todo/T592-e14-6-overloaded-operator-result-type.md`
* `_workspaces/tasks/todo/T593-e14-6-array-repeat-and-element-moves.md`
* `_workspaces/tasks/todo/T594-e14-6-strict-non-copy-duplication.md`
* `_workspaces/tasks/todo/T595-e14-6-own-stage-exponential-nested-generics.md`
* `_workspaces/tasks/todo/T596-e14-6-fix-static-init-ui-test.md`
* `_workspaces/tasks/todo/T597-e14-6-tuple-struct-patterns.md`
* `_workspaces/tasks/todo/T598-e14-6-const-generic-array-members.md`
* `_workspaces/tasks/todo/T599-e14-6-associated-type-projection-free-functions.md`
* `_workspaces/tasks/todo/T795-e18-8-idle-machine-b6-wall-time.md`
* `_workspaces/tasks/todo/T796-e18-8-stage1-tests-on-axiomc2-refresh-stub-list.md`
* `spec/ROADMAP.md`
* `spec/SPEC-10-ownership.md`
* `spec/SPEC-11-capability.md`
* `spec/SPEC-12-drop.md`
* `spec/SPEC-50-unsafe-ub-ffi.md`
* `spec/diagnostics.md`
* `spec/decisions/ADR-0067-move-out-of-views.md`
* `spec/requirements/CATALOG.md`
