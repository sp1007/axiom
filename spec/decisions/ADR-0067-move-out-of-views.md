# ADR-0067 — Moving values out of views and arrays, ownership checks of generic instances and trait default bodies

Status: accepted (2026-12-22, architect; owner-delegated decision). D1, D5: Type A/B (implementation and clarification of existing
rules). D2, D3, D4: Type C (programs accepted today are rejected).
Amended: 2026-12-23 (owner feedback, REQ-OWNER-013): D3 option 3, `match p.r` needs no `view(...)`.
Amended: 2026-12-24 (unblock-T558a cycle 2): D6, limits of D1 until T599.
Revisit: yes — D2 rule 2 (a move out of a `mut_view` with re-initialisation could be forbidden outright, as in Rust) and D4 rule 2
(element-level tracking is post-v1, REQ-OWN-049).

## Tóm tắt

- **Lỗi:** mã an toàn hiện có thể làm một giá trị bị drop hai lần: `let a = *p` hoặc `let a = p.r` với `p: view<...>` được chấp
  nhận, kể cả trong vòng lặp, `match p.r { Some(q) => ... }` và hàm generic `fn dup<T>(p: view<T>) -> T { *p }`.
- **D1:** thân hàm generic được kiểm tra một lần với các ràng buộc của nó, và `build` kiểm tra lại move/khởi tạo trên từng bản cụ
  thể, như `run` đang làm. T558a được thêm `pipeline.ax` để làm việc này.
- **D2 (AXS-CAP-012):** không được move ra khỏi `view`. Với `mut_view`, chỉ được move ra nếu chỗ đó được gán lại trên mọi đường đi
  trước khi hàm kết thúc; trong lúc còn trống thì không được đọc hay cho mượn; nếu panic giữa chừng thì dừng tiến trình thay vì
  drop hai lần.
- **D3 (sửa 2026-12-23 theo góp ý của chủ dự án):** lập trình viên cứ viết `match p.r { Some(q) => q.x, ... }`, không phải thêm `view(...)`.
  Nếu `q` chỉ được đọc thì nó chỉ thẳng vào vị trí gốc, không move gì. Chỉ khi dùng `q` theo giá trị (`eat(q)`, `return q`) thì mới là
  move và chịu D2. Kiểu của `q` không đổi. `match view(x)` vẫn hợp lệ nhưng không bắt buộc. Làm trước D2 (T588).
- **D4:** `[e; N]` với `N >= 2` cần kiểu `Copy`; không được move một phần tử ra khỏi mảng bằng chỉ số.
- **D5:** thân mặc định của phương thức trong trait phải qua đủ các bước kiểm tra ownership và capability. Hiện `build` bỏ qua, kể cả
  trường hợp trả về view tới biến cục bộ đã chết.
- **D6 (2026-12-24):** compiler hiện gán cho giá trị `T.Item` kiểu của một tham số khác, nên có thể hỏng bộ nhớ. Đến khi T599 sửa tận gốc, giá trị
  kiểu `T` trần không được coi là `Copy` dù có `T: Copy` (như trước nay); `W<T>` thì được.
- **Thứ tự:** áp dụng trước cho các kiểu có thể gây lỗi bộ nhớ (có `Drop`, chứa `mut_view`, closure, tham số kiểu không có `Copy`),
  sau đó mới tới mọi kiểu không `Copy` (T594), vì mã std và compiler có thể đang sao chép các struct thường.

## Context

T558a QA round 0 and fix round 1 (`_workspaces/reports/T558a-qa.md`, `T558a-report.md`). Every program below was built with the
compiler of HEAD `ca4bba63` (`axiomc2.exe` sha256 `ca3e0393...`); `run` and native behave the same unless stated. `R` has a `Drop`.

| Program | Result at HEAD |
|---|---|
| `fn f(p: view<R>) { let a = *p; }`, `let a = p.r`, `p[0]` on `view<[R]>`, `let a = h.v.r` with a stored view | accepted, `R` dropped twice |
| `let a = p.r; let b = p.r;` or `eat(p.r)` in a loop, `p: view<S>` | accepted, dropped three times |
| `match p.r { Option.Some(q) => q.x, ... }`, `if let Option.Some(q) = p.r` | accepted, dropped twice |
| `fn dup<T>(p: view<T>) -> T { *p }` with `T = R` | accepted, dropped twice |
| `let a = p.r` with `p: mut_view<S>`, never, or only on one path, assigned again | accepted, dropped twice |
| `let a = p.r; see(view(*p)); p.r = ...` | accepted, `see` reads the moved value |
| `p.r = boom(p.r)`, `boom` panics, `--panic unwind`, `catch_unwind` in the caller | dropped twice |
| `let a = *p; let b = *p;` with a struct that stores a `mut_view<i32>` | accepted, two live `mut_view`s of one `i32` |
| `[mut_view(x); 2]` | accepted, two live `mut_view`s of one `i32` |
| `[R { x: 1 }; 2]`, also `; 1` and `; 0` | `AX_VERIFY_MISSING_DROP` (internal check, wrong message) |
| `let a = s[i]` with `s: [2]R` | accepted, the other element is never dropped |
| `match view(p.r) { Option.Some(q) => ... }` | `AX_TYPE_MISMATCH`: there is no way to look at a payload without a move |
| default trait body returning `view(a)` of its local `a`, or holding a `view` and a `mut_view` of one local | `check` and `build` accept it, `run` rejects it |
| default trait body with `eat(u.v); eat(u.v);`, `u: H<R>` | `check` and `build` accept it, dropped twice; `run` rejects it |

SPEC-50 AXS-UNS-007 already says that a capability never becomes an owned value unless the type is `Copy` (REQ-CAP-024), that a
`mut_view` cannot be duplicated (REQ-CAP-018) and that patterns on a view scrutinee bind views (REQ-CAP-012, REQ-EXP-077). T445 made moves
out of `mut_view` places with later re-initialisation work through run-time drop flags, but nothing requires the re-initialisation.

## Options

### D1 — generic instances
1. Check at the use only (`copy_req_*`). Not sound alone: drop glue is no expression, and some types cannot be derived at a use.
2. Re-check every concrete instance only. Sound for moves, but `check` says nothing about an unused generic function.
3. **Both (chosen).** 4. Forbid `Copy` bounds in `Drop` impls: rejects valid programs and leaves the second gap.

### D2 — moves out of `mut_view`
1. Forbid, as for `view`. Simplest, but breaks std and tests that rely on T445 (`self.guard = Option.Some(g2)` after a `match`), and needs a safe
   `replace`/`take` first.
2. **Allow it when the place is certainly re-initialised (chosen).** It is a forward data-flow check on the place states that exist already.
3. Keep today's behaviour. Rejected: unsound.

### D3 — patterns through a view
1. Bind views silently for a scrutinee such as `p.r`. Rejected: REQ-EXP-072 forbids turning a move into a read without a visible view.
2. Only a scrutinee whose type is a view binds views: `match view(p.r)`, `match p`. Chosen on 2026-12-22, replaced on 2026-12-23: the owner
   rejected that programmers must remember to write `view(...)` to read a payload.
3. **Bind in place, decided by use (chosen 2026-12-23).** For `match p.r` behind a view, a binding that is only read names the payload where it
   is; a by-value use of it is a move and falls under D2. The binding keeps its type `F`, so nothing in the arm is written differently and
   type checking does not depend on the use. Unlike option 1 no move becomes a read: a by-value use stays a move and is still rejected.
   Option 2 stays valid syntax for a scrutinee that has a view type.

### Scope of the first step
1. All non-`Copy` types at once. Correct end state, but an unknown number of plain structs in std and compiler are copied this way.
2. **First the types where a duplicate breaks memory safety, then the rest (chosen).**

## Decision

**D1.** A generic body is checked once under its declared bounds and each use must satisfy those bounds (T558a). In addition `build`
repeats the move/init check on every concrete instance, before drop elaboration, as `run` does. This is the block of T558k
in `pipe_build_item_body` (`compiler/driver/pipeline.ax`).

**D2.** SPEC-11 AXS-CAP-012 rules 1 to 3. An *owner-like* type is a non-`Copy` type that, by value and transitively, has a destructor,
contains a `mut_view`, a closure, a coroutine or an owned `dyn` value, or is a type parameter without a `Copy` bound in scope.
Violations give the new code `AX_MOVE_OUT_OF_PLACE`. Raw-pointer places are not affected (`unsafe`, SPEC-50).

**D3.** SPEC-11 AXS-CAP-012 rules 4 and 5. Owned scrutinees (no view on the path) are unchanged.

**D4.** SPEC-10 AXS-OWN-008. (1) `[e; N]` with `N >= 2`, or with `N` a const parameter, requires a `Copy` element; `N == 1` moves `e`; `N == 0`
evaluates `e` and drops it once. (2) Moving an element out by index is rejected; the array would be moved as a whole and the other elements lost.

**D5.** The default body of a trait method is an ordinary generic body with `Self` as parameter. All passes that check functions
(unsafe, init/move, capability, MIR verifier) run on it in `check` and `build`, whether or not an impl uses it.

**D6 (2026-12-24, limits until T599).** Typeck gives a value of an associated type (`Self.Item`) the type of an unrelated parameter, in any generic body and without a bound that shows it. `T: Copy` then seems to make it `Copy`.
Following such values through the MIR was tried and lost some (T558a round 2, F11). Limiting the rule to functions with a bound on a trait with an associated type is not enough either (`unblock-T558a.md`, cycle 2). Therefore:
1. Until T599, a bare parameter, and an array, tuple or `@repr(C)` union of one, is not `Copy` in a generic body, whatever its bounds. This is the behaviour before T558a. `W<T>` follows AXS-OWN-003. The compiler accepts no copy
   that it rejected before T558a.
2. Still open until T599, as before T558a: a `W` that holds a value of an associated type counts as `Copy` when the parameter does, and can be dropped twice.
3. Two valid programs are refused until T599: a `Copy` item obtained through a default method in `f<T>` without `T: Copy`, wrapped in `W` and passed to a function with a `Copy` bound; and a closure in a trait default method that passes a
   bare `T: Copy` by value and is called twice (`run` refused it before; `build` now agrees).
4. T599 gives associated types an identity of their own and removes 1 to 3. The user never learns a rule for this: the plain spelling becomes correct.

**Order.** D2 and D4 are enforced for owner-like types first (T589, T590, T593). T594 extends them to every non-`Copy` type after
migrating std and compiler sources. Until then a plain struct without destructor may still be duplicated; that breaks the rule but not memory safety.

| Decision | Task |
|---|---|
| D1 | T558k (instances in `build`), T558a (bounds) |
| D6 | T558a (1), T599 (end of 1 to 3), T599c (spelling `S.Item` in free functions) |
| D3 | T588 (before T589, so that no read-only `match` is ever rejected) |
| D2 rule 1 | T589 |
| D2 rules 2, 3 | T590 |
| D4 | T593 |
| D5 | T591 |
| all non-`Copy` types | T594 |

## Consequences
- User code that reads a droppable payload with `match p.r { Option.Some(q) => ... }` through a view stays as it is and becomes correct.
- Through a `mut_view`, a binding that is only read no longer empties the place. Code that overwrites the place and then still reads such a
  binding gets `AX_CAP_CONFLICT_MUT`; the help says to move the value out first (`let r = q`).
- axiom0 is frozen and keeps the old behaviour, and it cannot compile `match view(...)`. `compiler/` and the std modules in its bundle must not
  use that form. `match p.r` compiles with both, but axiom0 still moves there: a droppable payload in code that axiom0 compiles is
  inspected through a raw pointer in `unsafe`, as before.
- `mem.replace` in `std/core/mem.ax` stays `unsafe`; code that uses it is not changed.

## Sources
SPEC-10 AXS-OWN-002/003/006, SPEC-11 AXS-CAP-001/002/010, SPEC-12 AXS-DROP-003/006/007, SPEC-50 AXS-UNS-007, SPEC-54 AXS-PAN-010..012;
0124 §16, §19, §36, §42; 0130 §46, §50; REQ-CAP-012, REQ-CAP-018, REQ-CAP-024, REQ-EXP-072, REQ-EXP-077, REQ-OWN-049, REQ-OWNER-013; ADR-0036, ADR-0066.
