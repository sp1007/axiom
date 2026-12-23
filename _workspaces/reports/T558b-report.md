# T558b report — E14.2 structural `@derive` generator with correct bodies

## Summary
- `compiler/syntax/derive.ax` (new) builds derived impls of `Copy`, `Clone`, `PartialEq`, `Eq`, `Ord`, `Hash` as AST
  declaration nodes from the parsed definition (ADR-0066 D3). No source text is formatted or parsed again; the text
  generator is gone from `compiler/syntax/parse.ax`.
- Bodies cover named structs, tuple structs, unit and payload enums, and generic definitions. Enum `eq` compares the
  variant index and then the payload; `cmp` uses declaration order and then the payload left to right; `hash` feeds the
  variant index and then the payload.
- One member is compared, ordered, hashed or cloned by a call to a reserved callee (`derive.eq`, `derive.cmp`,
  `derive.hash`, `derive.clone`; the dot makes the name impossible to write in source). `compiler/types/check/derive_ops.ax`
  (new) replaces the call by ordinary HIR once the member type is known: scalar comparison, elementwise tuples and
  arrays, `Str`, SIMD, or the member's own method. The result goes through the normal pipeline.
- Tuple struct construction `S(a, b)` and `self.0` through a view work in axiomc.

Pre-existing defects found and fixed because derived impls hit them (the second and third were reproduced with the HEAD
compiler):
- A constructor of a generic tuple struct left an uninferred type variable (`AX_TYPE_UNKNOWN`).
- `E.A == E.B` on two unit variant literals gave `AX_VERIFY_TYPE_MISMATCH` (`compiler/mir/builder.ax`).
- A method of a type in a non-root module could not read the private fields of that type (`AX_NAME_PRIVATE`), because impl
  members have no module path in HIR (`tc_module_item` in `compiler/types/check/exprs.ax`).

## Decisions by the orchestrator (binding, kept from the handover)
1. Five more tests/ui/derive files (table_yes_ok, table_copy_clone_err, table_partial_eq_err, table_ord_err,
   generic_instance_members_err): remove only annotations and comments the new bodies make obsolete, keep every AXS-RFL-021
   expectation, list each edit with the reason. Done, see "Edits of existing expectations".
2. compiler/mir/builder.ax added: axiomc could not construct a tuple struct (`A(5, 1)` gave AX_TYPE_NOT_CALLABLE). Scope is
   construction and `self.0` through a view only. An unknown field name must not silently become index 0 on that path. If this
   grows, finish enums, named structs and generics first and report the rest for a split. Done: for a tuple struct the
   lookup returns an out-of-range index and the operand position is used. The unit variant fix above is the one other change
   in that file.
3. Tests for it (interp, native, native-O1, results by hand): fields of different sizes, left-to-right evaluation, Drop member
   dropped once, generic tuple struct, ui tests for wrong count and wrong type, same visibility rule as struct literals.
   Done: `tuple_struct_ctor.ax`, `tuple_struct_ctor_err.ax`, `tuple_struct_private_err.ax`.
4. Literals take the field type (owner's question): for `struct A(i32, u8)`, `A(5, 1)` compiles, `A(5, -1)` gives
   AX_TYPE_NEG_UNSIGNED, `A(5, 256)` gives AX_TYPE_LITERAL_OUT_OF_RANGE. Done, in `tuple_struct_ctor_err.ax`.
5. (Later, on request.) tests/selfhost/parse/qa_parse_qa_edge.ax.in and qa_parse_terminator_heavy.ax.in added to the paths,
   with three conditions. See "Regenerated parse goldens".

## Edits of existing expectations
| File | Edit | Reason |
|---|---|---|
| tests/ui/derive/enum_payload_all_traits_err.ax | removed `AX_TYPE_RETURN` and its comment | the `Clone` body of an enum exists now |
| tests/ui/derive/table_copy_clone_err.ax | removed one `AX_TYPE_UNKNOWN_FIELD`, two `AX_TYPE_RETURN`, the comment | follow-on errors of the old bodies |
| tests/ui/derive/table_partial_eq_err.ax | removed two `AX_TYPE_OPERATOR`, the comment | the rejected member is reported once, by the derive check |
| tests/ui/derive/table_yes_ok.ax | removed `AX_TYPE_RETURN`, the comments | the enum `Clone` body compiles |
| tests/ui/derive/table_ord_err.ax | comment only | it said the struct `Ord` body does not compile |
| tests/ui/derive/generic_instance_members_err.ax | comment only | it said the generated impl has no `T: Eq` bound; it has one |
| tests/parse/derive_all_traits_std_use.ast | derived bodies | new AST shape (`derive.<op>` calls) |

Every `AX_DERIVE_FIELD_BOUND` expectation (AXS-RFL-021) is unchanged.

## Regenerated parse goldens
The two templates embed sources and their expected AST dumps. Old and new `CORPUS_DATA`/`CORPUS_OFF` were decoded and
compared per embedded file by a script: names, sources and expected diagnostics are byte-identical for all 26 files, the
template text around the data is unchanged except for the data length, and the dumps differ only inside derived `ItemImpl`
items of files that use `@derive`. As a control, the HEAD compiler reproduces the old dump of each of the 9 changed files.

| Template | Embedded file | Changed derived impls |
|---|---|---|
| qa_edge | qa_edge_2a.ax, qa_edge_2j.ax | `Clone` for enum `E { A, B(u8), C { x: i32 } }` |
| qa_edge | qa_edge_2b.ax | `Clone` for `S { a, b }` |
| qa_edge | qa_edge_2c.ax | `Clone`, `Hash` for `S { a }` |
| qa_edge | qa_edge_2d.ax | `Ord` for `struct U;` |
| qa_edge | qa_edge_2e.ax | `Clone` for `T { a, b }` and `V<X> { a: X }` |
| qa_edge | qa_edge_2f.ax | `PartialEq` for enum `E { A, B(u8) }` |
| qa_edge | qa_edge_2k.ax | `Clone`, `Hash` for `S { a, b }`, `Ord` for `U` |
| terminator_heavy | terminator_derive_hash.ax | `Hash` for `P { a, b, c }` |

Excerpt, `eq` of `enum E { A, B(u8) }` in qa_edge_2f.ax. Before, the whole body was one literal (every two values equal):

```
    (Block
      (StmtExpr false
        (ExprLiteral)))
```

After, in source form (this is my reading of the dump):

```
let __i = match *self  { E.A => <lit>, E.B(_) => <lit> };
let __j = match *other { E.A => <lit>, E.B(_) => <lit> };
if __i != __j { return <lit>; };
match *self {
    E.B(__a0) if { match *other { E.B(__b0) if { if !derive.eq(__a0, __b0) { return <lit>; }; <lit> } => {}, _ => {} }; <lit> } => {},
    _ => {},
};
<lit>
```

Check by hand against ADR-0066 D3, all changed impls read:
- `eq` compares the variant first, then the payload; the last member returns.
- `clone` of `E` has one arm per variant, rebuilds the same variant and clones each payload member; the struct versions list
  every field once, in order, from `self`.
- `hash` feeds `a`, `b`, `c` (`a`, `b`) in declaration order with the same `state`.
- `cmp` of the unit struct is `Ordering.Equal`.
- `V<X>` has the header `impl<X: Clone> Clone for V<X>`.

The dump prints literals without their value, so it does not prove the `true`/`false` and index constants. Those are proved
by `tests/mir/derive_bodies/enum_eq.mir` (indices 0 and 1, `const 0` on a difference, `const 1` at the end; also read by
hand) and by the exact results of `tests/run/derive_bodies`.

## Files changed
- compiler/fmt/cst/mod.ax
- compiler/mir/builder.ax
- compiler/resolve/resolver.ax
- compiler/syntax/derive.ax
- compiler/syntax/parse.ax
- compiler/types/check/calls.ax
- compiler/types/check/const_len.ax
- compiler/types/check/derive_ops.ax
- compiler/types/check/exprs.ax
- compiler/types/check/items.ax
- compiler/types/check/patterns.ax
- tests/conformance/p19/e19_2_formatter/e19_2_formatter_oracle.py
- tests/fmt/if_comptime/if_comptime_oracle.py
- tests/mir/derive_bodies/enum_eq.ax
- tests/mir/derive_bodies/enum_eq.mir
- tests/parse/derive_all_traits_std_use.ast
- tests/run/derive_bodies/bug_for_iterable_err.ax
- tests/run/derive_bodies/check_derive_rebuild.py
- tests/run/derive_bodies/clone_drop.ax
- tests/run/derive_bodies/const_len_method_err.ax
- tests/run/derive_bodies/const_len_ok.ax
- tests/run/derive_bodies/const_param.ax
- tests/run/derive_bodies/const_param_value_err.ax
- tests/run/derive_bodies/derive_rebuild.test
- tests/run/derive_bodies/enums.ax
- tests/run/derive_bodies/guard_moves_element_err.ax
- tests/run/derive_bodies/guard_moves_in_index_err.ax
- tests/run/derive_bodies/guard_places.ax
- tests/run/derive_bodies/member_kinds.ax
- tests/run/derive_bodies/modules.ax
- tests/run/derive_bodies/qa_clone_enum_array_payload.ax
- tests/run/derive_bodies/qa_clone_nested_arrays.ax
- tests/run/derive_bodies/qa_const_len_array_err.ax
- tests/run/derive_bodies/qa_const_nested.ax
- tests/run/derive_bodies/qa_const_param.ax
- tests/run/derive_bodies/qa_derive_edges.ax
- tests/run/derive_bodies/structs.ax
- tests/run/derive_bodies/tuple_struct_ctor.ax
- tests/run/derive_bodies/tuple_struct_ctor_err.ax
- tests/run/derive_bodies/tuple_struct_private_err.ax
- tests/run/fmt_cli/fmt_cli_oracle.py
- tests/run/fmt_engine/fmt_engine_oracle.py
- tests/selfhost/backend/gen_backend_tests.py
- tests/selfhost/bundle_common.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/drop/gen_drop_tests.py
- tests/selfhost/hir/gen_hir_tests.py
- tests/selfhost/interp_opt/gen_interp_opt_tests.py
- tests/selfhost/lir/gen_lir_tests.py
- tests/selfhost/mir/gen_mir_tests.py
- tests/selfhost/opt/gen_opt_tests.py
- tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py
- tests/selfhost/parse/qa_parse_qa_edge.ax.in
- tests/selfhost/parse/qa_parse_terminator_heavy.ax.in
- tests/selfhost/resolve/gen_resolve_tests.py
- tests/selfhost/resolve_hir/gen_resolve_hir_tests.py
- tests/selfhost/typeck/gen_typeck_tests.py
- tests/selfhost/typeck_traits/gen_typeck_traits_tests.py
- tests/selfhost/verify/gen_verify_tests.py
- tests/ui/derive/enum_payload_all_traits_err.ax
- tests/ui/derive/generic_instance_members_err.ax
- tests/ui/derive/table_copy_clone_err.ax
- tests/ui/derive/table_ord_err.ax
- tests/ui/derive/table_partial_eq_err.ax
- tests/ui/derive/table_yes_ok.ax

## Tests
New, expected results written by hand:
- `tests/run/derive_bodies`: `enums`, `structs`, `clone_drop`, `member_kinds`, `modules`, `tuple_struct_ctor` (interp, native,
  native-O1, exact stdout and exit code), two compile-fail files, and `derive_rebuild.test`.
- `tests/mir/derive_bodies/enum_eq.ax` with its MIR golden.

Results. Full task gate in the snapshot (HEAD ca4bba63 + this change set), 2026-12-22, `tools/taskgate.py -j 2`:
`TOTAL 1464 PASS 1453 FAIL 5 SKIP 6 XFAIL 0` over 824 ids; archcheck clean, memgate PASS, no WEAK-NATIVE among the task's own
tests, no cache mismatch. The five failing ids were then resolved and rerun; the whole gate was not repeated, because
only the four test scripts below changed after it (compiler binary identical).

| Failing id in that gate | Cause | Rerun |
|---|---|---|
| conformance/p19/e19_2_formatter/e19_2_formatter_oracle.test, fmt/if_comptime/if_comptime.test, run/fmt_cli/fmt_cli.test, run/fmt_engine/fmt_engine.test | each oracle keeps its own module list, which lacked `compiler.syntax.derive` | line added; `TOTAL 4 PASS 4 FAIL 0` (`--no-cache`, refreshed snapshot, HEAD d3ad6179) |
| selfhost/stage1/stage1_bootstrap.test | step 1 (axiom0 builds axiomc1) hit its 600 s step limit while other work ran | passes alone with `--no-cache --timeout-scale 6` |

Module lists checked: every script under `tests/` and `tools/` that lists `compiler.syntax.parse` now also lists `derive`, except
`tests/selfhost/parse/gen_parse_tests.py`, which computes the module closure. No list names `compiler.types.check.*`
modules one by one, so `derive_ops` needs no entry.

Round 0 `FIXED-POINT (O1) OK`: axiomc2 == axiomc3, sha256 2fc65aed319984cb (12846080 bytes). The compiler sources are the ones the gate
used. axiom0 -> axiomc1 peak commit was 4473 MB of the 4608 MB cap (T794 works on this).

## Requirement evidence
| Requirement | Evidence | State |
|---|---|---|
| REQ-CORE-643, 644 | `derive_rebuild.test`: adding a field changes the derived bodies and the result, undoing it restores the executable byte for byte, an unrelated edit leaves the derived MIR unchanged. Impls are generated again in every build | shown for full builds; no incremental reuse of derived impls exists to test |
| REQ-CORE-645, 646, 647 | none. There is no generation cache, so there is no cache identity. The comptime cache library (`specialize_cache_engine.test`, T553) invalidates on every key input, but derive does not use it | OPEN, belongs to the task that adds a generation cache |
| REQ-CORE-648 | `derive_rebuild.test`: repeated builds give identical MIR and executables | shown |
| REQ-CORE-649 | permission ("may"). Derived impls are built serially in the parser; no generator runs in parallel | OPEN: not exercised |
| REQ-CORE-650 | `derive_rebuild.test`: `--jobs 1` and `--jobs 4` give identical executables. This covers the build, not parallel generation | partly shown |
| REQ-CORE-653 | tests/ui/comptime: `ctm_step_limit_err`, `ctm_mem_limit_err`, `eval_limit_err`, `qa_t552_cycle_budget_err` (T552) | shown |
| REQ-CORE-654 | `tests/ui/comptime/comptime_capability_sandbox_neg.ax` | shown |
| REQ-CORE-655 | `tests/ui/comptime/comptime_unsafe_sandbox_boundary_neg.ax` | shown |
| REQ-CORE-656 | `tests/ui/comptime/ctm_panic_err.ax` | shown |
| REQ-CORE-657 | `tests/run/comptime/comptime_heap_drop_order.ax`, `tests/mir/comptime/comptime_fn_drop.test` | shown |
| REQ-CORE-658 | `tests/run/comptime/comptime_vec_string_transient.ax` | shown |
| REQ-CORE-659 | `tests/run/comptime_native/section_placement.test` (the image has no comptime machinery) | shown |
| REQ-CORE-2145 | `grep "parse_synthetic_item\|DERIVE_IMPL_" compiler/syntax/parse.ax` is empty | shown |
| REQ-CORE-2146 | `compiler/syntax/derive.ax` builds declaration nodes that are type-checked and verified; `enum_eq.mir` | shown |

The derive generator runs no comptime code, so 653..659 rest on the existing T552/T553/T554 tests.

## Spec deviations and parity exceptions
- Parity with axiom0: the frozen axiom0 keeps the field-less bodies for derived enums and tuple structs (`==` is always `true`,
  enum `Clone` does not compile) and dumps the old text for derived structs. No file in `compiler/` or `std/` derives
  `PartialEq`, `Ord`, `Hash` or `Clone` on an enum or tuple struct (checked with grep).
- `Clone` of a `Str` member copies pointer and length: `Str` is move-only as a value but has no `Drop` (ADR-0066 D1 note a).
- If the program declares its own trait without the method (`trait Hash {}`), a member without that method adds nothing to the
  generated body.

## Follow-ups
- Patterns on tuple structs (`S(a, b)`) are still rejected by the type checker (as at HEAD).
- `[N]T` members with a const-generic `N` cannot be built in a struct literal (as at HEAD).
- `Clone` of a large non-Copy array member expands one expression per element.
- Derived impls over scalars inside generic bounds need the std impls of T559a.

## Round 1 (QA round 0: F1, F2)
**F1, double drop when cloning an enum with an array payload.** QA's cause is right. A `match` on an enum reached through a view keeps an
owning copy of it when a guard might move a payload (that copy is what reports `AX_MOVE_USE_AFTER_MOVE`). The analysis
took a read of an element for a move, so the copy was dropped next to the original. Thirty hand-written guards were run
before and after. Wrong before: every element form (`x[0]`, computed index, `x[i][j]`, `x[i].f`, `x[i].0`, `x[i].m()`), and also
`x == y` on non-Copy places, `len(x)` and `mut_view(x)`. Field, tuple field and dereference alone were right. Fixed in
`compiler/mir/builder.ax`: an element is a place if its index expression moves nothing; comparisons, `len`, `address_of` and
`view`/`mut_view` read a place. All thirty are right now, and the guards that do move are still rejected.

**F2, const parameters.** QA's cause is right. `N` in `Name<N>` got the type of its value (`usize`) instead of its parameter type. Fixed in
`tc_const_param_arg` (`compiler/types/check/items.ax`). Hand-written `impl<const N: usize> Tr for A<N>` works as well now.

**Found with F2:** such an impl can now be called, so reading `N` as a value in a method (`N as i32`) became reachable. No pass replaces it by the
constant, and it printed an unrelated number. It is now `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`. In a generic function it was an error already.

| New test | Covers |
|---|---|
| `guard_places.ax` | 13 hand-written guards through a view, one per place form, and a local scrutinee |
| `guard_moves_element_err.ax`, `guard_moves_in_index_err.ax` | a guard that moves an element, or moves inside an index, is still rejected |
| `const_param.ax` | `PartialEq`, `Eq`, `Ord`, `Hash`, `Clone`; const alone, `<T, const N>`, `<const N, T>`; two constants each; a hand-written impl |
| `const_param_value_err.ax` | the value of `N` in a method is an error |

Not fixed here:
- A *selected* arm `E.A(x) if .. => ..` through a view moves `x` out of the view and drops it twice, whatever the guard is, as at HEAD. That is T589.
  The guards in `guard_places.ax` therefore end in `false`, as the derived bodies do.
- Natively `len(x)` of an array payload in a guard is 0; interp is right, HEAD is the same (seen with `[2]i32`). Cause: the `MIR_RVALUE_LEN` branch in
  `compiler/lir/builder.ax` (about line 4514) does not follow the field of an enum variant. That file is outside `paths:` and in T528a's. Derived
  bodies do not do this. It needs a task; `guard_places.ax` checks only the drops for `len`.
- The value of a const parameter needs a task (near T598).

### Round 1 results
- `tests/run/derive_bodies` alone, `--no-cache`: `TOTAL 39 PASS 39 FAIL 0`, 0 WEAK-NATIVE. QA's three tests pass with unchanged expectations.
- `FIXED-POINT (O1) OK`: axiomc2 == axiomc3, sha256 d2db6c0261f0809b (12849664 bytes). axiom0 -> axiomc1 peak commit 4468.6 MB of 4608 MB.
- Full task gate on that compiler, snapshot at HEAD a0819bc + this change set, `tools/taskgate.py -j 2`: exit 0,
  `TOTAL 1482 PASS 1476 FAIL 0 SKIP 6 XFAIL 0` over 832 ids. BASELINE OK, archcheck clean, memgate PASS, 0 WEAK-NATIVE among the
  task's own tests, no cache mismatch.

## Round 2 (QA round 1: F3)
**F3, derived operations on `[N]T` with a const parameter `N`.** QA's cause is right: the length is 0 until T598. A new module,
`compiler/types/check/const_len.ax`, rejects the member with an existing code, `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`, once per member, whatever
the number of derived traits. It covers arrays, tuples and type aliases (`Row<N>`, `Row<3>`). `Copy` and `Eq` alone stay accepted: they have no
body, and HEAD accepts them. A real length 0 (`[0]T`, `[NONE]T`) stays accepted. The message:
```
error[AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP]: `@derive` does not support an array whose length is a const parameter yet
  = help: write a constant length instead of the const parameter, for example `[4]T`
```

**The same cause in methods.** The F2 fix made methods of `impl<const N: usize> .. for A<N>` callable, and in them `len(self.v)` was 0, `for e in self.v`
ran zero times, and `size_of<[N]i32>()` was 0. HEAD cannot call these methods, except `Drop.drop`. Now rejected with the same code
and a help text: the repeat count `[x; N]`, the types `[N]T` and `Row<N>` in a signature or body, and the use of a field or payload that holds
such an array (also behind a view, or as in `Box1<[N]i32>`). The value `N`, rejected since round 1, has a help text too.

**Found on the way.** A `for` loop over an expression with a type error overflowed the compiler's stack, at HEAD as well. The new errors
reach that case, so it is fixed in `compiler/types/check/exprs.ax`.

| New test | Covers |
|---|---|
| `const_len_method_err.ax` | 22 errors, one for each way to such an array in a method |
| `const_len_ok.ax` | what stays accepted, exact output in interp, native, native-O1 |
| `bug_for_iterable_err.ax` | the `for` loop above |

QA's `qa_const_len_array_err.ax` passes unchanged: the placeholder code is the final one.

### Is a correct program rejected?
- `std` and `compiler` have no const-generic definition. No test in the gate below relies on what is rejected.
- `trait Arr<const N: usize> { fn get(self: view<Self>) -> [N]i32; }` with `impl Arr<3> for X` works at HEAD and still does. The type and field rules
  therefore apply to `impl` methods only, not to traits.
- Two kinds of program compile at HEAD and are rejected now: one with such a method that is never called, and one whose `Drop.drop` uses the array. The
  second is right at HEAD only when the array has length 0. I accept both, because the alternative is a wrong result without a message.

### For T598
- Remove `const_len.ax` and its callers, and adapt `const_len_method_err.ax` and `qa_const_len_array_err.ax`.
- Not rejected, as at HEAD: generic functions, `impl A` without parameters, `size_of<A<3>>()` (0), and `len(a.v)` outside such methods.
- `run` can corrupt the compiler's heap (exit 0xC0000374) on `let v = [0i32; N]` in a generic function. HEAD does it too, depending on the program size:
  `free<0>()` plus 33 unrelated structs. This may be the silent exit 127 in T598's text.

### Other findings, same at HEAD
- `*x` where `x` has a type error reports a second, misleading `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`.
- A derived impl of `W<T>` used with `T = [3]i32` passes the check and then fails: `AX_LINK_UNDEFINED_SYMBOL: eq` natively, a panic in `run`. std has no
  array impls. HEAD rejects `W<T>` itself. It needs a task.

### Results of round 2 (final sources, snapshot at HEAD 0cfe3f40)
- Full chain `build_axiomc.py --full-chain --stage 3 --opt O1`: `FIXED-POINT (O1) OK`, sha256 `5f5b0f229c0c12d9...`. Stage 1 peak commit 3198 MB
  (working set 2693 MB). The T794 fallback WARNING does not occur in the build log.
- Complete task gate with that compiler, `-j 2`: 840 ids, `TOTAL 1496 PASS 1489 FAIL 1 SKIP 6`. archcheck 0 violations, memgate PASS,
  WEAK-NATIVE 0 in the task's tests.
- `run/derive_bodies` and all of QA's tests pass. Both error tests give the same errors (7 and 22) with `comptime N: usize` in place of `const N: usize`
  (checked by hand).

**The one failure, `selfhost/fixedpoint/fixedpoint.test`, comes from T794, not from this task, and blocks the gate of every task that selects it.**
- The fixed points at O0 and O1 in the test are right. It fails afterwards, on `check --json` of `tests/ui/parse/bug_struct_no_name.ax`: `axiomc1`
  prints `stage-1 stub reached #02477` and exits 97.
- Cause: the test runs `build_axiomc.py` without a flag. Since T794 that builds `axiomc1` from the reduced bundle, which cannot report errors as JSON.
  The test needs a complete `axiomc1`.
- Not mine: the reduced `axiomc1` of T528a, T066b and T651 stops at the same stub on the same file. The complete ones of T558a and T559a do not.
- Check of this change: a scratch copy of the oracle whose only difference is `--full-stage1-bundle` in that call passes on this build:
  `FIXEDPOINT-PARITY OK json_checked=17 run_checked=8`, O1 `5f5b0f22...`, O0 `abe76731...`.
- Fix, outside this task's paths: add that flag to `ba_args` in `tests/selfhost/fixedpoint/fixedpoint_oracle.py`. T796 is about the same stage-1 tests
  but does not name this one.

STATUS: COMPLETE round=2
