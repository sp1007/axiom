# T428l report - std has exactly one owned-text `String`

## Summary
`std.io`, `std.env`, `std.process` and `std.text.utf16` no longer declare their own `pub struct String`, its `Drop`
impl or its helper functions. They `use std.text.string.String` (+ `string_new`, `string_with_capacity`,
`string_push_char` as needed), so `grep -rn "pub struct String" std/` finds exactly one definition
(`std/text/string.ax:13`). Public function signatures of the four modules are unchanged (the type name stays `String`).

Changes per file:
- `std/text/string.ax`: gained the two helpers that existed only in a duplicate: `string_free(s: mut_view<String>)`
  (was `std.text.utf16.string_free`; safe next to `Drop` because it zeroes the fields) and `string_as_ptr` /
  `String.as_ptr` (was `std.text.utf16.String.as_ptr`).
- `std/io/io.ax`, `std/env/env.ax`: local struct, `Drop`, `string_new`, `string_with_capacity` removed; imports added;
  unused `heap_alloc` / `heap_free` imports removed.
- `std/process/process.ax`: same String removal. Also fixed `vec_push` of its own `Vec<T>` (see Decisions 2).
- `std/text/utf16/utf16.ax`: local `String`, `string_free`, `string_new`, `string_with_capacity`,
  `string_push_char`, the unchecked `string_push_bytes` (never called inside the module; the checked
  `std.text.string.string_push_bytes` replaces it) and `impl String` removed; imports `String`,
  `string_with_capacity`, `string_push_char` from `std.text.string`. Layering holds: `std.text.string` imports only
  `std.core.*` and `std.text.utf8`; none of the four modules is imported by it.
- Callers: no code under `std/` or `compiler/` used a removed copy (grep). Three T428g tests named `std.io.String`
  and were updated to `std.text.string.String`; `both_std_strings.ax` now has one type (stdout unchanged).
- `tests/modules/std_on_demand/dep_file.golden`: `use std.process.exit` now also loads `std/text/string.ax` and
  `std/text/utf8.ax` (the process module imports the one String); golden and its comment updated (a hand-written
  expectation, not a generated bundle).

## Decisions (architect: ADR candidates)
1. **utf16 `String` now has `Drop`.** It had none (callers had to call `string_free`). With one `String` the owner drops
   it; `string_free` stays available in `std.text.string` and is idempotent.
2. **`std.process.vec_push` double free (pre-existing, found by the new test).** `args()` returned a `Vec<String>`
   whose `vec_push` copied the value with `ptr_copy_nonoverlapping(address_of(val), dst, 1)` and then still dropped
   the parameter, so every `String` was freed twice (interpreter: AX_UNSAFE_INTERP_UB use-after-free; native:
   0xC0000374 heap corruption). Reproduced on HEAD std. Fixed by `*dst = val` (a move, as in `std.alloc.vec`). I did
   not replace the module-local `Vec` by `std.alloc.vec.Vec`: `vec_with_capacity<S>` for any struct `S` fails today
   with AX_TYPE_MISMATCH inside `std/alloc/vec.ax` (see Follow-ups 2).
3. **Test split.** The interpreter cannot yet hand a string-literal address to a host intrinsic: every `Str`-taking
   entry point of std.io / std.env (`println`, `read_to_string`, `env.var`) stops with AX_UNSAFE_INTERP_UB under the
   MIR interpreter at HEAD and at this change. So `tests/std/text/single_string_type/one_string_type.ax`
   (`modes: interp native`) runs process args/exe_path and utf16 decoding and *type-checks* the std.io / std.env
   String (`io_string`, `env_string`, `env_option` return `std.text.string.String`; if the types differed the file
   would not compile), while the runtime half is `one_string_type_io_env.ax` with `// modes: native` and the reason in
   its header. This is the only way to cover both under the current interpreter; Follow-ups 1 asks for the fix, after
   which that file can become `interp native`.

## Tests
New, in `tests/std/text/single_string_type/`:
- `one_string_type.ax` (interp, native, native-O1): exact `// stdout: OK single String: arg=9/8 exe>0 utf16=9 joined=27 eq=111 lossy=1`.
- `one_string_type_io_env.ax` (native, native-O1): file written/read by std.io (22 bytes / 17 chars), `std.env.var`
  (14/10), process arg (9/8), exe path, utf16 decode, all passed to the same `std.text.string` functions.
Both PASS, WEAK-NATIVE 0.

Verification (all in `build-snap-T428l`, `axiomc2.exe` built by `tools/build_axiomc.py --out build`; the fixed point
holds: `FIXED-POINT (O1) OK`, `BUILD-AXIOMC OK`, sha `5aca36b3...` identical to the pre-change one, the compiler bundle
has no `use std.` line):
- `python tools/taskgate.py --task T428l --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --baseline ../_workspaces/baseline-failures.txt`
  (`_workspaces/T428l_taskgate.log`): own 5/5 PASS, affected 1016 ids (std 207, run 227, conformance 95, selfhost 106,
  ...), smoke 58/58, archcheck clean; total 1900 results: 1858 PASS, 2 FAIL, 33 SKIP, 7 XFAIL; WEAK-NATIVE 0 in
  own/changed tests.
- The 2 failures:
  1. `modules/std_on_demand/dep_file.test` - caused by this change (std.process now loads string/utf8); golden updated
     above; `axtest modules/std_on_demand` now 48/48 PASS.
  2. `selfhost/stage1/stage1_bootstrap.test` - **not caused by this change**: step 2 (`check --json` parity of axiom0 vs
     axiomc1) differs on `tests/ui/resolve/ui_tests.ax`, which imports no std module; that file was last edited by
     T428m (31b7dd49, adds a second `//~^ ERROR AX_NAME_UNRESOLVED` for generic arguments the frozen axiom0 does not
     bind). Reproduced alone in the snapshot (`_workspaces/T428l_stage1.log`). Needs a baseline line or a parity-test
     exclusion owned by the architect.

## Follow-ups
1. (semantics, interp) `std.io.println/print/read_to_string/write_string/file_open` and `std.env.var/get` fail under the
   MIR interpreter with AX_UNSAFE_INTERP_UB "pointer access to unmapped memory" on a string literal (repro:
   `use std.io.println; fn main() -> i32 { println("x"); 0 }` with `axiomc run`; native prints correctly). Fixing it lets
   `one_string_type_io_env.ax` be `interp native` (and std.io be tested in interp at all).
2. (semantics, typeck) `std.alloc.vec.vec_with_capacity<S>(4)` for any struct `S` (std `String` or a user struct) fails
   with AX_TYPE_MISMATCH at `std/alloc/vec.ax:53` and `:62` (bare `-> Vec` / `Vec { .. }` in a generic fn); `i32` works.
   Blocks removing the module-local `Vec` of `std.process` in favour of `std.alloc.vec.Vec`.
3. (architect) `selfhost/stage1/stage1_bootstrap.test` fails at HEAD after T428m (see above).
4. (architect/QA) `use std.fs...` together with other std modules in one program gives AX_NAME_DUPLICATE on the host
   imports of `std/fs/fs.ax` (lines 6-7); the new test avoids std.fs for that reason.
5. (harness) `taskctl snapshot` only copies lock-only files when they are listed in the report's `## Files changed`;
   this task's `paths:` has only the test directory, so the first snapshot silently omitted all std edits.

## Files changed
- std/io/io.ax
- std/env/env.ax
- std/process/process.ax
- std/text/utf16/utf16.ax
- std/text/string.ax
- tests/modules/std_on_demand/dep_file.golden
- tests/run/same_name_std_types/both_std_strings.ax
- tests/run/same_name_std_types/user_io_error_with_std_io.ax
- tests/run/same_name_std_types/user_string_with_std_io.ax
- tests/std/text/single_string_type/one_string_type.ax
- tests/std/text/single_string_type/one_string_type_io_env.ax
- _workspaces/reports/T428l-report.md

STATUS: COMPLETE round=0
