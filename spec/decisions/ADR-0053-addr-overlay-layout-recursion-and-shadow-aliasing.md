# ADR-0053 — `@addr`/`@at` overlay layout is checked recursively; the read-only shadow may alias

Status: accepted (2026-12-03, architect; owner-delegated decision, recorded at the P11 gate T311). Type B
(architecture clarification of SPEC-50 AXS-UNS-024 rule 3 and AXS-UNS-025). Implementation: T501c (D1, spec text for
D1 and D2), T504c (D2 code comment).

## Tóm tắt
- QA của T501a (N2) phát hiện: một `struct` mặc định (không `@repr`) chỉ có **một** trường, mà trường đó là một struct
  có bố cục không xác định (`struct Outer { p: Pair }`), vẫn được chấp nhận làm kiểu của `@addr(...) static`. Câu chữ của
  SPEC-50 AXS-UNS-024 mục 3 ("struct mặc định có nhiều trường khác 0 byte") đúng theo nghĩa đen nhưng bố cục byte thật
  vẫn không xác định, nên một overlay phần cứng đặt ở địa chỉ cố định có thể đọc sai trường.
- D1: kiểm tra bố cục là **đệ quy**: kiểu `T` của một khai báo `@addr`/`@at` có bố cục xác định khi và chỉ khi chính nó
  thuộc tập được phép (vô hướng, con trỏ, con trỏ hàm, `[N]T`, struct/enum/union `@repr(C)`/`@repr(transparent)`, hoặc
  struct/tuple mặc định có ≤ 1 trường khác 0 byte) **và** mọi trường/phần tử của nó cũng có bố cục xác định. Vi phạm ở
  bất kỳ độ sâu nào → `AX_UNSAFE_INVALID_AT_LAYOUT` (chỉ ra đường dẫn trường).
- QA của T504b (N1): địa chỉ "bóng" (shadow) mà native dùng cho đối tượng `@addr` chỉ đọc là `A ^ 2^44`; một chương
  trình đặt thêm một đối tượng `@addr` đúng tại `A ^ 2^44` sẽ trùng vùng nhớ với bóng đó.
- D2: địa chỉ bóng là **chi tiết cài đặt** (implementation-defined), không bao giờ quan sát được qua
  `static_addr`/`addr_of`/`address_of`; hai đối tượng `@addr` có địa chỉ chỉ khác nhau ở bit 44 có thể trùng vùng nhớ ở
  native hosted. Ghi rõ trong SPEC-50 AXS-UNS-025 và trong chú thích `compiler/lir/builder.ax`; không đổi cơ chế.
- Revisit: không (D1 chỉ siết chặt thêm; D2 chỉ ghi nhận giới hạn sẵn có).

## Context
- `_workspaces/reports/T501a-qa.md` N2: `tc_type_has_defined_layout` (`compiler/types/typeck.ax:14493`) counts the
  sized fields of a default-representation struct and accepts it when there is at most one, without recursing into
  that field. `@addr(0x4000_0000) unsafe static mut O: Outer;` with `struct Outer { p: Pair }`, `struct Pair { a: u32,
  b: u8 }` (default repr) compiles with no diagnostic although the byte offsets of `O.p.a` and `O.p.b` are unspecified.
  Arrays already recurse; tuples and structs do not.
- SPEC-50 AXS-UNS-024 rule 3 (`ADR-0001 §3`) wants a *defined layout* so that a hardware overlay or an external
  structure at a fixed address is read at the right offsets. A wrapper does not make the inner layout defined.
- `_workspaces/reports/T504b-qa.md` N1: `lb_fixed_xlat` maps a read-only fixed address `A` to the shadow `A ^ 2^44`
  (previously `A + 2^40`, same class of aliasing). Confirmed by a scratch program: `@addr(base+0x100)` and
  `@addr((base+0x100) ^ 2^44)` read the same value. The limitation is stated only in the T504b report.

## Options
### D1 — layout check for `@addr`/`@at` types
1. Keep the literal rule (count fields of the outermost type only). Rejected: lets an undefined inner layout through a
   one-field wrapper, which defeats the purpose of the rule.
2. **Recursive rule (chosen):** every aggregate level must itself be in the allowed set, and every field/element type
   must have a defined layout. `@repr(C)` structs are included: a `@repr(C)` struct with a default-repr multi-field
   member has an unspecified inner layout as well.
3. Require `@repr(C)` everywhere (forbid default-repr single-field wrappers too). Rejected: needlessly breaks the
   accepted newtype form (`struct Reg { v: u32 }`) whose layout is trivially defined.
### D2 — shadow aliasing of read-only fixed addresses
1. Change the shadow mapping to a reserved region that no `@addr` may name. Rejected for now: needs a reserved-address
   rule in the language and a new diagnostic for a corner case no test or user program exercises.
2. **Document as implementation-defined (chosen).**

## Decision
- **D1.** SPEC-50 AXS-UNS-024 rule 3 is read recursively: `T` has a defined layout iff `T` is a primitive scalar,
  pointer, function pointer, or a `@repr(C)`/`@repr(transparent)` struct/enum/union, an array `[N]E`, or a
  default-representation struct/tuple/enum whose own shape is defined (≤ 1 non-zero-sized field / fieldless enum), **and**
  every field, variant payload and element type has a defined layout by the same rule. The diagnostic is
  `AX_UNSAFE_INVALID_AT_LAYOUT` (unchanged), its message names the offending field path (`Outer.p: Pair`).
- **D2.** The storage that hosted native code uses behind a read-only fixed address is implementation-defined. It is
  never observable through `static_addr`/`addr_of`/`address_of`/casts (AXS-UNS-025 identities hold). Two `@addr`
  objects whose addresses differ only in bit 44 may share storage in the hosted native implementation; programs must
  not rely on either outcome.

## Consequences
- T501c: recurse in `tc_type_has_defined_layout` for structs, tuples, enum payloads (repr(C) included), add positive
  (newtype wrapper of `u32`, `@repr(C)` of `@repr(C)`) and negative (`Outer { p: Pair }`, `@repr(C)` struct holding a
  default multi-field struct, tuple of such a struct) ui tests, update SPEC-50 AXS-UNS-024 rule 3 and AXS-UNS-025
  (D2 note). No existing test is expected to change; any that does is a fallout listed in the task report.
- T504c: comment at `lb_fixed_xlat` in `compiler/lir/builder.ax` cites ADR-0053 D2.
- No catalogue change; REQ-OWNER-008 / REQ-OWNER-003 coverage is unchanged.

## Sources
- `_workspaces/reports/T501a-qa.md` (N2), `_workspaces/reports/T504b-qa.md` (N1), `_workspaces/reports/T311-qa.md`.
- SPEC-50 AXS-UNS-024 rule 3, AXS-UNS-025; ADR-0001 §3; `spec/requirements/OWNER.md` REQ-OWNER-003, REQ-OWNER-008.
