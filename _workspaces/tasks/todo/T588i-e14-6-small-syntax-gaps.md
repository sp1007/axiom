---
id: T588i
title: E14.6 — Small gaps of the grammar
phase: P14-comptime-2-0-reflection-genera
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T588d]
priority: 24
status: todo
attempts: 0
paths: [spec/decisions, spec/INDEX.md, _workspaces/tasks/todo]
locks: [spec/SPEC-02-grammar.md, spec/SPEC-03-core-semantics.md, spec/ROADMAP.md]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-03-core-semantics.md, spec/SPEC-10-ownership.md]
covers: [REQ-OWNER-014]
---
# T588i — E14.6 — Small gaps of the grammar

## Goal
Found by `_workspaces/reports/ergonomics/run.py` on `main` `2830f5da`: 82 everyday snippets, 29 accepted. This task is for the rows `method_self_short`, `block_then_stmt`, `oneline_fns`, `enum_short`, `struct_update`, `unused_var_hex`, `static_infer`, `type_infer_empty_arr`, `closure_ret_impl`, `for_rev`, `for_enumerate`, `iter_chain`, `auto_view`, `plain_copy`, `use_after_pass`, `widen`, `float_int_lit`, `default_arg`, `named_arg`, `field_default`, `defer`.
A row is a wish, not a rule: where the snippet only has a wrong name or path, say so and correct the snippet.

## Scope
- One ADR, one short decision for each row: accept, or refuse with the message that says what to write. Judge by REQ-OWNER-014: accept what has one meaning only; refuse what hides a cost or an error.
- Starting point of the reviewer: accept `self`/`view self` without a type, no `;` after a block, `.Red` where the type is known, `..p`, `const N = 3`, `i32` to `i64` and other conversions that lose nothing, `let a: f32 = 1`, lending to a `view<T>` parameter without `view(...)` (a `mut_view` stays visible at the call), a struct of only `Copy` fields being copied without an attribute (T594 and T599x belong to this), default values of fields and parameters, named arguments. `defer` probably not: `Drop` does it.
- SPEC-03 AXS-SEM-022 (no implicit conversions) and SPEC-02 (named and default arguments out of v1) say otherwise today: change them openly or keep them with a reason.
- Open the implementation tasks, cheapest and most used first. No compiler code here.

## Acceptance
- [ ] ADR with `## Tóm tắt` and a table of all rows; implementation tasks on the board pass `taskctl lint`.
- [ ] The rows above are accepted by `run.py` with the right result, or the report gives the reason for each that is not. No row accepted before is refused.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; sources that axiom0 compiles keep the old spelling; report `_workspaces/reports/T588i-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created from the review of everyday code, at the request of the owner
