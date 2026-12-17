# ADR-0062 — `if comptime (cond)` surface syntax and the T553 follow-ups

Status: accepted (2026-12-17, architect, follow-ups of T553). Class: TYPE C for the grammar addition (new surface
form; affected specs and tests listed below), TYPE B for the rest. Revisit: no.

## Tóm tắt

T553 (partial evaluation, specialisation, cache) đã được chấp nhận nhưng để lại 5 việc: (1) bộ nhớ đệm comptime
(`compiler.driver.ctm_cache`) mới chỉ là thư viện, chưa nối vào bộ đánh giá hằng `interp_opt/session.ax`, nên
REQ-CTM-041 chưa có hiệu lực trong sản phẩm; (2) cú pháp `if comptime (cond)` mà SPEC-60 AXS-CTM-020/021 dùng làm ví
dụ chuẩn bị parser từ chối (`AX_PARSE_EXPECTED_TOKEN`); (3) `@inline(never)` không ngăn chuyên biệt hoá; (4) hai
module mới (`specialize.ax`, `ctm_cache.ax`) chưa nằm trong danh sách module của bundle selfhost; (5) vài tối ưu nhỏ
(chuỗi hằng `local = copy const_local`, dọn các khối `unreachable`).
Quyết định: thêm `[ "comptime" ]` vào `IfExpr` (SPEC-02 AXS-GRM-063a): điều kiện bắt buộc tính được lúc biên dịch,
chỉ nhánh được chọn đi vào MIR; `comptime` ngay sau `if` là dấu hiệu trừ khi token kế tiếp là `{` (giữ nghĩa cũ
`if comptime { … }`). Việc này chia thành T580 (parser/AST/HIR) và T581 (kiểm tra hằng + cắt nhánh). Bộ nhớ đệm nối vào
sản phẩm ở T578 (kèm thêm `ctm_cache` vào danh sách bundle, vì module được nạp bởi `session.ax`). T579 gom: bộ chuyên
biệt hoá dùng `specialize.ax` (để module nằm trong closure sản phẩm và bundle), tôn trọng `@inline(never)` qua thuộc
tính HIR (bộ inliner T613 đã đọc sẵn), theo chuỗi hằng, dọn khối chết. Không cần task riêng cho "bundle list": danh sách
module nằm trong các file `gen_*.py` (đầu vào của generator, không phải bundle sinh ra) nên task nào đưa module vào
closure sản phẩm thì ghi file `gen_*.py` đó vào `paths:`.

## Context

- SPEC-60 AXS-CTM-021 example: `if comptime (MODE == 0u32) { 0 } else { x * (MODE as i32) }`. SPEC-02 had no such
  production, so T553 tested with a plain `if` on a comptime parameter (same folding, no surface guarantee).
- A plain `if` over constants is only an opportunistic optimisation (AXS-CTM-020 item 1); `if comptime` is the
  programmer-visible guarantee: if the condition cannot be evaluated at compile time compilation fails (AXS-CTM-012).
- `comptime` already introduces `comptime fn` and `comptime { … }` (AXS-GRM-074), so `if comptime` must not change
  those parses.
- T553 delivered `compiler.driver.ctm_cache` (key, codec, cache, image) and `compiler.types.specialize` (key, table,
  budgets) as libraries validated by a live-engine probe; production specialisation is inline-based in
  `compiler/opt/mod.ax` + `compiler/driver/pipeline.ax`, and the cache is not consulted by `session.ax`.
- The selfhost bundle module lists are explicit in `tests/selfhost/*/gen_*.py` (generator inputs, editable by a task that
  names them in `paths:`); a module only needs to be listed when a bundled module imports it.

## Options

Syntax (item 2):
1. Add `[ "comptime" ]` to `IfExpr` (chosen). Cheap in the parser (one token of lookahead), matches SPEC-60 text.
2. Spell it as an attribute or intrinsic (`if const_eval(cond)`). Rejected: contradicts SPEC-60 and the example corpus.
3. Leave it out and rely on the optimiser. Rejected: loses the mandatory-guarantee semantics of AXS-CTM-020 item 1.

Cache (item 1): (a) new task hooking `session.ax` (chosen); (b) fold into T555 (a QA suite task, wrong owner);
(c) declare library-only sufficient (rejected: REQ-CTM-041 asks for observable equivalence of cached production
evaluations).

`@inline(never)` (item 3): carry an attribute field through HIR/MIR (rejected: wide change, no consumer) vs read the
fn item's `HirAttr` list where the specialiser decides (chosen; the inliner `compiler/opt/inline` already does).

Bundle lists (item 4): harness task (rejected: the lists are generator inputs, not generated bundles) vs the task that
makes a module reachable from the product edits the list (chosen).

## Decision

D1. SPEC-02: `IfExpr = "if" , [ "comptime" ] , Cond , Block , [ "else" , ( IfExpr | Block ) ]` and rule AXS-GRM-063a
(`comptime` directly after `if` is the marker unless followed by `{`; `if comptime let` is a parse error). Semantics
(T581): the condition is type-checked as `bool`, evaluated with the const evaluator (SPEC-60 AXS-CTM-012 rules,
`comptime` parameters of the specialised instance are known values); a condition that is not compile-time evaluable is
rejected with `AX_CTM_NON_CONST_CAPTURE` (runtime local or parameter) or `AX_CTM_RUNTIME_CALL_FORBIDDEN` (runtime
call); the untaken block is not lowered to MIR (it is still parsed, resolved and type-checked once in the generic
body, so errors in it are reported). Runtime checks on the taken block are untouched.
D1a (2026-12-17, T580 QA N2). No special newline rule: `comptime` after `if` is handled exactly like the `if` header, which is not a continuation point (AXS-GRM-012). A line break between `comptime` and the condition is therefore accepted wherever it is accepted between `if` and its condition (the condition is the next token; `if comptime` + newline + `{ .. } { .. }` stays the block-condition form, `if comptime` + newline + `x { .. }` is the marker form). The earlier T580 task note ("line break allowed only inside parentheses") is dropped as intentional non-enforcement; the formatter (T582) never emits a break there.
D2. T580 = parser/AST/HIR flag + tests with the plain-`if` behaviour; T581 = enforcement, branch elision, diagnostics,
conformance of `CTM-T07` through the surface form. T581 depends on T580.
D3. T578 hooks `ctm_cache_lookup`/`ctm_cache_store` into the const evaluator (`session.ax`): per-session in-memory
cache plus an optional on-disk image under a driver-chosen cache directory; a miss or damaged entry recomputes, so
output is byte-identical with and without the cache; the cache statistics are observable for tests. `ctm_cache.ax`
joins the bundle module lists of the generators whose closure now includes `session.ax`.
D4. T579 = `compiler/opt` PE uses `compiler.types.specialize` (`SpecTable` budgets and keys), honours `@inline(never)`
(never specialise such a callee; log `kept attr`), follows `local = copy const_local` chains, compacts blocks left
unreachable by folding, and adds `specialize.ax` to the bundle module lists.
D5. Gate: T314 (P14) depends on T578, T579, T580, T581 (REQ-CTM-041 and AXS-CTM-020/021 are exit criteria of E14.1).
T555 (E14.1 conformance suite) depends on them too and certifies them. No task for "constant closure environments only
via argument operands": it is a missed optimisation allowed by AXS-CTM-021 ("may further specialise").

## Consequences

- Affected specs: SPEC-02 (grammar, AXS-GRM-063a), SPEC-60 (examples now valid), SPEC-101 formatter (must print
  `if comptime`; its task adds the case).
- Affected tests: `tests/parse` (new `if_comptime`), `tests/ui/comptime` (negative), `tests/run/specialize` (surface form),
  `tests/run/comptime_cache`, `tests/mir/specialize`.
- Follow-up tasks: T578, T579, T580, T581; board edits to T314 and T555.
- Self-host: the `compiler/syntax` parser change must keep the fixed-point build (the parser source itself must not use
  the new form before the seed compiler accepts it).

## Sources
SPEC-60 AXS-CTM-012/020/021/022; SPEC-02 AXS-GRM-063, AXS-GRM-074; SPEC-04 AXS-EXT-091 (`@inline`); T553 report and QA
report (`_workspaces/reports/T553-report.md`, `T553-qa.md`); ADR-0054 D2 (bundles are build products); T613 (inliner
attribute handling).
