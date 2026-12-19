# T584 report — native `--panic unwind` image imported `Box.dll` for a `Box<T: Drop>` in an aggregate

## Root cause
Not in drop elaboration's aggregate-field expansion and not in LIR lowering, but in the **monomorphization scan
that instantiates drop glue** (`mb_scan_or_rewrite_calls` in `compiler/mir/builder.ax`).

- `drop_find_impl_fn_with_thir` (`compiler/mir/drop.ax`) resolves the destructor of a generic struct such as
  `Box<Tok>` through `thir.expr_methods[(ty << 1) | 1]`, an entry recorded by `mb_instantiate_drop_for_ty` when the
  mono scan sees the type. On a miss it falls back to the generic member of `impl<T> Drop for Box<T>`, whose symbol
  is the bare `Box$drop`.
- The mono scan only looked at the `drop` terminators that exist when it runs (plus the field/payload types reached
  from them). Under `--panic unwind`, `mir_drop_elaborate` step 4b later adds a cleanup `drop` for **every flagged
  local**, including temporaries that the normal path only moves: the `box_new(..)` result moved into a struct
  field (`Holder { b: box_new(..) }`), an `Option.Some(..)` payload, a tuple, an array, an enum payload or
  `vec_push`. Such a temporary carries its own interned `Box<Tok>` TypeId (in the repro `_2: type#103`, while the
  `Holder` field's `Box<Tok>` is a different id that was registered through `drop(_1)`), so its key was never
  recorded and its cleanup drop called `Box$drop`.
- `Box$drop` is undefined in the object; the PE linker treats an undefined `A$b` as an import `A.dll!b`, hence
  `DLL Name: Box.dll` and `STATUS_DLL_NOT_FOUND` (0xC0000135).
- Evidence (pre-fix stage-2 compiler): `--emit=mir` of the repro is identical with and without `--panic unwind`
  (the cleanup chain is added in elaboration); `nm` of the `--panic unwind` object shows one `U Box$drop` next to
  four `Box$drop_I2E` references, and the LIR shows the bare call in the cleanup block dropping `slot2` (the moved
  `box_new` temporary). Adding a normally dropped `let b2 = box_new(..)` does not help (that local has another
  TypeId), confirming that the miss is per type id of a cleanup-only local.
- Without `--panic unwind` no cleanup drop of a moved temporary exists, so the program was fine; the interpreter
  resolves the generic destructor at run time and was fine in both modes.

## Fix
`mb_scan_or_rewrite_calls` now, when `thir.interner.panic_strategy == TY_PANIC_UNWIND`, enqueues the drop
instances (`mb_enqueue_drop_insts_for_ty`, recursive through fields, payloads, arrays, closures) for the type of
every non-static/TLS/const local of the body, i.e. for exactly the set of locals that step 4b can give a cleanup
drop. The cleanup path then resolves to the same monomorphized glue (`Box$drop_I2E`) as the normal path. Abort mode
is unchanged (no extra instances, identical output; the compiler itself is built in abort mode, so the fixed point
is unaffected). No change was needed in `compiler/mir/drop.ax` or `compiler/lir`.

`compiler/mir/builder.ax` was moved from `locks:` to `paths:` in the task file front matter (allowed by the task
text) before the snapshot was taken.

## Tests
New in `tests/run/catch_unwind_box/` (all `// flags: --panic unwind`, exact `// stdout:` and `// exit: 0`, default
legs interp + native + native-O1, no `xfail` / `native-after`; outputs confirmed against the interpreter first):
- `box_nested_struct_option_unwind.ax` (required name): `Holder` with a `Box<Tok>` field and an
  `Option<Box<Tok>>` local, division by zero after both are built, reached through `catch_unwind`; then the same
  callee on the normal path.
- `box_in_struct_field_exit_zero.ax`: the minimal repro (stdout `drop\n`, exit 0).
- `box_in_tuple_array_enum_unwind.ax`: a `Box` in a tuple, in `[2]Box<Tok>`, in an enum payload, each with a later
  plain `Box` local, under a panic; prints the drop order (reverse declaration order of locals, field/index/payload
  order inside an aggregate).
- `vec_of_box_unwind.ax`: `Vec<Box<Tok>>` under a panic and on return (elements in index order).
- `moved_out_field_unwind.ax`: `let b = h.b;` then a panic; dropped once (`drops 2` after an unwinding and a normal
  call).
- `box_no_box_dll_unwind.test` + `box_no_box_dll_unwind_oracle.py`: builds the repro, the nested struct/Option program
  and the tuple/array/enum program with `--panic unwind` at -O0 and -O1, parses the PE32+ import directory, requires
  every imported DLL to be a known Windows system DLL and no `box.dll` bytes, then runs each image and compares exit
  code and stdout exactly.

Pre-fix (stage-2 compiler of HEAD 6e06fce + T778 WIP): every new `.ax` test passes in the interpreter with exactly
the expected stdout and fails natively with 0xC0000135; the oracle reports
`BOX-NO-BOX-DLL-UNWIND FAIL: box_in_struct_field_exit_zero-O0: non-system DLL import(s) ['Box.dll']`.

## Results (snapshot `build-snap-T584`, HEAD 6e06fce3 + the T584 change set)
- `python tools/build_axiomc.py --out build`: `STAGE1 OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`,
  `FIXED-POINT (O1) OK` (seeded B==C, sha256 af4f045b6c89...), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`. The stage-2
  binary is byte-identical to the cached seed: the compiler is built in abort mode, where the new code does nothing.
- `axtest.py --compiler build/axiomc.exe --no-cache -j 2 run/catch_unwind_box run/box_typed
  run/catch_unwind_host_intrinsic conformance/p13/e13_5_panic_unwinding run/drop` (prefix filter: `run/drop`,
  `run/drop_arm_scope`, `run/drop_in_place_glue`): **TOTAL 416 PASS 416 FAIL 0**, WEAK-NATIVE 0.
- `run/catch_unwind_box` alone (stage-2 compiler): TOTAL 34 PASS 34 (11 `.ax` x interp/native/native-O1 + the
  import-table oracle at -O0 and -O1, `BOX-NO-BOX-DLL-UNWIND ok`).
- Mutation proof: a temporary copy of `box_in_struct_field_exit_zero.ax` with `// stdout: dropX\n` (snapshot only,
  deleted afterwards) FAILS in all three legs (`[interp]`, `[native]`, `[native-O1]`: stdout differs at byte 4).

## Deviations / decisions
- `box_nested_struct_option_unwind.ax` prints `caught division by zero` (the panic message) instead of bare `caught`,
  and then runs the same callee on the normal path. This is strictly stronger than the stdout in the task text (it also
  checks the payload and the non-panicking drop order); the interpreter prints exactly this output.
- The fix lives in `compiler/mir/builder.ax` (moved from `locks:` to `paths:` in the task front matter); `drop.ax`,
  `compiler/lir` and `isel.ax` are untouched. Instantiating glue for every local type only under `--panic unwind` is a
  superset of what step 4b can need; an unused instance only costs code size in `--panic unwind` images, and
  abort-mode output is unchanged (the stage-2 compiler binary is byte-identical).
- Other modified files in the main tree (`compiler/diag/code.ax`, `compiler/driver/*`, `compiler/interp/interp.ax`,
  `compiler/own_mir_verify/session.ax`, `_workspaces/fullrun-state.json`) are not part of T584 and were left as is.

## Paths / locks needed
None beyond the current `paths:` (builder.ax already moved there).

## Files changed
- compiler/mir/builder.ax
- tests/run/catch_unwind_box/box_nested_struct_option_unwind.ax
- tests/run/catch_unwind_box/box_in_struct_field_exit_zero.ax
- tests/run/catch_unwind_box/box_in_tuple_array_enum_unwind.ax
- tests/run/catch_unwind_box/vec_of_box_unwind.ax
- tests/run/catch_unwind_box/moved_out_field_unwind.ax
- tests/run/catch_unwind_box/box_no_box_dll_unwind.test
- tests/run/catch_unwind_box/box_no_box_dll_unwind_oracle.py
- _workspaces/reports/T584-report.md

STATUS: COMPLETE round=0
