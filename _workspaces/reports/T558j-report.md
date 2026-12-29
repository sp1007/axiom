# T558j report — Closures in trait default methods

## Summary

A closure inside a trait default method is now specialised per implementing
type, exactly like the method body itself. The generic-callee case drops the
right value once, the pre-existing-instances case no longer runs another
type's instance, and a closure calling a trait method on `self` binds to the
implementing type's impl in interp, native and native-O1.

## Root cause

`finish_closure_item` tied a closure to its enclosing generics through the
closure type's generic arguments. `Self` is not a generic parameter of the
trait or the method, so a closure in a default method of a non-generic trait
had zero closure arguments: no mono instance was created per implementing
type, the shared body was built once with `Self` unresolved, generic callees
stayed undefined (`AX_LINK_UNDEFINED_SYMBOL: show`), trait-method calls stayed
unbound (`AX_LINK_UNDEFINED_SYMBOL: base`, `unresolved function call` in
interp), and drop glue for `Self` was missing or taken from another type's
instance.

## Fix (one mechanism)

- `compiler/types/check/exprs.ax`: a closure in a trait default method carries
  `Self` as one extra last closure argument (the Self parameter type,
  param index `0xFFFFFF00`), after any impl/fn generic arguments, whose
  indices are unchanged. Substituting the closure type in a default-method
  instance replaces it with the implementing type, so the existing closure
  mono machinery creates one instance per implementing type. The closure item
  records the trait and the Self type under tag 2. The T558a copy-scope
  recording is preserved.
- `compiler/mir/builder.ax`:
  - `mb_closure_is_trait_default` recognises such a closure by its tag-2 Self
    parameter type (a generic impl closure's tag-2 type is e.g. `W<T>`).
  - When an instance is bound, the clone item gets tag-2 entries pointing at
    the trait and the concrete implementing type, so building the clone runs
    `mb_instantiate_default` on the closure body like a default method.
  - Building the original item with instance arguments (worklist scan) derives
    the implementing type from the last substitution argument.
  - The shared body is never seeded as a non-generic function, and
    `mir_build_fn` returns no body for it when no instance exists yet, so it
    is never scanned into the mono engine. (Scanning the shared body created
    an empty instance of the trait member `base`, which was the remaining
    native link error after the first fix round.)

New pointer bindings are annotated (axiom0 lesson from T534d).

## Tests

New `tests/run/closure_default_method/` (interp, native, native-O1 each):

- `generic_callee.ax` — the task program: `i64`, `W<i32>`, `W<R>`; `R`
  dropped exactly once.
- `existing_instances.ax` — point 1: callee instances for both types already
  exist; `W<i32>` closure does not drop, `W<R>` closure drops once.
- `trait_method_call.ax` — point 2: closure calls `self.base()`; A/B bind to
  their own impls, C's override wins.
- `nested_and_view.ax` — nested closure, by-view capture of `self`, two
  implementing types of different sizes.
- `copy_value.ax` — by-value capture under a `Copy` supertrait, called twice.
- `passed_and_generic_method.ax` — closure passed to `apply<F: Fn>`, and a
  closure in a default method with its own type parameter.
- `supertrait_and_assoc.ax` — subtrait default closure calling a supertrait
  method, associated type present.
- `xmod/` — trait and default method in another module, impls in `main`.

At HEAD (`fc5721c6`) `generic_callee.ax` prints no `drop 7` in interp and
`trait_method_call.ax` fails to link with `AX_LINK_UNDEFINED_SYMBOL: base`;
both pass now in all three modes.

Results in snapshot `build-snap-T558j` (`-j2`):

- `axtest closure_default_method`: TOTAL 24 PASS 24 FAIL 0.
- `axtest run/closure run/copy_generic run/assoc_projection
  parity/trait_default run/generic_impl_mono comptime/qa_t552`:
  TOTAL 544 PASS 532 FAIL 0 SKIP 12 (windows-only).
- `axtest --smoke`: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only).
- `tools/archcheck.py`: 511 files scanned, 0 violations.
- `tools/build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 `b36a5a144c38ac934bbad2efc12fb2fc85532295aa4e3f721bde4c7d58a7ef64`.

## Fix round 1 (QA FAIL: multi-word by-value `Self`)

QA found silent wrong code: a 16-byte implementing type `S { y: i64, z: i64 }`
captured by value through a default-method closure dropped as `dropS 9 0` in
interp and with a garbage first field in native, instead of `dropS 9 123`;
the same program without the closure was correct, and plain/generic-fn
closures capturing `S` were correct.

Root cause: the mono clone of the closure kept parameter and item types that
still mention `Self` — generic substitution does not map the Self parameter —
while the MIR builder resolved them through `self_ty_v` when building the
body, so the body, closure type and env were all correctly sized. Callers
that read the clone's types raw sized the capture as one word: interp's
closure-call capture copy (`prepare_call_args_from_term` reads the callee's
parameter types) and the native closure ABI truncated the value. The shared
body was also still built for checking with `Self` unresolved; that build is
now skipped entirely (no body), matching generic fns' never-collect rule.

Fix, all in `compiler/mir/builder.ax`: when an instance of a trait-default
closure is bound, pin the clone's parameter types and item type to the
implementing type via `subst_ty_self` (new imports `thir_set_item_type`,
`thir_set_param_type`; pointer binding `cp: *mut HirParam` annotated), and
`mir_build_fn` returns null for the shared trait-default closure body when no
instance exists.

Pinned by `tests/run/closure_default_method/multiword_self.ax`: direct `S`
impl and wrapped `W<S>` generic impl, expected `show / dropS 9 123` twice
then `end`, in interp, native and native-O1. QA's repro now prints
`show / dropS 9 123 / end` in all three modes.

Results in snapshot `build-snap-T558j` after the fix:

- `axtest closure_default_method`: TOTAL 27 PASS 27 FAIL 0.
- `axtest run/closure run/copy_generic run/assoc_projection
  parity/trait_default run/generic_impl_mono comptime/qa_t552`:
  TOTAL 547 PASS 535 FAIL 0 SKIP 12 (windows-only).
- `axtest --smoke`: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only).
- `tools/archcheck.py`: 511 files scanned, 0 violations.
- `tools/build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 `b0b0e1c92767f73550c94f878e51d761db7822629f288220f5297eea374bccaf`.

## Pre-existing limits found while covering the scope (not closure-specific)

Each was verified to fail the same way without any closure in a default
method, so they are separate bugs, not regressions or silent wrong code from
this change; all fail with a compile/link error, never another instance:

- Async trait default methods do not work at all yet: even a constant async
  default body gives `AX_VERIFY_CALL_SIGNATURE` in interp and
  `AX_LINK_UNDEFINED_SYMBOL: poll` in native. Async inherent methods with
  closures work. Needs its own task (async lowering is outside this task's
  paths).
- A generic trait's default method cannot call its own trait method
  (`AX_TYPE_UNKNOWN` on `self.val()`), with or without a closure.
- `self.get()` where `get` returns `Self.Item` cannot be used with operators
  in a default body; this is the already-tracked T599.
- Calling a by-value trait method on a by-value captured `self` moves the
  capture even under a `Copy` supertrait (`AX_MOVE_USE_AFTER_MOVE`, a clear
  compile error). By-view calls and plain reads of the capture work.
- No returned-closure form (`impl Fn` / `-> Fn`) exists in the test corpus;
  closures passed on to a generic function are covered instead.

## Files changed

- compiler/mir/builder.ax
- compiler/types/check/exprs.ax
- tests/run/closure_default_method/copy_value.ax
- tests/run/closure_default_method/existing_instances.ax
- tests/run/closure_default_method/generic_callee.ax
- tests/run/closure_default_method/multiword_self.ax
- tests/run/closure_default_method/nested_and_view.ax
- tests/run/closure_default_method/passed_and_generic_method.ax
- tests/run/closure_default_method/supertrait_and_assoc.ax
- tests/run/closure_default_method/trait_method_call.ax
- tests/run/closure_default_method/xmod/axiom.toml
- tests/run/closure_default_method/xmod/src/lib.ax
- tests/run/closure_default_method/xmod/src/main.ax

STATUS: COMPLETE round=1
