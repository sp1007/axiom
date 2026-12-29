# T588b report — `impl Drop for` an enum is called

## Summary
An enum destructor now runs exactly like a struct destructor: first, then the payload of
the active variant, on every way to a drop. An enum with a destructor always needs drop,
also when no variant payload does. Moving a non-Copy payload out of such an enum by a
pattern is refused with `AX_MOVE_OUT_OF_PLACE` and help `match view(e)`. Enums without the
impl (`Option`, `Result`, ...) keep their existing code paths: the destructor lookup simply
misses and no instance is created.

## Changes
- `compiler/types/check/items.ax`: a language `impl Drop` for an enum is indexed in
  `thir.expr_methods` (type key and definition key) exactly like a struct destructor, so
  drop elaboration, ownership guards and mono resolve it directly. `@derive(Copy)` with
  `impl Drop` was already refused for enums by `tc_check_derive_copy_with_drop` (T454c);
  a UI test pins it for a Copy-payload enum.
- `compiler/mir/drop.ax`: `mir_type_needs_drop_cached` answers true for an enum with a
  destructor before scanning payloads; `drop_expand_block` looks the destructor up for
  enums and wraps the variant payload drops with it, so it runs first; an enum with a
  destructor is one leaf of the partial-move flag tree (`drop_sub_is_leaf_type`,
  `drop_enum_sub_leaves`), like a struct with one. This covers end of scope, early exit,
  assignment, array elements, struct fields, payloads of other enums, `Box`, `Vec`,
  closure captures, async frames, `drop_in_place` and unwinding cleanup, which all reach
  drop elaboration through `needs_drop` and drop terminators.
- `compiler/mir/lower/mono.ax`: `mb_instantiate_drop_for_ty` accepts enums and the drop
  instance scan instantiates an enum's own destructor (generic enum) before its payload
  types, so a generic `impl<T> Drop for E<T>` runs as the concrete clone.
- `compiler/own/init.ax`: moving a non-Copy payload (or a part of one) out of an enum with
  a destructor is refused (`AX_MOVE_OUT_OF_PLACE`, help `match view(e)`), in both the exact
  solver (`own_do_move`) and the 1-bit fast path that decides whether the exact solver
  runs (`own_bits_do_move`, `own_bits_use_and_move`). Payloads behind a view, a raw
  pointer or an index keep their existing rules; a Copy payload may still be bound. The
  drop-reads-view guard (`own_drop_reads_view_in`, `own_drop_body_reads_view`,
  `own_guard_leaves`) treats an enum destructor like a struct one, including a view in a
  variant payload.

## Tests
- `tests/run/enum_drop/basic.ax`: `needs_drop` for a plain and a generic enum; scope end,
  unit variant, Copy payload binding, early return, assignment, array, struct field,
  payload of another enum, generic enum (droppable and unit), closure capture,
  `drop_in_place` direct and through a generic `kill<T>`; exact stdout, destructor before
  payload, each value once (interp, native, native-O1).
- `tests/run/enum_drop/containers.ax`: `Box<E>` and `Vec<E>`.
- `tests/run/enum_drop/async_frame.ax`: enum held across a suspension, dropped once on
  cancellation; completed async path.
- `tests/run/enum_drop/unwind.ax`: `--panic unwind` with `catch_unwind`, interp leg
  (native `--panic unwind` is Windows-only today; x86_64-linux supports `--panic abort`
  only, so the native legs would need a `tests/windows-only.list` entry, outside this
  task's paths).
- `tests/ui/enum_drop/move_payload_match.ax`, `move_payload_if_let.ax`,
  `move_payload_let_else.ax`: payload moved out by `match`, `if let` and `let ... else`
  (one file each: the ownership check stops after the first body with an error).
- `tests/ui/enum_drop/derive_copy_with_drop.ax`: `@derive(Copy)` with `impl Drop`.

## Verification (Linux, python3, -j2)
- `python3 tools/build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`, sha256
  `0ec1e02c582b9a3e...`, peak about 859 MB. (The memory guard was given
  `AXIOM_AVAILABLE_RAM_MB=8192`; free RAM on this VM reads about 226 MB and each heavy
  stage otherwise waits out its 10-minute poll before proceeding.)
- `axtest.py enum_drop -j 2 --no-cache`: TOTAL 17, PASS 17, FAIL 0, WEAK-NATIVE 0.
- Affected groups `run/drop run/drop_in_place_glue ui/copy_drop ui/drop run/enum ui/enum
  run/closure_default_method ui/trait_default_own ui/match_view run/read_only_writes
  ui/read_only_writes`: TOTAL 436, PASS 432, FAIL 0, SKIP 4 (WEAK-NATIVE 6, pre-existing
  in those groups; the new tests contribute 0).
- `run/async/cancellation_drop run/async/drop_flags_across_await run/box_typed
  run/catch_unwind_box ui/pattern_multi_binding run/derive_bodies ui/derive
  run/copy_generic ui/copy_generic`: TOTAL 313, PASS 285, FAIL 0, SKIP 28.
- Smoke: TOTAL 58, PASS 53, FAIL 0, SKIP 5. `tools/archcheck.py`: 511 files, 0
  violations. `harness_check.py`: HARNESS OK.
- Snapshot `build-snap-T588b` created for QA (HEAD e4295da + 12 changed files).
- Adversarial probes (not committed): `match view(e)` reads the payload and the enum
  still drops once at scope end, destructor reading the payload id; `Option<G>` payload
  move still allowed; a generic `GE<T>` payload move is refused in the generic body.

## Files changed
- compiler/mir/drop.ax
- compiler/mir/lower/mono.ax
- compiler/own/init.ax
- compiler/types/check/items.ax
- tests/run/enum_drop/async_frame.ax
- tests/run/enum_drop/basic.ax
- tests/run/enum_drop/containers.ax
- tests/run/enum_drop/unwind.ax
- tests/ui/enum_drop/derive_copy_with_drop.ax
- tests/ui/enum_drop/move_payload_if_let.ax
- tests/ui/enum_drop/move_payload_let_else.ax
- tests/ui/enum_drop/move_payload_match.ax

STATUS: COMPLETE round=0
