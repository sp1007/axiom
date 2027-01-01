# SPEC-11: Capability and Views

## Tóm tắt
Đặc tả này quy định hệ thống Capability (`view<T>` và `mut_view<T>`). Axiom không đòi hỏi lập trình viên viết lifetime annotation, compiler sẽ tự động kiểm tra owner-outlives. Chấp nhận *implicit temporary views* cho biểu thức và method receiver (chỉ sống đến hết statement). Cho phép *stored views* (view nằm trong struct) với điều kiện struct không outlive owner và cấm self-reference. Capability có tính chất độc quyền rạch ròi: `view` chỉ được đọc, `mut_view` đọc/ghi độc quyền.
Con trỏ thô từ `address_of`/`address_of_mut` không phải capability (AXS-CAP-008); local kiểu view khai báo sau owner chết trước khi owner bị drop ở cuối scope (AXS-CAP-009) — ADR-0036.
Hàm được trả về `view`/`mut_view` nếu có đúng một tham số gốc (ưu tiên `self`); view trả về giữ khoản mượn của đối số gốc ở chỗ gọi (AXS-CAP-010) — ADR-0058.
Hàm generic, giá trị hàm và closure: ở chỗ gọi mọi đối số có kiểu chứa view đều là gốc (AXS-CAP-010 call-site root set); đọc/ghi trực tiếp owner trong khi capability chồng vùng còn sống là xung đột (AXS-CAP-011) — ADR-0059. Với hàm generic, mọi tham số có kiểu khai báo nhắc tới tham số kiểu và kiểu sau thế chứa view cũng là gốc (cả hai phía, bất kể kiểu trả về); phân tích không bao giờ bỏ gốc khi tràn số slot mà mở rộng (ADR-0059 A1, A2); kết quả ghi vào projection (`h.v = f(..)`) do local gốc giữ (cập nhật yếu), aggregate nhiều view giữ capability của mọi thành phần (A3). Truyền `mut_view` tới vùng chứa có view (`vec_push(mut_view(v), view(s.x))`) làm local gốc giữ thêm capability của các đối số chứa view khác, và capability của local đó mang theo chúng (bắc cầu) (A4). Bản tạm `mut_view` truyền trực tiếp làm đối số gọi hàm được đặt chỗ hai pha (two-phase activation): cho phép READ trực tiếp owner ở các đối số sau trước khi lệnh gọi thực thi, trong khi WRITE/MOVE/drop và biến có tên vẫn bị từ chối (AXS-CAP-011, ADR-0061).
Không được move giá trị ra khỏi `view`; với `mut_view` thì phải gán lại trước khi hàm kết thúc; `match p.r` qua view chỉ đọc thì không move và không cần viết `view(...)` (AXS-CAP-012) — ADR-0067.

## 1. Capability Semantics

Capabilities in Axiom represent access rights without transferring ownership.

### AXS-CAP-001: Read-Only Views
A `view<T>` grants shared, read-only access to a place. Ownership is not transferred.

### AXS-CAP-002: Exclusive Mutable Views
A `mut_view<T>` grants exclusive read-write access to a place.

### AXS-CAP-003: Conflict Matrix
- **READ + READ**: Allowed simultaneously (multiple `view<T>`).
- **READ + WRITE**: Rejected. A `mut_view<T>` conflicts with any active `view<T>`.
- **WRITE + WRITE**: Rejected. Only one active `mut_view<T>` is permitted at a time.
- **Unknown Overlap**: Unknown overlaps (e.g., dynamic indices) are assumed to conflict unless statically proven disjoint.

### AXS-CAP-004: Provenance and Owner-Outlives
Every capability must have a valid provenance back to an owned place. The compiler enforces that the active capability cannot outlive its originating owner place. An owner cannot invalidate a live capability (e.g., cannot move or drop an owner while a view is alive).

### AXS-CAP-005: Implicit Temporary Views
Temporary views may be created implicitly (e.g., `a.method()`) for convenience. These views are **ephemeral** and their lifetime is strictly bounded to the end of the enclosing statement.

### AXS-CAP-006: Stored Views and Arena Escapes
Views can be stored inside custom struct fields ("stored views"). 
- The compiler statically verifies that instances of such structs do not outlive the owner of the referenced data.
- Self-referencing stored views within the same struct are strictly forbidden.
- For arena-owned values (T073a), the same outlives rule prevents arena-escape.

### AXS-CAP-007: `Str` and Slices
`Str` and generic slices (`[T]`) are implemented as views (not as bare pointer + length) and are subject to all standard capability conflict and lifetime rules.

### AXS-CAP-008: Raw Pointers Are Not Capabilities
`address_of(place)` / `address_of_mut(place)` (inside `unsafe`) take an ephemeral capability on the
place only for the duration of that expression (AXS-CAP-005). The resulting `*const T` / `*mut T`
holds no capability and has no region: the owner may afterwards be read, mutated, moved or dropped
while raw pointers to it exist, and the checker reports nothing (a dangling raw pointer is the
`unsafe` author's responsibility, REQ-FFI-011). In particular, a raw pointer local never produces
`AX_CAP_OUTLIVES_OWNER`. [ADR-0036 §2; T141 QA N5]

### AXS-CAP-009: View Locals and Scope-End Drops
A view held in a local is active from its creation to its last use, and never past the end of its
own scope. At a scope end the locals die in reverse declaration order (SPEC-12 AXS-DROP-002), so
the implicit drop of an owner declared before a view local happens after that view is dead:
`let a = S {}; let va: view<S> = view(a);` is valid whether or not `S` needs drop. The scope-end
drop of an owner conflicts only with a view that is still used afterwards or that outlives the
owner (stored in a longer-lived place, returned): that is AXS-CAP-004 / `AX_CAP_OUTLIVES_OWNER`.
[ADR-0036 §3; T141 QA round 0 note]

Dropping a value uses the views in it when a `Drop` impl that runs can read them: the impl of a type with a view in a declared field, or of a generic type whose
parameter stands for a type with a view and has a bound with methods (`F: FnOnce`). Then `let g = Guard { v: view(w) }; let z = w;` is `AX_CAP_OUTLIVES_OWNER`, and the help is
``drop `g` first``. A type without a `Drop` of its own, and a container with an unbounded parameter (`Vec<view<R>>`), do not use their views when dropped; a value that was
moved away is not dropped. The compiler finds this out from the types; there is no annotation. [ADR-0070 D4; T558q]

### AXS-CAP-010: Returned Views (Single-Root Elision)
A function may return a type containing `view<T>` / `mut_view<T>` (directly or in an aggregate,
`Option`, tuple) iff it has a *root parameter*: the receiver if it is `self: view<Self>` or
`self: mut_view<Self>`, otherwise the only parameter whose type contains a view. A `mut_view` return
needs a `mut_view` root. No root, several non-receiver roots, or `mut_view` from a `view` root:
`AX_TYPE_STORED_VIEW_ESCAPE`. In the callee every returned view must be derived from the root
(projection, reborrow, call of a root-returning function); a view of a local or by-value parameter is
`AX_CAP_OUTLIVES_OWNER`. At the call site the returned value is a reborrow of the root argument: its
owner holds a read/exclusive capability for the returned value's whole live range (AXS-CAP-003/004).
The rule reads only the signature, so it holds across modules and libraries. `Str`/slice returns are
unchanged. [ADR-0058 D1; T514d]

**Call-site root set** (generic instances, function values, closures). For a call whose result type after
substitution contains a view: (1) a resolved fn item whose *declared* return type contains a view uses its single
declared root; (2) a resolved fn item whose declared return type contains no view but whose instantiated return
type does (a type parameter instantiated with a view-containing type) roots the result in **every** argument whose
instantiated type contains a view; (3) a function value (`fn(..)` pointer, `dyn` call, closure, and a method value `Type.method` once the front end supports it) roots it in the
only view-containing argument if there is exactly one, otherwise in every view-containing argument — there is no
"first parameter is the receiver" guess. The result is a reborrow of each root (read or exclusive by the root's
view kind) and must not outlive any root owner. Closures are exempt from the definition-site single-root rule;
in a closure body every view parameter and captured view is a root, and a closure whose environment holds a view
is itself one more root at its call sites. [ADR-0059 D1, D2; T514f, T514g]

**Generic fn items under rule (1).** When the callee of rule (1) is a *generic* fn item (it has type parameters),
its root set is the declared single root **plus** every parameter whose declared type mentions a type parameter
and whose instantiated type contains a view. The same set is used on both sides: the callee-side provenance pass
treats those parameters as ROOT, and the call site roots the result in each of the corresponding arguments. This
holds regardless of the declared return type (a type-parameter value can reach a `view<u32>` return through a
trait bound, e.g. `t.get()`), so `first_and<T>(a: view<u32>, t: T) -> (view<u32>, T)` with `T = view<u32>` roots
the result in both arguments. Parametricity guarantees the extra roots only add borrows; no program admitted at
the definition changes. [ADR-0059 D1 amendment A1; T514f]

**No root is ever dropped.** An implementation may bound the number of capability slots it tracks per local, but
when a call (or a nested multi-root result, or an aggregate) has more distinct roots than the current width it
must widen the analysis (rerun with a larger width; the number of whole-local `Ref` statements of the body is
always enough) or treat the overflow conservatively — it must never discard or overwrite a root. Duplicate
capabilities on the same place are merged (exclusive wins). [ADR-0059 D1 amendment A2; T514f]

**Projected destinations and multi-view aggregates.** The capabilities of a call result (or of any
view-containing value) are held by the destination's *base local* also when the destination is a projection
(`h.v = f(view(y))`, `t.0 = view(y)`): this is a weak update — the local keeps the capabilities it already held
and gains the new ones. An aggregate (tuple, struct, array, enum variant, closure environment) built from several
view-containing operands holds the capabilities of **every** operand; copying or moving it (`keep = t`), passing
it as an argument (`keep = id(t)`) or projecting a view out of it carries all of them (widening per A2). [ADR-0059
D1 amendment A3; T514l]

**Views stored through a `mut_view` argument.** At every call, for each argument whose instantiated type is (or
contains) `mut_view<C>` with `C` containing a view type (a closure type counts when its environment holds a view),
the argument's base local gains, as a weak update, the capabilities of every other view-containing argument
(`vec_push(mut_view(v), view(s.x))` makes `v` hold `s`'s read capability). A capability of a local that holds
capabilities carries them too, so a result rooted in that local (`vec_pop(mut_view(v))`) keeps the stored owners
borrowed after the holder's own last use. [ADR-0059 amendment A4; T514n]

### AXS-CAP-011: Owner Access While a Capability Is Live
A direct use of an owner place or of a projection of it is an access of that region: a read (load, copy,
by-value pass of a `Copy` value, comparison, `match` scrutinee read) is READ; an assignment, compound assignment
or write through a field/index projection is WRITE. While a capability on an overlapping region is live (its
AXS-CAP-009 live range, including returned views), READ against a live `mut_view` is `AX_CAP_CONFLICT_READ` and
WRITE against a live `view` or `mut_view` is `AX_CAP_CONFLICT_MUT`; READ against live `view`s only is allowed.
Overlap follows AXS-CAP-003 (disjoint fields allowed, unknown overlap conflicts). Moves and drops stay
AXS-CAP-004 (`AX_CAP_OUTLIVES_OWNER`). Accesses through the capability itself (`*m = 7u32`) and through raw
pointers (AXS-CAP-008) are not owner accesses. [ADR-0059 D3; T514h; REQ-CAP-034, REQ-CAP-035]

**Two-phase activation for temporary call-argument `mut_view`s.** An unnamed compiler temporary (`MIR_LOCAL_TEMP`)
initialized by a direct `mut_view(...)` (`MIR_RVALUE_REF`, not a returned view `CAP_VK_RETURNED`) whose sole use
in the body is as a direct argument of a single `Call` terminator (not live after the call) is *reserved* from its
creation until that call executes (*activation*). While reserved, direct owner READs in later arguments of the
same call (including `f(mut_view(*b), b.n)` and direct `Copy` arguments of the call) are allowed; direct owner
WRITEs (`AX_CAP_CONFLICT_MUT`), MOVEs/drops (`AX_CAP_OUTLIVES_OWNER`), and conflicting `view`/`mut_view` creations
(AXS-CAP-003) remain rejected. Named `let` bindings (`let m = mut_view(a); let y = a; f(m)`) and returned-view
temporaries (`g(first(mut_view(a)), a.x)`) are never reserved and remain `AX_CAP_CONFLICT_READ`. [ADR-0061; T514h]

### AXS-CAP-012: No Move Out Through a View
An *owner-like* type is a non-`Copy` type that, by value and transitively, has a destructor, contains a `mut_view`, a closure, a coroutine or an
owned `dyn` value, or is a type parameter without a `Copy` bound in scope. Rules 1 and 2 hold for every non-`Copy` type; until T594 the compiler
enforces them for owner-like types only.
1. **`view`.** A by-value use (load, argument, return, by-value use of a pattern binding, closure capture) of a place whose path goes through a `Deref` of a
   `view` is `AX_MOVE_OUT_OF_PLACE`. The help names `view(place)` and `clone()`.
2. **`mut_view`.** Such a use through `mut_view` dereferences only is a move and leaves a hole. The moved path must be assigned again on every path
   that reaches a function exit; otherwise `AX_MOVE_OUT_OF_PLACE` at the move, with a note at the exit. While the hole is open, reading,
   viewing or moving the path, a prefix or a sub-place, passing on or returning a capability that covers it, is `AX_MOVE_USE_AFTER_MOVE`,
   and an `await` or `yield` is `AX_MOVE_OUT_OF_PLACE` (the coroutine can be dropped there).
3. **Unwinding.** If a panic unwinds out of the function while a hole is open, the process aborts, because the owner in a caller would drop the
   moved value again.
4. **Patterns on a place behind a view.** When the scrutinee is a place whose path goes through a `Deref` of a `view` or `mut_view` (`match p.r`,
   `match *p`, `match self.r`), a binding of a non-`Copy` payload `F` has type `F` and is *in place*: it names the payload where it is, moves
   nothing, is not dropped at the end of the arm, and holds a read capability on the payload while it is live. Reading a field, calling a method that
   takes `view<Self>`, comparing, `view(q)` and matching on `q` again are uses in place. A by-value use of `q` (argument, `let`, return, aggregate
   operand, by-value capture, or a by-value use of a binding of a nested match on `q`) is a move of the payload: through a `view` it is
   `AX_MOVE_OUT_OF_PLACE` at that use (rule 1); through `mut_view`s only, the payload is moved when the pattern matches and rule 2 applies.
   A `mut` binding counts as a by-value use. `Copy` payloads are copied; `_`, `..` and patterns without bindings move nothing. Owned
   scrutinees follow AXS-DROP-009.
5. **Patterns on a view value.** A scrutinee whose type is `view<E>` (`match view(p.r)`, `match p`) binds a `Copy` payload by
   copy and any other payload `F` as `view<F>`; with `mut_view<E>` every payload is bound as `mut_view<F>`. The bindings keep the root of the
   scrutinee (AXS-CAP-010), and several bindings of one pattern are disjoint. Rules 4 and 5 hold for `match`, `if let`, `while let`, `let ... else`
   and a plain `let P = e;`: the source of a pattern is a place, read or moved from directly through a field, a closure capture or a view, so
   `let W { a, .. } = view(w)` binds `a: view<R>` and drops nothing, and `let W { c, .. } = w` inside a closure that only reads the `Copy` part
   `c` captures `w` by view and drops it once, in its owner (T599r).
Raw-pointer places are not covered (`unsafe`, SPEC-50). [SPEC-50 AXS-UNS-007; ADR-0067 D2, D3; REQ-OWNER-013, REQ-CAP-012, REQ-CAP-018, REQ-CAP-024, REQ-EXP-077]

## 2. Requirements for MIR

The MIR must carry:
- **View/Region Annotations**: To statically track overlapping accesses.
- **Storage Markers**: Differentiating ephemeral temporaries vs durable paths for region bounding.

## 3. Test Matrix (Capability)

| Rule | Program Pattern | Valid? | Task |
| --- | --- | --- | --- |
| AXS-CAP-001 | `let a = NonCopy(); view_fn(a); let b = a;` | Yes (Ownership kept) | T048 |
| AXS-CAP-003 | `let a = NonCopy(); let v1 = view(a); let v2 = mut_view(a);` | No (Conflict) | T048 |
| AXS-CAP-004 | `let v: view<i32>; { let a = 1; v = view(a); }; print(v);` | No (Outlives owner) | T048 |
| AXS-CAP-005 | `let a = Object(); a.method();` | Yes (Implicit ephemeral) | T048 |
| AXS-CAP-006 | `struct S { v: view<i32> }; let s: S; { let a = 1; s = S(view(a)); }` | No (Stored view escapes owner) | T048 |
| AXS-CAP-007 | `let arr = [1, 2]; let s = arr.slice(); let m = mut_view(arr);` | No (Slice conflict) | T048b |
| AXS-CAP-008 | `let mut b = D {}; let p: *mut D = unsafe { address_of_mut(b) };` (`impl Drop for D`) | Yes (raw pointer holds no capability) | T157 |
| AXS-CAP-009 | `let a = D {}; let va: view<D> = view(a);` (`impl Drop for D`), end of function | Yes (`va` dies before `a` is dropped) | T157 |
| AXS-CAP-009 | `let mut keep: view<D> = view(x0); { let a = D {}; keep = view(a); } use(keep);` | No (`AX_CAP_OUTLIVES_OWNER`) | T157 |
| AXS-CAP-010 | `fn first(self: mut_view<Buf>) -> mut_view<u32> { return mut_view(self.data[0]) }` then `let m = b.first(); m = 1u32;` | Yes (root `self`) | T514d |
| AXS-CAP-010 | `let m = b.first(); let r = view(b); use(m);` | No (`AX_CAP_CONFLICT_READ`: `b` exclusively borrowed while `m` lives) | T514d |
| AXS-CAP-010 | `fn pick(a: view<u32>, b: view<u32>) -> view<u32>` | No (`AX_TYPE_STORED_VIEW_ESCAPE`: two roots) | T514d |
| AXS-CAP-010 | `fn bad(x: u32) -> view<u32> { return view(x) }` | No (`AX_TYPE_STORED_VIEW_ESCAPE`: no root) | T514d |
| AXS-CAP-010 | `fn bad2(self: view<Buf>) -> view<u32> { let t = 1u32; return view(t) }` | No (`AX_CAP_OUTLIVES_OWNER`) | T514d |
| AXS-CAP-010 | `fn pick<T>(a: T, b: T) -> T { b }`; `let mut keep = view(x); { let y = 2u32; keep = pick(view(x), view(y)) } use(keep)` | No (`AX_CAP_OUTLIVES_OWNER`: every view argument of a generic instance is a root) | T514f |
| AXS-CAP-010 | `let r = pick(view(x), view(y)); use(r);` with `x`, `y` alive | Yes | T514f |
| AXS-CAP-010 | `fn get_first<T: Get>(a: view<u32>, t: T) -> view<u32> { t.get() }` called with `t` a view of a dying `y`, result kept | No (`AX_CAP_OUTLIVES_OWNER`: type-parameter parameter is a root, amendment A1) | T514f |
| AXS-CAP-010 | `{ let y = 2u32; h.v = first(view(y)) } use(h.v)` (`first(a: view<u32>) -> view<u32>`) | No (`AX_CAP_OUTLIVES_OWNER`: projected destination, amendment A3) | T514l |
| AXS-CAP-010 | `{ let y = 2u32; let t = (view(y), view(x)); keep = t } use(keep)` | No (`AX_CAP_OUTLIVES_OWNER`: aggregate holds every operand's capability, amendment A3) | T514l |
| AXS-CAP-010 | `pick9<T>(a..i: T) -> T` with `view(y)` as the 8th of 9 view arguments, `y` dying | No (`AX_CAP_OUTLIVES_OWNER`: roots past the slot width are not dropped, amendment A2) | T514f |
| AXS-CAP-010 | `let f = \|b: mut_view<u32>\| -> mut_view<u32> { b }; let m = f(mut_view(x)); let r = view(x); *m = 2u32;` | No (`AX_CAP_CONFLICT_READ`) | T514g |
| AXS-CAP-010 | `let mut v = vec_new(); { let s = S { x: 1u32 }; vec_push(mut_view(v), view(s.x)) } let r = vec_pop(mut_view(v)); use(r)` | No (`AX_CAP_OUTLIVES_OWNER`: `v` holds `s`'s capability, amendment A4) | T514n |
| AXS-CAP-010 | `vec_push(mut_view(v), view(s.x)); let r = vec_pop(mut_view(v)); consume(s); use(r)` | No (`AX_CAP_OUTLIVES_OWNER`: `r` rooted in `v` carries `s`'s capability, amendment A4 transitivity) | T514n |
| AXS-CAP-011 | `let m = mut_view(a); a = 9u32; *m = 7u32;` | No (`AX_CAP_CONFLICT_MUT`) | T514h |
| AXS-CAP-011 | `let m = mut_view(a); let y = a; *m = 7u32;` | No (`AX_CAP_CONFLICT_READ`) | T514h |
| AXS-CAP-011 | `let v = view(a); a = 9u32; use(v);` | No (`AX_CAP_CONFLICT_MUT`) | T514h |
| AXS-CAP-011 | `let m = mut_view(s.x); s.y = 1u32; *m = 2u32;` | Yes (disjoint fields) | T514h |
| AXS-CAP-011 | `f(mut_view(*b), b.n)` / `bump(mut_view(a), a)` | Yes (two-phase temporary call-arg `mut_view`, ADR-0061) | T514h |
| AXS-CAP-011 | `bump(mut_view(a), { a = 9u32; 1u32 })` | No (`AX_CAP_CONFLICT_MUT`: write during reservation, ADR-0061) | T514h |
| AXS-CAP-011 | `take(mut_view(s), consume(s))` | No (`AX_CAP_OUTLIVES_OWNER`: move during reservation, ADR-0061) | T514h |
| AXS-CAP-011 | `let m = mut_view(a); let y = a; bump(m, y)` | No (`AX_CAP_CONFLICT_READ`: named local not reserved, ADR-0061) | T514h |
| AXS-CAP-012 | `fn f(p: view<S>) { let a = p.r; }`, `*p`, `eat(p.r)`, `match p.r { Option.Some(q) => eat(q), ... }` (`r` droppable) | No (`AX_MOVE_OUT_OF_PLACE`) | T589 |
| AXS-CAP-012 | `fn dup<T>(p: view<T>) -> T { *p }`; the same with `T: Copy` | No (`AX_MOVE_OUT_OF_PLACE`); Yes | T589 |
| AXS-CAP-012 | `fn f(p: mut_view<S>) { let a = p.r; p.r = mk(); }` | Yes (`a` dropped once) | T590 |
| AXS-CAP-012 | `let a = p.r; if c { p.r = mk(); }` with `p: mut_view<S>` | No (`AX_MOVE_OUT_OF_PLACE`) | T590 |
| AXS-CAP-012 | `let a = p.r; see(view(*p)); p.r = mk();` | No (`AX_MOVE_USE_AFTER_MOVE`) | T590 |
| AXS-CAP-012 | `p.r = boom(p.r)`, `boom` panics under `--panic unwind` | aborts, no second drop | T590 |
| AXS-CAP-012 | `match p.r { Option.Some(q) => q.x, Option.None => 0 }`, `p: view<S>` or `mut_view<S>` | Yes (`q` in place, nothing moved) | T588 |
| AXS-CAP-012 | `match p.r { Option.Some(q) => { p.r = Option.None; q.x }, ... }`, `p: mut_view<S>` | No (`AX_CAP_CONFLICT_MUT`) | T588 |
| AXS-CAP-012 | `match view(p.r) { Option.Some(q) => q.x, Option.None => 0 }` | Yes (`q: view<R>`, nothing moved) | T588 |

## References
- `docs/base/specs/0177`, `docs/base/tasks/0541`, `docs/base/tasks/0270`
- [ADR-0014](../decisions/ADR-0014-ownership-capabilities-drop-semantics.md)
- [ADR-0058](../decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md) (AXS-CAP-010)
- [ADR-0059](../decisions/ADR-0059-view-roots-generic-closure-owner-access.md) (AXS-CAP-010 call-site roots, AXS-CAP-011)
- [ADR-0061](../decisions/ADR-0061-two-phase-call-arg-mut-view.md) (AXS-CAP-011 two-phase call-argument `mut_view` activation)
- [ADR-0067](../decisions/ADR-0067-move-out-of-views.md) (AXS-CAP-012)
