# ADR-0069 — Method lookup: inherent methods first, then traits the module can name, then all others

Status: accepted (2026-12-25, architect; owner-delegated decision). Type C: it adds SPEC-03 AXS-SEM-048 and changes the last sentence of
SPEC-61 AXS-RFL-021 rule 5. Every program that compiles today keeps its meaning; only programs that are refused today change.
Revisit: yes, when packages exist (P20): a dependency must not make a call of its user ambiguous.

## Tóm tắt

Vấn đề: một chương trình có trait riêng với hàm `clone` cho `i32` đang chạy đúng, nhưng chỉ cần nạp `std.core.cmp` (kể cả nạp gián tiếp
qua một thư viện khác) là lời gọi `a.clone()` bị báo "không rõ gọi hàm nào". Người viết không hề nhắc tới trait của std.

Quyết định: khi gặp `x.m(..)`, compiler tìm theo thứ tự và dừng ở bậc đầu tiên có kết quả:
1. hàm viết trực tiếp cho kiểu đó (`impl Kiểu`);
2. trait mà module đang viết đã khai báo hoặc `use`, hoặc có trong ràng buộc của hàm;
3. mọi trait khác đã được nạp.

- Người dùng **không phải học thêm gì**: không bắt buộc `use` trait mới gọi được hàm (khác Rust). Bậc 3 giữ cho mọi cách viết đang chạy tiếp tục chạy.
- Chỉ báo lỗi khi hai trait cùng một bậc đều có hàm đó; thông báo ghi sẵn câu cần viết: `Mine.clone(a)`.
- Kèm theo: hai `impl` của cùng một trait cho `W<i32>` và `W<R>` không còn bị coi là mơ hồ khi kiểu của đối tượng đã rõ.

Người thực hiện: task T599e.

## Context

`find_method_in_scope` (`compiler/traits/solver.ax`) counts every impl of every loaded module. Which modules are loaded depends on the
imports of the imports, so an unrelated change in std can break a correct call. T559a added the impls that SPEC-61 requires (`Clone` for the
primitives, `Eq` / `Ord` / `Hash` for `Str`, `i128`, `()`), and this made the case common.

An inherent method next to a trait method of the same name is ambiguous today too. The corpus says the opposite many times: inherent methods come first
(REQ-RES-045, REQ-RES-046, REQ-RES-053, REQ-CORE-157..159, REQ-CORE-172), and the result does not depend on the order of imports or packages (REQ-RES-054, REQ-CORE-096).

## Options

| Option | What the user has to know | Judgement |
|---|---|---|
| A. As today: all loaded impls, one tier | nothing, but calls break at a distance | rejected: it is the defect |
| B. Rust's rule: only imported traits | an import for each trait whose method is called, `Clone` included | rejected: a rule to remember (REQ-OWNER-014) |
| C. Tiers: inherent, visible, others | nothing | chosen |
| D. The program's own traits before std | nothing | rejected: the same problem returns between two packages |

## Decision

**D1.** `x.m(..)` with receiver type `R` (after removing views) looks at these tiers and takes the first that has a candidate:
1. inherent methods of `R`;
2. methods of traits that are **visible** at the call: declared in the module of the call, brought into it by `use` (also with an alias or through a re-export), in the prelude, or named in a bound or `where` clause of the enclosing function, impl
   or trait (supertraits of these included);
3. methods of all other traits with an impl for `R` in the program.

**D2.** More than one candidate in the deciding tier is `AX_TRAIT_AMBIGUOUS_METHOD`. The message names the traits and gives a call that works: `Mine.clone(a)`. Two impls of **one** trait are two candidates only when both match the full
receiver type with its type arguments; `W<i32>` never matches `impl Go for W<R>`. While the receiver type still has unknown parts, the call is decided when they are known; if they never are, the error asks for the type.

**D3.** Visibility is a property of names, not of order: exchanging two `use` lines changes nothing. A `use` of the module that declares a trait (`use std.core.cmp`) does not make the trait visible; tier 3 finds its methods all the same.

**D4.** Tier 2 of a default method is that of the module that declares the trait; the body of a generic function is decided where it is written, not where it is instantiated.

**D5.** Derived operations and operators do not use this lookup: they name their trait (SPEC-61 AXS-RFL-021 rule 5).

**D6.** An unknown method whose name belongs to a trait of std that is not loaded gets the help `add `use std.core.cmp.Clone``.

## Consequences

- No accepted program changes its meaning: a call that compiles today has exactly one candidate over all tiers, and the tiers find the same one.
- A call that only tier 3 decides can still become ambiguous when another module is loaded. This needs two traits that the module never names, and the message gives the replacement.
- T599e implements it in axiomc. axiom0 is frozen and keeps one tier, so sources that axiom0 compiles must not depend on the new rule.
- T558e (derived operations and operators name their trait, D5) comes first: otherwise a derived `==` on a member with an inherent `eq` would silently call the
  inherent one. T599e then changes the test "the ordinary call is still ambiguous" of T558e to "the ordinary call uses the inherent method".
- The language server ranks completions by the same tiers (SPEC-100 AXS-LSP-040 agrees already).

## Sources

`_workspaces/reports/T559a-qa.md` (finding 1), `_workspaces/HANDOFF.md`; docs/base/specs 0112 §84, 0133 §26, §29, §64, §87, 0158 §25–§30, §50; REQ-OWNER-014.
