# ADR-0058 — T514 follow-ups: returned views, `@global_allocator` dispatch, `PanicInfo` forwarding, freestanding reachability

Status: accepted (2026-12-09, architect, triage of T514). Class: TYPE B (D2, D3, D4, D5) and TYPE C (D1:
new admissible signatures). Revisit: yes (D1 elision rule, see "Revisit").

## Tóm tắt

T514 (tầng `std.core`/`std.alloc` freestanding) đã xong nhưng lộ 5 chỗ compiler còn thiếu, đều cần cho
REQ-OWNER-011 (viết kernel/bootloader bằng Axiom). Quyết định:
(1) Hàm được phép trả về `view<T>`/`mut_view<T>` nếu nó có đúng một "gốc" là tham số view: nếu có
`self: view<Self>`/`mut_view<Self>` thì gốc là `self`, nếu không thì phải có đúng một tham số kiểu view.
Không có cú pháp lifetime; quy tắc chỉ đọc chữ ký nên dùng được qua module/thư viện. Ở chỗ gọi, view trả về
giữ khoản mượn của đối số gốc cho tới khi nó chết. Trả view của biến cục bộ vẫn bị cấm.
(2) `@global_allocator` thật sự được dùng: trong binary có allocator này, các intrinsic `heap_alloc`/
`heap_realloc`/`heap_free` được hạ thành lời gọi `GlobalAlloc.alloc/dealloc` của static đã đăng ký (Box,
Vec, String không phải sửa).
(3) `panic(msg)` chuyển đúng thông điệp và vị trí `file:line:col` tới `@panic_handler` qua một `PanicInfo`
dựng sẵn, không cấp phát heap.
(4) Lỗi link `__ax_host_print` (hàm `trace_poll` của `std.future` bị phát ra dù không ai gọi) là lỗi khả
năng tới được (reachability), sửa ở compiler, không né trong std.
(5) Truy cập CPU vào `DmaBuffer` khi đang truyền DMA báo mã riêng `AX_CAP_DMA_ACTIVE_CONFLICT`.
Mỗi điểm có task riêng T514a–T514e; T515 (conformance P13) phụ thuộc cả năm.

## Context

T514 (accepted 88131c8d) delivered the freestanding `std.core` + `std.alloc` layer with explicit
allocator passing because the compiler lacks five things (`_workspaces/reports/T514-report.md` §Follow-ups,
`_workspaces/reports/T514-qa.md` §Follow-ups (architect)):

1. `@global_allocator` is validated (T512) but `Box`/`Vec`/`String` still call `std.core.host.heap_*`,
   which lower to the hosted heap; SPEC-52 AXS-FRE-012 says the registered static receives all
   `RuntimeCap.HeapAlloc` requests.
2. A freestanding program owning a Drop `T` through `ForeignBox<T, A>` fails deterministically with
   `AX_LINK_UNDEFINED_SYMBOL '__ax_host_print' (in function 'trace_poll')`: `std.future.trace_poll` is
   emitted although no root reaches it (AXS-FRE-021 requires declaration reachability).
3. The `@panic_handler` thunk passes the constant message "explicit panic" and zero `file/line/col`
   (AXS-FRE-011 `PanicInfo` is meaningless for a kernel's panic screen).
4. Any return type containing `view`/`mut_view` is rejected (`AX_TYPE_STORED_VIEW_ESCAPE`,
   `compiler/own_mir_verify/session.ax check_fn_stored_view_escape`), so SPEC-52 Example 2
   `dma_buf.as_mut_view()`, SPEC-51 `MaybeUninit.write -> mut_view<T>` and SPEC-53 `pin.page_mut_view()`
   are inexpressible. `spec/diagnostics.md` already describes the code as "appears in a function return type
   without a valid input-rooted lifetime", and SPEC-24 §136 records a "returned capability provenance mask",
   so the corpus assumes input-rooted returns but no canonical rule defines them. Also, a function-pointer
   type with a `mut_view<T>` parameter fails `AX_VERIFY_CALL_SIGNATURE`.
5. `AX_CAP_DMA_ACTIVE_CONFLICT` (SPEC-52 AXS-FRE-050) is never emitted; the exclusion is structural (the
   transfer consumes the buffer) and surfaces as `AX_MOVE_USE_AFTER_MOVE`.

## Options

D1 returned views: (a) keep rejecting (blocks the spec examples above); (b) explicit region/lifetime
syntax (new surface syntax, large checker change, contradicts the frozen "ownership ≠ borrow checker"
model); (c) signature-only elision with one root parameter (Rust's elision rules, without annotations).
D2 allocator dispatch: (a) rewrite `Box`/`Vec`/`String` to be generic over an allocator; (b) lower the
three heap intrinsics to the registered static in the compiler; (c) link-time symbol override
(`__ax_heap_alloc` defined by the user).
D3 panic info: (a) keep `axiom_panic(ptr, len)` and add file/line/col registers; (b) every panic site
materialises a `PanicInfo` and calls one entry `axiom_panic_info(info: *const PanicInfo)`.

## Decision

**D1 (rule AXS-CAP-010, SPEC-11).** Option (c). A function (free function or method, including trait
methods) may have a return type that contains `view<T>` or `mut_view<T>` (directly or inside an
aggregate, `Option`, tuple) iff it has a *root parameter*:
- if it has a receiver `self: view<Self>` or `self: mut_view<Self>`, the root is `self`;
- otherwise it must have exactly one parameter whose type contains `view`/`mut_view`; that is the root.
- A returned `mut_view` requires a `mut_view` root. Zero roots, several non-receiver roots, or a `mut_view`
  return from a `view` root are rejected with `AX_TYPE_STORED_VIEW_ESCAPE` (span: return type).
Callee: every returned view must be derived (field/element projection, reborrow, call of another
root-returning function on it) from the root; a view of a local or by-value parameter is rejected with
`AX_CAP_OUTLIVES_OWNER` (REQ-OWN-125, REQ-OWN-220). `unsafe` code may build a returned view from a raw
pointer (`*p` reborrow); that is the author's obligation (AXS-CAP-008).
Caller: the returned value is a reborrow of the root argument's capability: the root argument's owner
holds a read (`view`) or exclusive (`mut_view`) capability for the whole live range of the returned value,
with the existing conflict/outlives diagnostics (`AX_CAP_CONFLICT_MUT`, `AX_CAP_CONFLICT_READ`,
`AX_CAP_OUTLIVES_OWNER`). Because the root is a function of the signature only, no extra cross-module
metadata is needed; the SPEC-24 provenance mask is the root index. `Str` and slice returns keep their current
behaviour (out of scope of this ADR). Implemented by T514d.

**D2 (AXS-FRE-012 item 3).** Option (b). When the binary defines a `@global_allocator static A: G`, the
compiler lowers every reachable call of `std.core.host.heap_alloc(size, align)` to
`G.alloc(view(A), Layout { size, align })`, `heap_free(p, size, align)` to `G.dealloc(view(A), p, Layout {..})`
(null `p` is not passed), and `heap_realloc(p, old, new, align)` to alloc + copy `min(old, new)` bytes +
dealloc (null result leaves `p` untouched and returns null). The rewrite happens before the runtime-capability
closure, so such a binary has no `HeapAlloc` host dependency and `--profile freestanding|kernel` admit heap
use (AXS-FRE-022 already allows `heap_alloc` with a `@global_allocator`). Interp and native agree. Without
`@global_allocator` nothing changes. `Box`/`Vec`/`String` are not edited (option (a) stays possible later via
`std.alloc.AllocBox`/`VecIn`). Implemented by T514b.

**D3 (AXS-FRE-011 item 3).** Option (b), for images with a user `@panic_handler` (freestanding/kernel):
each panic site (explicit `panic(msg)`, `assert`, and compiler-inserted checks) passes a pointer to a
`PanicInfo { message, file, line, col }`: constant fields go to `.rdata` (ADR-0004); a non-constant
message is stored in a stack slot. `file` is the source path as given to the compiler with `/` separators,
`line`/`col` are 1-based of the panic expression. Compiler-inserted checks use fixed messages (e.g.
`attempt to add with overflow`, `index out of bounds`, `division by zero`). The thunk passes the pointer as the
`view<PanicInfo>` argument; `fn() -> never` handlers ignore it. Hosted images keep `axiom_panic(ptr, len)`
and the T538 hook slot. No heap use (REQ-RT-018). Implemented by T514c.

**D4 (AXS-FRE-021).** The `trace_poll` failure is a compiler reachability defect: an item not reachable
from the roots must not be emitted, so it can never produce an undefined import. The fix lives in
`compiler/` (driver emission set / link GC), never by editing `std.future`. Implemented by T514a
(priority 20: it breaks every freestanding program with a Drop type owned by a std generic).

**D5 (AXS-FRE-005).** `AX_CAP_DMA_ACTIVE_CONFLICT` is emitted instead of `AX_MOVE_USE_AFTER_MOVE` when the
moved-from place has type `std.core.dma.DmaBuffer<T>` and it was moved into a value of type
`std.core.dma.DmaTransfer<T>` (matched by canonical path, as T512 matches `PanicInfo`). Implemented by T514d.
`std.mem` re-exports `DmaBuffer`/`DmaTransfer` and `DmaBuffer.as_mut_view` is added by T514e.

## Consequences

- New tasks: T514a (reachability fix, P13, priority 20), T514b (D2), T514c (D3), T514d (D1 + D5 +
  `fn(mut_view<T>)` verify), T514e (std layering: `std.mem` re-exports, `as_mut_view`, `std.core.atomic`
  alias, move host-heap modules out of `std.core`). T515 depends on all five.
- Specs updated: SPEC-11 AXS-CAP-010; SPEC-52 AXS-FRE-011 item 3, AXS-FRE-012 item 3, AXS-FRE-050
  (`AX_CAP_DMA_ACTIVE_CONFLICT` owner T514d).
- Tests that pin `AX_TYPE_STORED_VIEW_ESCAPE` on a return type with a valid root must be updated by T514d
  (expected-output change, recorded in its report).
- REQ-OWNER-011 ("an OS-free core layer with `@global_allocator` and `@panic_handler` hooks") is now
  complete only when T514a–T514e are done; T514 keeps its `covers:` entry, the new tasks add theirs.

## Revisit

Yes, D1: the single-root elision cannot express "returns a view into one of two inputs"; if a real need
appears (e.g. `max_by_view(a, b)`), the options are an explicit `@returns_from(param)` attribute or a
provenance set. Chosen now because it is the simplest rule that keeps the frozen model and needs no syntax.

## Sources

SPEC-11 AXS-CAP-006..009; SPEC-52 AXS-FRE-005, -011, -012, -021, -022, -050, -051 Example 2; SPEC-51 §188;
SPEC-53 §153; SPEC-24 §136; `spec/diagnostics.md` `AX_TYPE_STORED_VIEW_ESCAPE`; ADR-0004; ADR-0014;
ADR-0057; REQ-OWN-125, REQ-OWN-220, REQ-RT-018, REQ-OWNER-011; `0143 §28–41`; `tasks/0359 ARUNTIME-37..47`;
`0246 §20`; `tasks/0380 §79`; T514 report and QA file.
