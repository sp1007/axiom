# T428u report — `std.alloc.vec` constructors are generic over every `T`

## Root cause
`std/alloc/vec.ax` wrote the generic arguments of `Vec` / `Option` only in the struct header and the `impl`; every
function used the bare name: `-> Vec`, `Vec { .. }`, `view<Vec>`, `mut_view<Vec>`, `-> Option`. With an element type
such as a user struct or `std.text.string.String` the bare `Vec` is not unified with `Vec<S>` and typeck reports
`AX_TYPE_MISMATCH` inside the generic body (`vec.ax:44`, `:53`, `:62`, `:121`, `:126`, `:133`, `:138` before the fix;
the report of T428l named `:53`/`:62`), plus `AX_TYPE_UNKNOWN` for `Option.None`. For `i32` the checker happened to
accept the bare form, which is why the old tests did not notice.

## Change
`std/alloc/vec.ax` only: every bare use in a signature or constructor now carries its arguments — `impl<T> Drop for
Vec<T>` (`self: mut_view<Vec<T>>`), `vec_new`/`vec_with_capacity` (`-> Vec<T>`, `Vec<T> { .. }`), all `view<Vec<T>>` /
`mut_view<Vec<T>>` parameters, and `vec_pop -> Option<T>`. No behavioural change.

## Tests (`tests/std/alloc/vec_generic_struct/`, `modes: interp native`, exact `// stdout:`)
- `user_struct.ax` — user struct with a counting `Drop`: `vec_new`/`vec_with_capacity`/push/get/pop/`vec_is_empty`,
  growth 4 -> 8 -> 16 by move; every element dropped exactly once (live=1 after the popped item, final=12).
- `string_elems.ax` — `std.text.string.String` elements: push (incl. growth from capacity 2 and an empty String),
  get, `vec_set` (drops the replaced String), pop, `vec_clear`; a clean interp run proves no double free.
- `i32_elems.ax` — `i32` still works: `vec_new`, `vec_with_capacity`, `vec_reserve`, push/get/get_mut/set/pop, out-of-range
  `vec_set`.

The tests fail on HEAD's `vec.ax` (verified with a copy of `std/` carrying the old file: AX_TYPE_MISMATCH at
`vec.ax:44/53/62/121/126`, `AX_TYPE_UNKNOWN` at `:133`; `string_elems` AX_TYPE_MISMATCH at `:138`).

## Results (build `build-T428u`, `-j 2`, shared machine)
| Check | Result |
|---|---|
| `tools/build_axiomc.py --out build-T428u` | OK, fixed point O1 sha256(axiomc2_O1) == sha256(axiomc3_O1) == dad109a8…93d (seeded B==C); stage0 guard OK |
| `vec_generic_struct` x {interp, native, native-O1} (axiomc, `--no-cache`) | 9/9 PASS, WEAK-NATIVE 0 |
| `taskgate --task T428u --changed @…` (own tests + affected by `std/alloc/vec.ax` + smoke + archcheck) | TOTAL 951, PASS 948, SKIP 2, FAIL 1; archcheck clean; smoke OK |
| the 1 failure `run/async/oracle_aio_wait/qa_deadlock_after_sibling_finished.ax [interp]` | not T428u: it is a test of the concurrent task T428s (uncommitted in the main tree, it exercises the uncommitted `compiler/interp` change); no `std.alloc`/vec use; re-run alone with the same compiler: PASS |

I did not run every id under `tests/std/**` (686) and `tests/run/**` (3769) in full: the taskgate scope above already
contains all tests that load `std/alloc/vec.ax` (grep-affected) plus the smoke sample, and the machine was shared with
another gate.

## Follow-ups
1. (std, other owner) Bare generic names remain in `std/alloc/box.ax` (`box_new<T> -> Box`, `Box { ptr: p }`,
   `view<Box>`/`mut_view<Box>` in `box_into_raw`, `box_from_raw`, `box_as_ptr`, `box_as_mut_ptr`, `Drop`) and in the
   module-local `Vec` of `std/process/process.ax` (`-> Vec`, `Vec { .. }`, `mut_view<Vec>`; it works there for `String`
   only because the callers do not trip the checker). Same fix: write `<T>`. Replacing `process`'s local `Vec` by
   `std.alloc.vec.Vec` is now unblocked.
2. (semantics, typeck) A bare generic struct name in a type position of a generic fn (`-> Vec`, `view<Vec>`,
   `-> Option`) is neither inferred nor rejected with a clear diagnostic: the error surfaces deep inside the body at the
   instantiation (`AX_TYPE_MISMATCH` / `AX_TYPE_UNKNOWN` at `std/alloc/vec.ax`), and for some element types
   (`i32`) it is silently accepted. Repro: `git show HEAD:std/alloc/vec.ax` as `std/alloc/vec.ax`, then
   `tests/std/alloc/vec_generic_struct/user_struct.ax` with `axiomc run`. Small standalone repros
   (`struct W<T>`, `fn mk<T>() -> W { W { p: 0 as *mut T, n: 0 } }`, with/without `Drop`) were accepted, so the trigger
   needs more context (the `Option` return, `*p = val` through `v.ptr + v.len`); the minimal form is not found yet. The
   expected behaviour is either "AX_TYPE_GENERIC_ARGS_MISSING at the signature" or inference, never a mismatch inside
   the body. Do not edit `compiler/types` from this task.

## Files changed
- std/alloc/vec.ax
- tests/std/alloc/vec_generic_struct/user_struct.ax
- tests/std/alloc/vec_generic_struct/string_elems.ax
- tests/std/alloc/vec_generic_struct/i32_elems.ax
- _workspaces/reports/T428u-report.md

STATUS: COMPLETE round=0
