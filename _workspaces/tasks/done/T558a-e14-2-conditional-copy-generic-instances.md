---
id: T558a
title: E14.2 — `@derive(Copy)` on a generic type is Copy only when the stored members are (double drop in safe code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558, T528a, T558k]
priority: 10
status: done
attempts: 1
paths: [compiler/types/types.ax, compiler/own, compiler/mir/drop.ax, compiler/traits/solver.ax, compiler/types/check/exprs.ax, std/component/hot_reload/mod.ax, tests/ui/derive/qa_copy_generic_instance_move_err.ax, tests/ui/copy_generic, tests/run/copy_generic]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-61-reflection-derive.md, spec/decisions/ADR-0066-derive-field-rule-conditional-copy-generation.md, spec/decisions/ADR-0044-t455-integer-model-gaps.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CORE-2177]
timeout_min: 300
started: 2026-12-24 08:08:25
unblocks: 2
finished: 2026-12-24 20:45:53
---
# T558a — E14.2 — `@derive(Copy)` on a generic type is Copy only when the stored members are (double drop in safe code)

## Goal
Close a memory-safety hole: `type_is_copy` (`compiler/types/types.ax`) returns `true` at HEAD for every instance of a generic
`@derive(Copy)` type, so `W<R>` with a `Drop` type `R` can be used twice and `R` is dropped twice in safe code (interp and
native). Rule: SPEC-10 AXS-OWN-003, ADR-0066 D2.

## State
The work is written, uncommitted, in the main tree (copy: `_workspaces/parked/T558a-round2/product.patch`). F1-F8 and F10 are fixed and tested. What is left is **round 3**: one part is
replaced by a smaller one (unblock cycle 2, `_workspaces/reports/unblock-T558a.md`). Do not rewrite the rest. The 12 lines in `compiler/driver/pipeline.ax` belong to T558k now.

## Round 3: the rule
**In a generic body, a value whose type is a bare type parameter, or an array, tuple or `@repr(C)` union of one, is not `Copy`, whatever the bounds say. This is HEAD's answer.** `W<T>` with
`@derive(Copy)` is `Copy` when the parameters it stores have the bound. The rule covers every parameter, `Self` included, and does not ask whether a trait with an associated type is in reach: a value of
an associated type can have the type of any parameter (T599), also without such a bound (`probes/item_first_param_double_drop.ax`, `probes/item_second_param_double_drop.ax`).

### Change
- `compiler/types/types.ax`: replace `type_is_first_param` by one function that finds a bare parameter of any index: the type itself, through array elements, tuple members, members of a `@repr(C)` union
  that does not derive `Copy`, and `CAP_COPY` captures of a closure. It does not look into `@derive(Copy)` structs and enums. `type_is_copy` returns `false` for such a type; all users get the rule from there.
- `compiler/types/check/exprs.ax`: `tc_is_copy_here` uses the same function in place of `assoc && type_is_first_param`.
- `compiler/traits/solver.ax`, `Copy` bound: an array, tuple or union with a bare parameter does not satisfy it (as at HEAD). The bare parameter itself is still accepted there and checked at the use
  (`copy_req_*`); `W<[2]T>` is still accepted.

### Remove
- `compiler/own/init.ax`: `own_find_item_locals`, `own_free_item_locals`, `own_record_closure_items`, `own_mark_*`, `own_op_is_item`, `own_op_local_kind`, `own_mentions_first`, `own_closure_of`,
  `own_byte_at`, `address_of_operand` and the two `own_local_is_item` conditions at closure calls, as far as nothing else uses them.
- `compiler/own/move.ax`: `OWN_ITEM_{REACH,SIG,CAPS}_KEY`, `own_local_is_item`, `own_value_is_copy` (callers use `type_is_copy`), the scope switching in `path_ctx_init`.
- `compiler/own/unsafe.ax`: `copy_req_is_item_name`, `copy_req_mentions_item`, `copy_req_item_sig`, the two `OWN_ITEM_*` entries in `copy_req_record`, `GenChecker.item_reach`.
- `compiler/types/types.ax`: `Thir.item_locals`.

### Keep
- `type_copy_facts` and its cache, `copy_scope`, `copy_scopes`, `copy_items`, `own_scope_fix_body` (arrays of `W<T>` need it), the check at the use (`copy_req_*`, with the `assoc` flag of
  `copy_req_env_scope`), the per-instance messages (F10), `own_check_copied_captures`, the changes in `solver.ax`, `drop.ax` and std.

## Tests
QA tests (`qa_*`) stay unchanged. The other tests change only as listed.
- **`xfail: T599 <reason>`**, exactly these: `tests/ui/copy_generic/assoc_item_{wrapped,closure,in_closure,nested_closure}_err.ax` (HEAD accepts them too) and the new `tests/run/copy_generic/bare_param_copy.ax`.
- `bare_param_copy.ax` (new, run): the parts that need a bare `T: Copy` more than once move there: `bare`, `array`, `tuple` of `closure_capture_bounds.ax`; `dup_a` of `generic_bodies.ax`; the `t` and `[t, t]` lines of
  `body_bounded_ok.ax`. The rest of the three files stays, with the expected output adjusted.
- Bodies that say `eat(h.v); eat(h.v)` with `h: H<T>` are now wrong by themselves. In `drop_glue_copy.ax` and the fixtures `drop_glue_need.ax.in`, `drop_glue_async.ax.in` use a `@derive(Copy)` type and copy the whole
  value (as `drop_glue_closure.ax.in` does), so that the tests still prove the check of the instance. In `bounds_hold_ok.ax` do the same.
- New ui tests from the probes in `_workspaces/parked/T558a-round2/probes`, each with its error marked: `item_{first,second}_param_double_drop`, `item_{array,tuple}_bound_double_drop`, `item_leak_first_param`, and a
  `@repr(C)` union of `T` used twice.
- `assoc_bound_positions.ax`, `qa_fold_accumulator_ok.ax` and the four `qa_item_*_err.ax` pass without `xfail`.

## Acceptance (what the next gate checks)
- [ ] The tests above; `tests/run/copy_generic`, `tests/ui/copy_generic`, `tests/ui/derive` pass, with XFAIL only for the five files named. `grep -rn "xfail: T558a" tests` is empty.
- [ ] F1-F8, F10, F11 and F12: the QA tests of all rounds pass unchanged.
- [ ] `grep -rnE "OWN_ITEM_|item_locals|item_reach|type_is_first_param" compiler` is empty.
- [ ] Mutations (scratch bundle): (a) the early `return true` of HEAD, (b) no per-instance check, (c) no check at the use, (d) no rule for bare parameters. Each makes named tests fail.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `memgate` PASS (exception for `b2_json_fmt_O1`: see T799b); self-build CPU time at most 5 % worse; the task gate passes.
- [ ] Report `_workspaces/reports/T558a-report.md`, section "Round 3", with exact `## Files changed` (`pipeline.ax` removed from the list).

**Verdict rule.** FAIL only for (1) a program that safe code drops twice, or uses after a move, and that HEAD rejects, (2) a valid program that HEAD builds and this change refuses, (3) an unmet item above.
Not a FAIL: behaviour that equals HEAD (it goes to T599, T558i, T588-T591), and the two limits named in ADR-0067 D6 (`probes/limit_item_copy_wrapped.ax`, `probes/limit_default_body_closure.ax`).
For (1), check the argument "`type_is_copy` says yes only where HEAD's does" in the code first; it covers more than probes can.

## Out of scope
- Values of an associated type (T599), including a `W` that holds one; a bare `T: Copy` used twice (T599).
- Moves out of views (T588-T590), trait default bodies (T591), operator results (T592), `[e; N]` (T593), time on nested generics (T595), closures that move a capture (T558i).
- Manual `impl Copy` semantics; the derive check itself (T558); derived bodies (T558b). Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- **Order with T558k.** A snapshot of this task holds the 12 lines only after T558k is committed. While T558k is in its gate, the orchestrator may start this task with `start --force` for the code edits;
  refresh the snapshot, build and gate only when `git log` shows T558k. Never edit or list `pipeline.ax` here.
- New user errors `AX_MOVE_USE_AFTER_MOVE` for copied `W<NonCopy>` values are intended (ADR-0066). axiom0 keeps the old behaviour; the compiler sources must still compile with it.
- Generated bundles contain `CasResult<T>`; the harness regenerates them, never edit them.
- std audit, `lb_type_is_copy_rec` and the place of the ownership check are settled; see the report.

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
- 2026-12-22 13:35:59 started (attempt 1) T558a-impl
- 2026-12-22 14:36:46 requeue: owner stop for account switch; continue from WIP (not charged: attempt refunded)
- 2026-12-22 14:36:54 started (attempt 1) T558a-impl
- 2026-12-22 23:15:43 block: fix round 1: needs compiler/driver/pipeline.ax in paths (per-instance ownership check in pipe_build_item_body); T528a is editing that file
- 2026-12-22 23:36:55 unblocked (cycle 1) --note pipeline.ax added, waits for T528a (ADR-0067)
- 2026-12-23 19:06:43 started (attempt 1) T558a-impl
- 2026-12-24 QA round 1 FAIL (F8, F9 blocking, F10 text): fix round 2; paths += compiler/types/check/exprs.ax (F8, orchestrator)
- 2026-12-24 07:27:32 block: QA round 2 FAIL: F11 (tracking of T.Item loses values: new double drop), F12 (valid fold refused); root cause is T599 (T.Item typed as the first parameter)
- 2026-12-24 architect (unblock-T558a cycle 2): round 3 is one small replacement: a bare type parameter is copied as at HEAD, the tracking goes; `pipeline.ax` -> T558k; rest of the associated types -> T599
- 2026-12-24 07:43:10 unblocked (cycle 2) 
- 2026-12-24 08:08:25 started (attempt 1) T558a-impl
- 2026-12-24 20:45:53 accepted by QA -> done
