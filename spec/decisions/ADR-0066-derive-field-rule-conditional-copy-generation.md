# ADR-0066 — Derive field rule per type class, conditional `Copy` of generic instances, and how derived bodies are generated

Status: accepted (2026-12-22, architect; owner-delegated decision). D1, D3, D4: Type B (architecture clarification).
D2: Type C (semantic change: some programs accepted today are rejected).
Revisit: yes — D1 rows `Str`, raw pointer and `view<T>` (may be widened later without breaking programs), and D2 (breaks
generic code that relied on `W<T>` being `Copy` for every `T`).

## Tóm tắt

T558 bị QA từ chối 3 lần. ADR này chốt các điểm còn mở:
- **D1 — Kiểm tra trường khi `@derive`:** SPEC-61 có thêm một bảng cố định: với mỗi trait (`Copy`, `Clone`, `PartialEq`,
  `Eq`, `Ord`, `Hash`) và mỗi loại kiểu, trường loại đó có hợp lệ hay không. Ví dụ `f32`/`f64` được `PartialEq` nhưng không
  được `Eq`/`Ord`/`Hash`; `i128`/`u128` được tất cả. Không chỉ hỏi trait solver, vì std còn thiếu impl cho số thực,
  `i128`, `Str`; solver chỉ được dùng để *chấp nhận thêm* khi người dùng tự viết `impl`.
- **D2 — `@derive(Copy)` trên kiểu generic là có điều kiện:** `W<T>` chỉ là `Copy` khi mọi trường lưu theo giá trị đều `Copy`.
  Hiện nay `W<NonCopy>` bị coi là `Copy`, một giá trị bị drop hai lần trong mã an toàn. Lỗi này có trước T558, sửa ở task riêng
  T558a, chạy ngay sau T558.
- **D3 — Sinh thân hàm derive:** thay cách ghép chuỗi nguồn trong `parse.ax` bằng dựng khai báo có cấu trúc, đúng cho enum,
  tuple struct và generic (T558b). Hiện `E.A == E.B` với `@derive(PartialEq)` trả về `true`, tức sai âm thầm.
- **D4 — Chia việc:** T558 giữ phần kiểm tra và truy vết nguồn gốc. Phần "thay hook cứng" của T558 **chưa làm** và chuyển
  sang T558b cùng các yêu cầu liên quan, không bị bỏ.

## Context

`_workspaces/reports/T558-qa.md` round 2:
- F1: `dc_type_satisfies_trait` accepts every scalar, `Str`, pointer, function and view for every trait except `Copy`, so
  `@derive(Eq)` over `f64` passes although SPEC-41 AXS-FLT-005 says floats implement neither `Eq` nor `Ord`.
- F2: `type_is_copy` (`compiler/types/types.ax`) returns `true` as soon as the definition carries `@derive(Copy)`, without
  looking at the instance. Identical at HEAD.
- Follow-up: `expand_derives` in `compiler/syntax/parse.ax` formats impl source text and re-parses it. Enums and tuple
  structs get field-less bodies: equality is always `true`, and `Clone` on an enum does not compile. AXS-RFL-020 §1 rules out
  textual generation. No open task had the file in its `paths:`.
- std facts: `std/core/cmp.ax` and `hash.ax` have impls for 8- to 64-bit integers, `bool`, `char` and tuples of 2-4. They have
  none for floats, `i128`/`u128`, `Str`, `()`, arrays or pointers, no `Clone` for any scalar, and no `PartialOrd` or `Default`.

## Options

### D1 — which field types satisfy a derived trait
1. Ask the trait solver for everything. Rejected: rejects valid types because std impls are missing, and depends on which
   traits a program imports (`derive_ok.ax` declares its own `Eq`).
2. Accept everything that is not a struct or enum (today). Rejected: violates AXS-FLT-005.
3. **A fixed table per trait and type class, widened by an explicit impl the solver finds (chosen).**

### D2 — where to fix the generic `Copy` hole
1. Inside T558. Rejected: it changes ownership results in every phase and std, needs its own std audit, and T558 has one gate
   cycle left. A regression there would park 40 finished files.
2. **Separate task directly after T558, with the QA repro kept as `xfail:` (chosen; ADR-0046 D1 applies: pre-existing at HEAD,
   `compiler/types/types.ax` is not edited by T558).** Priority 11, only T558 before it.
3. Reject `@derive(Copy)` on generics. Rejected: std uses it (`Range<T>`, `Vec2<T>`, `CasResult<T>`, tensor views).

### D3 — how derived bodies are produced
1. Repair the text generator, replace it later. Rejected: does the work twice and keeps what AXS-RFL-020 forbids.
2. Give the bodies to T559 (std, reflection-driven). Rejected: T559 needs `std.reflect` first and owns no compiler file, so
   wrong equality would stay until then.
3. **One compiler task replaces the text generator by structural declaration building and delivers correct bodies for
   `Copy`, `Clone`, `PartialEq`, `Eq`, `Ord`, `Hash` (chosen).** T559 adds `Debug`, `Default`, `Serialize`, `Deserialize` on it.

## Decision

### D1 — field rule (SPEC-61 AXS-RFL-021 §3)

| Resolved member type | `Copy` | `Clone` | `PartialEq` | `Eq` | `Ord` | `Hash` |
|---|---|---|---|---|---|---|
| integers (`i8`-`i128`, `u8`-`u128`, `isize`, `usize`), `bool`, `char`, `()`, `never` | yes | yes | yes | yes | yes | yes |
| `f16`, `f32`, `f64` | yes | yes | yes | no | no | no |
| `Str` | yes (a) | yes | yes | yes | yes | yes |
| raw pointers `*const T`, `*mut T` | yes | yes | yes (address) | yes | no | no |
| function pointers | yes | yes | no | no | no | no |
| `view<T>`, `view<[T]>` | yes | yes | no | no | no | no |
| `mut_view<T>`, closures, coroutines | no | no | no | no | no | no |
| `Vector<T, N>`, `Mask<N>` (as SPEC-42 AXS-SIMD-003) | yes | yes | yes | integer lanes and masks | no | integer lanes and masks |
| `[N]T`, tuples | every element | every element | every element | every element | every element | every element |
| struct, enum | derived or manual impl, see 2 | same | same | same | same | same |
| type parameter, error type, inference variable | accepted (checked at the instance, or already reported) | same | same | same | same | same |

1. Where the table says no, for any trait except `Copy`, the field is still accepted when the trait solver finds an explicit
   impl for that type (the trait path is that of the generated impl). `Copy` is structural and never uses this rule.
2. A struct or enum that derives the trait satisfies it when it has no type arguments. A generic instance satisfies it when
   its **resolved members** do; the type arguments are not checked separately (`Handle<T> { raw: *const T }` is `Copy` for any
   `T`). A manual impl counts including its bounds.
3. The walk checks each distinct type at most once per derive argument (a set of types already checked or in progress, not
   only the current path), so its cost is linear in the number of distinct types. There is no depth limit that silently accepts.
4. (a) `Str` as a value stays move-only (SPEC-10 AXS-OWN-003), but is allowed as a member of a `@derive(Copy)` type: it is a
   pointer and a length without `Drop`, and existing programs rely on it.
5. The table states which fields a derive accepts, not which impls std has. T559a adds the missing std impls, so that generic
   bounds agree with it for scalars and `Str`.

### D2 — conditional `Copy` (SPEC-10 AXS-OWN-003)
An instance of a generic `@derive(Copy)` type is `Copy` if and only if every member it stores by value is `Copy` after
substitution; `Str` members count as `Copy` (D1 note a). Non-generic `@derive(Copy)` types do not change. Inside a generic body
`W<T>` is `Copy` only when a bound `T: Copy` is in scope (or `T` is not stored by value). Task T558a.

### D3 — generation (SPEC-61 AXS-RFL-020 §1)
Derived impls are built as declaration nodes from the parsed definition, before name resolution, and then follow the normal
pipeline. No source text is formatted or re-parsed. Bodies cover named structs, tuple structs, unit and payload enums and
generic definitions (header `impl<T: Trait> Trait for W<T>`). Enum equality compares the variant first; enum order is
declaration order, then payload left to right; `Hash` feeds the variant index before the payload. Task T558b.
The frozen axiom0 keeps the field-less bodies, so `compiler/` and `std/` sources that axiom0 compiles must not derive
`PartialEq`, `Ord`, `Hash` or `Clone` on an enum or tuple struct (none does today).

### D4 — task split
T558 keeps provenance, conflict, cycle and field-bound checks. T558a: D2. T558b: D3 (T558's former Scope bullet 1). T558c:
retire `dc_is_bootstrap_copy_pod`. T559a: std impls. T559: std.reflect and the remaining derives.

## Consequences
- Specs: SPEC-61 AXS-RFL-020/021/024, SPEC-10 AXS-OWN-003, INV-RFL-002.
- Requirements: REQ-CORE-643..650, 653..659, 2145, 2146 move from T558 to T558b; REQ-CORE-2177 is shared by T558 and T558a;
  REQ-CORE-2147..2149 (properties of reflection) are recorded on T557, which delivered them.
- Tests: `tests/ui/derive/qa_copy_generic_instance_move_err.ax` carries `xfail: T558a` until T558a;
  `enum_payload_all_traits_err.ax` keeps its extra `AX_TYPE_RETURN` until T558b.
- Programs that copy a generic instance holding a non-Copy value get `AX_MOVE_USE_AFTER_MOVE`. That is the intended break.
- T314 depends on T558a, T558b, T558c and T559a.

## Sources
SPEC-61 AXS-RFL-020..024; SPEC-41 AXS-FLT-005; SPEC-42 AXS-SIMD-003; SPEC-10 AXS-OWN-003; ADR-0044 §3; ADR-0046 D1;
tasks/0343 AMETA-40..60; tasks/0509 COMPTIME-31..34, 58..67; `T558-qa.md`, `T558-report.md`.
