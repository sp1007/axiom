# T552 — E14.1 — Comptime MIR evaluator, resource no-escape barrier & deterministic const/static initialization

## Summary

`const` / `static` initializers can now call `comptime fn`s at compile time; inside a `comptime fn` any function (std
containers, helpers, `Drop` glue, trait methods) runs on Verified MIR. A plain runtime `fn` called directly from an
initializer stays rejected (the pre-task result, pinned by `ui/float_const/non_const_init` and
`ui/float_const_tls/non_const_expr`). Before this task `resolve_or_build_mir_body` returned no body in comptime mode, so any
call from an initializer failed with `AX_CONST_OVERFLOW` (verified on the old compiler: `const TBL: [4]u32 = build()`).

Implemented, all in the oracle (`compiler/interp`) and the const-evaluation session (`compiler/interp_opt/session.ax`):

1. **Callee MIR on demand in comptime mode.** `resolve_or_build_mir_body` builds the callee MIR, runs drop elaboration, binds
   const locals and caches the body in a per-evaluation `MirBodyMap`. Loops, calls, `Drop` glue, `Vec` / `String` / `Box`
   from `std.alloc`, the host heap intrinsics and early returns all run on Verified MIR in the interpreter.
2. **Deterministic `Drop`.** Owners left alive at the end of a comptime function (normal and early-return path) are dropped by
   the elaborated MIR in reverse declaration order before the evaluation ends (`comptime_heap_drop_order.ax`).
3. **Lifting barrier (`AX_CTM_RESOURCE_ESCAPE`).** `interp_comptime_lift_check` (in `interp.ax`) walks the result by type:
   `mut_view`, a non-null raw pointer, a view that does not point to an immortal / host address, anything that needs `Drop`
   (heap owners), closures and slices are rejected; scalars, structs, tuples, arrays and enums (recursively, per variant) are
   lifted. Applied in `session_eval_const_expr_into` and in `interp_eval_const_expr_into`.
4. **Dependency order and cycles.** A deep scan of the initializer MIR and of the MIR of its callees (`sess_deep_pending`)
   finds the pending `const` items it reads; the item is deferred until they have values. A self read is `AX_CTM_CYCLE`; a
   mutual cycle (also through functions) is found at "no progress" by following the per-item blocker chain and reported as
   `AX_CTM_CYCLE`. The legacy `AX_CONST_CYCLE` stays for pure const-to-const cycles (pinned by `ui/comptime/cycle_err.ax`).
5. **Budgets.** Step budget 10_000_000 (SPEC-60 AXS-CTM-012; was 100_000) and call depth 1024 (was 100): `AX_CTM_STEP_LIMIT`
   once a function was called, `AX_CONST_EVAL_LIMIT` is kept for call-free initializers (`eval_limit_err.ax`). The comptime heap
   (host `heap_alloc` / `heap_realloc` / `heap_free` in the oracle) is accounted and limited to 256 MiB: `AX_CTM_MEM_LIMIT`.
6. **`AX_CTM_PANIC`.** `panic`, a failed `assert` and `unreachable` executed by comptime code (intrinsic calls and the MIR
   assert terminators with the fixed "assertion failed" / "explicit panic" / "entered unreachable code" text). Arithmetic
   overflow, division by zero and shift-range traps keep their `AX_CONST_*` codes.
7. **Sandbox.** The ambient host intrinsics (stdio, files, args, env, exit, process, time, directories) fail with
   `AX_CTM_CAPABILITY_DENIED` in a comptime evaluation (T551 codes), instead of running.
8. **Payload-enum constants.** `session_is_valid_const_type` accepts enums with payload fields (including `f32` / `f64`
   payloads) and aggregates that hold raw pointers / views; a bare `*const T` const type is still
   `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`. `tests/ui/comptime/invalid_type_err.ax` is updated.
9. **Diagnostic codes** 336..339: `AX_CTM_CYCLE`, `AX_CTM_STEP_LIMIT`, `AX_CTM_MEM_LIMIT`, `AX_CTM_PANIC` in
   `compiler/diag/code.ax` (constants, names and default messages). `spec/diagnostics.md` already listed all four, so it is
   unchanged. No test outside this task pins the number of diagnostic codes (the `tests/selfhost/diag/qa_diag_*` files are
   generated copies of `code.ax`).

No new compiler module file was created: the selfhost bundle module list is fixed in `tests/selfhost/driver/gen_driver_tests.py`
(outside this task), so the evaluator additions live in `interp.ax` / `value.ax` / `oracle.ax` / `session.ax` and are re-exported
from `compiler/interp/mod.ax`.

## Tests added or changed

- ui (exact diagnostics, `//~ ERROR`): `ctm_cycle_through_fn_err` (`AX_CTM_CYCLE`), `ctm_cycle_mutual_fn_err` (`AX_CTM_CYCLE`),
  `ctm_panic_err` (`AX_CTM_PANIC` for `panic` and `assert`), `ctm_step_limit_err` (`AX_CTM_STEP_LIMIT`, loop and unbounded
  recursion; `// timeout: 120` because 10M interpreted steps take ~10 s on a loaded machine), `ctm_mem_limit_err`
  (`AX_CTM_MEM_LIMIT`), `ctm_resource_escape_err` (`AX_CTM_RESOURCE_ESCAPE`, a pointer into comptime memory),
  `ctm_resource_escape_null_ok` (a null pointer is liftable), `invalid_type_err` (payload enum accepted, bare pointer const
  rejected).
- run (`--interp`, native, native-O1: exact stdout and exit code): `comptime_fn_loop_table`, `comptime_heap_drop_order`
  (reverse drop order, move into a callee, early return), `comptime_payload_enum_const` (integer and float payloads),
  `comptime_const_dependency_order`, `comptime_vec_string_transient` (`Vec`, `String`, `Box` built and dropped at compile time).
  All three legs pass; no `native-after` / `modes:` directive is needed.
- mir: `tests/mir/comptime/comptime_fn_drop` (drop elaboration of a `comptime fn` with owners; const folded through the call).

Error locations: a diagnostic from a budget / panic / escape is reported at the failing instruction inside the called function
(`//~` lines name that line), except `AX_CTM_RESOURCE_ESCAPE` and `AX_CTM_CYCLE`, which point at the const initializer.

## Verification

Built in the task snapshot (`build-snap-T552`, HEAD + this task's files; the main tree contained T523's unfinished
`compiler/obj` / `compiler/lir` edits that do not compile under axiom0): full seeded chain `python tools/build_axiomc.py --out
build/ --opt O1` is OK, FIXED-POINT (O1) OK (axiomc2 == axiomc3, sha256 b35c3255253f1b66...), STAGE0-GUARD OK. The build was
done twice: the second after the runtime-call-from-initializer rule (item 1) that a first regression run exposed.

- `axtest comptime float_const tuple_expr_names security_profiles` (snapshot `axiomc2.exe`): TOTAL 163, PASS 162, FAIL 0, SKIP 1
  (`ui/comptime/static_err.ax`, axiom0-internal). This includes every new test on interp, native and native-O1.
  A first run (before the runtime-call rule) failed `ui/float_const/non_const_init.ax` and `ui/float_const_tls/non_const_expr.ax`
  because ordinary `fn`s called from an initializer started to evaluate; fixed in `eval_call_into`, both pass unchanged.
- `axtest --affected compiler/diag/code.ax compiler/interp/*.ax compiler/interp_opt/session.ax` (first build): 536 affected ids,
  TOTAL 1121, PASS 1119, FAIL 0, SKIP 2 (axiom0-internal), 42 ids deferred by the tool (bundles that only embed
  `compiler.diag.code`; they run in the periodic full run). 10 WEAK-NATIVE entries are existing assert-only
  `run/basic/t117_*` tests (not part of this change).
- `axtest --smoke`: TOTAL 56, PASS 56 (first build), re-run after the last change: TOTAL 59, PASS 59, FAIL 0
- `python tools/archcheck.py`: 278 files scanned, 0 violations.

## Limits and open questions (nothing invented silently)

1. **`comptime { ... }` blocks inside runtime functions are still lowered inline** and execute at run time (as before). In
   const / static initializer position the block does run at compile time (`const T: u32 = comptime { ... }` verified). Running
   closed blocks of runtime function bodies at compile time needs a "closed block" analysis (no runtime local or parameter
   captured, T551 `ctm_is_outer_runtime_local` is the building block) and a result splice into MIR; not done here.
2. **A `static` that reads another `static` in its initializer** (`static B: u32 = A + 1u32;`) is still
   `AX_CONST_OVERFLOW` (same on the pre-task compiler): only `const` reads are tracked as dependencies. `const` to `const`
   and `static` to `const` chains, also through functions, are ordered correctly.
3. **Generic callees**: superseded by round 1 (below) - every generic callee runs as a substituted instance.
4. Native `.rdata` emission of lifted tables is T554 (out of scope); the run tests pass natively because the existing
   backend already materialises these constants.
5. Per-error step cost: a 10M-step budget takes ~4-10 s in the interpreter; the budget is the spec default
   (`--comptime-step-limit` is not wired to the driver by this task).

## Files changed
- compiler/diag/code.ax
- compiler/interp/interp.ax
- compiler/interp/mod.ax
- compiler/interp/oracle.ax
- compiler/interp/value.ax
- compiler/interp_opt/session.ax
- compiler/mir/builder.ax
- tests/ui/comptime/invalid_type_err.ax
- tests/ui/comptime/ctm_cycle_mutual_fn_err.ax
- tests/ui/comptime/ctm_cycle_through_fn_err.ax
- tests/ui/comptime/ctm_mem_limit_err.ax
- tests/ui/comptime/ctm_panic_err.ax
- tests/ui/comptime/ctm_resource_escape_err.ax
- tests/ui/comptime/ctm_resource_escape_null_ok.ax
- tests/ui/comptime/ctm_step_limit_err.ax
- tests/ui/comptime/qa_t552_escape_variants_err.ax
- tests/ui/comptime/qa_t552_cycle_budget_err.ax
- tests/run/comptime/comptime_const_dependency_order.ax
- tests/run/comptime/comptime_fn_loop_table.ax
- tests/run/comptime/comptime_heap_drop_order.ax
- tests/run/comptime/comptime_payload_enum_const.ax
- tests/run/comptime/comptime_vec_string_transient.ax
- tests/run/comptime/comptime_generic_instances.ax
- tests/run/comptime/qa_t552_lift_aggregates.ax
- tests/run/comptime/qa_t552_closure_trait_recursion.ax
- tests/run/comptime/qa_t552_generic_trait_dispatch.ax
- tests/mir/comptime/comptime_fn_drop.ax
- tests/mir/comptime/comptime_fn_drop.test
- _workspaces/reports/T552-report.md

## Round 1

QA finding F1 (generic function with a trait bound called from a `comptime fn` for two types dispatched to the first impl
found; wrong constant) is fixed at the root: the comptime evaluator built generic bodies without any substitution
(`mir_build_fn` with no mono engine), so every type parameter was `TY_PARAM`, `size_of<T>` was 8 for any `T`
(`sz<u8>()` gave 8; `Vec<u8>` used 8-byte strides) and a bodyless trait member was resolved by "first impl with that name".

Root cause analysis and fix:
- **Instances, not items.** `compiler/mir/builder.ax` got `mir_comptime_resolve_call` (pub, + `MirCallTarget`) and
  `mir_comptime_impl_args`. For one call terminator it (1) replaces a trait member by the impl member of the receiver's
  concrete type (same impl selection as the monomorphiser: trait-filtered pass, then any impl; receiver peeling and
  parameter/return signature check), (2) deduces the generic arguments of the callee (impl parameters first, then its own)
  from the instantiated function type, the argument types, the destination type and - for a method of a generic impl - the
  receiver type, (3) lets the explicit arguments written in the source (`sz<u8>()`) override the deduction. It never
  mutates the terminator, the HIR or the THIR (no mono instances are created, no HIR items appended).
- **Explicit arguments.** `mb_redirect_generic_fn_const` records the (resolved, concrete) `expr_substs` of a call on the function
  constant (`str_bytes` / `str_len`, unused for `MIR_CONST_FN`) when the body is built without a mono engine; bodies built by the
  monomorphising pipeline are unchanged.
- **Interpreter.** `interp_ct_resolve_call` (interp.ax) runs before both call paths (`exec` terminators and the
  statement-stepping loop); `interp_ct_instance_body` builds the instance with `mir_build_fn_subst(item, args)` (generic
  parameters substituted, drop elaboration and const-local binding as for any callee) and caches it per (item, argument
  list) in `InterpCtx.ct_insts`, so two instantiations never share a body. The chosen body reaches `eval_call_into` through
  `InterpCtx.ct_pending_body` (consumed by exactly that call). The `drop_in_place` builtin instantiates the `Drop` impl of a
  generic type the same way (`mir_comptime_impl_args` deduces the impl arguments from the concrete type).
- **No silent guesses.** In a comptime evaluation `eval_call_into` no longer applies the "first impl with that name" fallback
  to a bodyless trait member. A call whose receiver type or generic arguments cannot be fully determined
  (`MirCallTarget.status == 2`) stops the evaluation with the existing comptime-call diagnostic (`AX_CONST_OVERFLOW`,
  "type error" text, located at the call), never with a value. No new diagnostic code was needed. (I found no source program
  that reaches this branch after the fix - typeck rejects uninferable arguments and default trait methods are instantiated per
  impl - so it has no ui test; it is a defensive stop.)
- A side effect worth knowing: `Vec<u8>` / `String` etc. in a comptime evaluation now have the real element layout
  (previously every `T` was 8 bytes wide).

Tests (all interp / native / native-O1 with exact stdout):
- `tests/run/comptime/qa_t552_generic_trait_dispatch.ax` (QA regression, `15 16 51`): passes.
- `tests/run/comptime/comptime_generic_instances.ax` (new, `18145 7 41 12`): `size_of<T>` through `sz<u8>` / `sz<u64>`, `Vec<u8>`
  sum with the real stride, generic `ident`, trait dispatch through a generic impl (`impl<T: Shape> Shape for Pair<T>`), the same
  generic function with two different types in one evaluation. Before the fix `sz<u8>()` returned 8 and the trait calls
  returned another type's impl.
- Also checked by hand: a trait default method (`twice` calling `self.id()`) called directly and through a generic function with
  two implementing types gives 444 (correct).

Verification (snapshot `build-snap-T552`, HEAD c2829c14 + the task change set): seeded O1 chain OK, FIXED-POINT (O1) OK
(axiomc2 == axiomc3), STAGE0-GUARD OK. `axtest comptime/`: TOTAL 72, PASS 71, FAIL 0, SKIP 1 (axiom0-internal
`ui/comptime/static_err.ax`), WEAK-NATIVE 0. Gate (`taskgate.py`): see the end of this section.

Open question decided without asking: default trait methods and `dyn` calls were not given a special path - the first already
works through the per-impl instance, the second is not reachable from a comptime fn. A generic case that nothing can resolve
ends in the diagnostic above rather than a value.

Gate (`taskgate.py --task T552`, snapshot compiler, `-j 2`, `--timeout-scale 3`): planned 888 ids (own 18, affected 846, smoke 36,
43 under selfhost/): 885 PASS, 3 SKIP (axiom0-internal: `selfhost/drop/drop_oracle.test`, `unit/diag/diag_unit.test`,
`mir/build/ice_unhandled.test`), 0 FAIL. `python tools/archcheck.py`: 278 files scanned, 0 violations.

STATUS: COMPLETE round=1
