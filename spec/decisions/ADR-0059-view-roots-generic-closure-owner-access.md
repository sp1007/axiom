# ADR-0059 — Returned-view roots for generic instances, function values and closures; owner access while a capability is live

Status: accepted (2026-12-09, architect, triage of the T514d QA follow-ups). Class: TYPE B (D1, D2 close
soundness gaps of AXS-CAP-010 without new admissible programs at the definition site) and TYPE B (D3 states
an existing AXS-CAP-002/003/004 obligation precisely). Revisit: yes (D1 multi-root conservatism, see "Revisit").

## Tóm tắt

QA của T514d tìm ra ba lỗ hổng an toàn có sẵn từ trước (không phải lỗi do T514d) trong phân tích view:
(1) hàm generic như `pick<T>(a: T, b: T) -> T` gọi với hai view thì view trả về sống lâu hơn owner, vì quy tắc
một-gốc (AXS-CAP-010) chỉ đọc chữ ký khai báo, mà chữ ký generic không có view;
(2) closure trả về view không giữ khoản mượn của đối số ở chỗ gọi;
(3) đọc/ghi trực tiếp owner trong khi một `mut_view` vào nó còn sống không bị phát hiện (chỉ `&`/`&mut` được kiểm).
Quyết định: (D1) ở chỗ gọi, nếu kiểu trả về *khai báo* không chứa view nhưng kiểu trả về *sau khi thay kiểu*
(instance) có view, hoặc callee là giá trị hàm/closure không có khai báo một-gốc, thì **mọi** đối số có kiểu chứa
view đều là gốc (đa gốc, bảo thủ, đúng đắn theo tính tham số hoá); hàm có tên, không generic vẫn dùng gốc khai báo.
Bỏ heuristic "tham số 1 là receiver" cho kiểu hàm. (D2) closure: không áp quy tắc một-gốc ở định nghĩa; trong thân
closure mọi tham số view và view bị bắt là gốc; ở chỗ gọi dùng D1, và giá trị closure là thêm một gốc nếu môi trường
của nó chứa view. (D3) đọc trực tiếp owner (đọc place, copy, so sánh, truyền theo giá trị) là truy cập READ; gán /
gán phức hợp / ghi qua projection là truy cập WRITE; chúng xung đột theo ma trận AXS-CAP-003 với capability đang
sống chồng vùng (READ khi `mut_view` sống → `AX_CAP_CONFLICT_READ`; WRITE khi `view`/`mut_view` sống →
`AX_CAP_CONFLICT_MUT`), vùng rời nhau (trường khác) được phép. Thêm luật AXS-CAP-011 vào SPEC-11.
Mỗi điểm có task riêng: T514f (D1), T514g (D2), T514h (D3); T514i thêm mục `--explain` cho mã 324.

## Context

T514d (accepted c8ca9a70) implemented AXS-CAP-010 (ADR-0058 D1). Its QA gate
(`_workspaces/reports/T514d-qa.md` §Follow-ups) reproduced three soundness gaps on a compiler built from HEAD:

1. `fn pick<T>(a: T, b: T) -> T { b }` with `keep = pick(view(x), view(y))` inside a block where `y` dies:
   accepted, dangles at run time. The generic definition has no view in its signature, so the definition-site
   rule never applies; at the caller `own_fn_returned_view_root` (`compiler/own/init.ax`) sees the instance type
   `(view<u32>, view<u32>) -> view<u32>` and picks parameter 1 by the "first direct view parameter is the
   receiver" heuristic, so the borrow of `y` is never extended.
2. `let f = |b: mut_view<u32>| -> mut_view<u32> { b }; let m = f(mut_view(x)); let r = view(x); *m = 2u32`:
   accepted. A closure call is not a `TY_FN` call, so no root is marked.
3. `let m = mut_view(a); a = 9u32; *m = 7u32`: accepted. Only `MIR_RVALUE_REF` (`&`/`&mut`, i.e. `view(..)` /
   `mut_view(..)`) is checked against active capabilities in `compiler/own/cap.ax`; plain reads and writes of the
   owner place are not. This contradicts AXS-CAP-002 (exclusive `mut_view`), AXS-CAP-003 and REQ-CAP-034/035.

## Options

D1 (generic instances and function values):
- (a) Apply AXS-CAP-010 to the instance signature and reject the call when the instance has several view
  parameters. Rejects legitimate generic code (`max(view(a), view(b))` with both owners alive) and makes a
  generic function's usability depend on its instantiation — a post-monomorphization error, against the
  "errors at the definition or at the call, from signatures" design.
- (b) Multi-root at the call site: the returned value borrows *every* argument whose instantiated type contains a
  view. Sound by parametricity (a generic body cannot manufacture a `view` of its own local with a type-parameter
  type; it can only return values derived from its arguments, statics, or calls whose results are themselves
  rooted), keeps every currently valid program valid, needs no new syntax.
- (c) Lifetime annotations. Rejected in ADR-0058 (no lifetime syntax in v1).

D2 (closures): (a) apply the single-root rule to closure signatures; (b) treat closures like function values
(D1 multi-root) plus captures. (b) chosen: closures are anonymous and local, there is no API surface to keep
readable, and (a) would reject the natural `|a, b| if c { a } else { b }`.

D3 (owner access): (a) report only writes; (b) treat direct reads and writes as READ/WRITE accesses under the
existing conflict matrix. (b) chosen: it is what AXS-CAP-002/003 already say; (a) leaves the read-while-mutated
aliasing hole that `mut_view` exclusivity exists to close.

## Decision

**D1 — Call-site roots (amends AXS-CAP-010).** For each call whose result type (after substitution) contains a
`view`/`mut_view`, the *root set* is:
1. callee is a resolved fn item (free fn, method, trait method via static dispatch) whose **declared** return type
   contains a view: the single declared root of AXS-CAP-010 (checked at the definition), mapped to the argument;
2. callee is a resolved fn item whose declared return type contains **no** view but whose instantiated return type
   does (a type parameter instantiated with a view-containing type): every argument whose instantiated type
   contains a view;
3. callee is a function value (`fn(..) -> ..` pointer type, `dyn` call, or a closure, D2): if exactly one
   parameter type contains a view, that argument; otherwise every argument whose type contains a view. The
   "first direct view parameter is a receiver" heuristic of `own_fn_returned_view_root` is removed.
The returned value is a reborrow of **each** root: each root owner holds a read capability (root argument of
`view` kind) or an exclusive capability (root of `mut_view` kind) for the returned value's whole live range, and
the returned value must not outlive any root owner (`AX_CAP_CONFLICT_MUT` / `AX_CAP_CONFLICT_READ` /
`AX_CAP_OUTLIVES_OWNER`, unchanged codes). Generic definitions themselves are still checked by the callee-side
provenance pass with every view-typed parameter as ROOT.

**D2 — Closures.** A closure is exempt from the definition-site single-root rule. In its body every parameter whose
type contains a view and every captured view/`mut_view` is ROOT; a view of a closure local or of a by-value
parameter stored into the result is `AX_CAP_OUTLIVES_OWNER` (as today). At the call site D1 rule 3 applies; in
addition, when the closure's captured environment contains a view/`mut_view` (or captures a place by view), the
closure value itself is one more root (its captured owners stay borrowed while the result lives).

**D3 — Owner access while a capability is live (new AXS-CAP-011).** A direct use of an owner place (or a
projection of it) is an access of that region: reading it (load, copy, by-value pass of a `Copy` value,
comparison, `match` scrutinee read) is READ; assignment, compound assignment, or a write through a field/index
projection is WRITE. While a capability on an overlapping region is live (AXS-CAP-009 live range: until its last
use, including returned views per AXS-CAP-010/D1):
- READ while a `mut_view` is live → `AX_CAP_CONFLICT_READ`;
- WRITE while a `view` or `mut_view` is live → `AX_CAP_CONFLICT_MUT`;
- READ while only `view`s are live → allowed.
Regions are compared as in AXS-CAP-003 (disjoint fields allowed; unknown overlap, e.g. dynamic indices, conflicts).
Moves and drops keep `AX_CAP_OUTLIVES_OWNER` (AXS-CAP-004). Accesses performed *through* the capability itself
(`*m = 7u32`) are not owner accesses. Raw-pointer access (AXS-CAP-008) and `unsafe` reads through raw pointers are
not owner accesses either.

## Consequences

- SPEC-11: AXS-CAP-010 gains the call-site root-set text (D1, D2); new AXS-CAP-011 (D3); test-matrix rows.
- `spec/diagnostics.md`: `AX_CAP_CONFLICT_MUT` / `AX_CAP_CONFLICT_READ` descriptions mention direct owner access.
- Tasks: T514f (D1, axiom-semantics, opus), T514g (D2, depends T514f, axiom-semantics, opus), T514h (D3,
  axiom-semantics, opus), T514i (`--explain` entry for `AX_CAP_DMA_ACTIVE_CONFLICT`, explain count 39 → 40,
  axiom-frontend, sonnet). T515 depends on all four.
- D3 may reject existing Axiom sources under `compiler/` or `std/` that read/write an owner while a `mut_view` into
  it is still used. T514h reports every such site as a blocker (exact file:line); the architect files fix tasks.
  Programs that become errors are unsound today (they observe or clobber memory under an exclusive capability).
- D1 is conservative: a generic call with several view arguments keeps all of their owners borrowed. This rejects
  some programs a lifetime system would accept (e.g. `first<T>(a: T, b: T) -> T { a }` keeps `b`'s owner borrowed).

## Revisit

Yes. D1's multi-root rule is deliberately conservative. If real code (std iterators, compiler ports) hits it often,
refine it — for example, restrict roots to arguments whose declared parameter type mentions a type parameter that
occurs in the declared return type — by a new ADR; the refinement only accepts more programs.

## Sources

`_workspaces/reports/T514d-qa.md` §Follow-ups 1–4; `_workspaces/reports/T514d-report.md`; SPEC-11 AXS-CAP-002..004,
AXS-CAP-009, AXS-CAP-010; ADR-0058 D1; ADR-0036; 0124 §49–§53 (REQ-CAP-031..035); tasks/0486 (REQ-CAP-145/146).
