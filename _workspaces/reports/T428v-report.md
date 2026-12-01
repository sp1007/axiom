# T428v report - std.fs is importable next to any other std module

Task: `_workspaces/tasks/doing/T428v-fix-std-fs-import-with-other-std-modules.md` (attempt 1, round 0).

## Root cause

The hypothesis in the task (module `std.fs` vs directory namespace `std/fs/`) is wrong: the resolver behaves as
specified. `std/fs/fs.ax` (T074b) had never been compiled by anything: no test imported it (`tests/std/fs/*` call
`std.core.host.*` directly, `tests/std/async/io/*` import only `std.fs.async_file`). The first program that pulls it in
hits a stack of independent defects, all inside `std/fs/fs.ax`:

| # | Symptom (minimised: `use std.fs.exists` + `fn main() -> i32 { if exists("x") { 1 } else { 0 } }`) | Cause in fs.ax |
|---|---|---|
| 1 | `AX_NAME_DUPLICATE` at `fs.ax:6,7,12` (`use std.core.host.read` / `write` / `metadata`) | the module imports the host `read`/`write`/`metadata` and also declares `pub fn read` / `write` / `metadata` |
| 2 | `AX_NAME_UNRESOLVED_IMPORT` at `fs.ax:35,37,39` + `AX_NAME_UNRESOLVED` for `string_push_byte` | `std.text.string` has no `string_push_byte`, `string_from_str`, `string_as_str`; `String` has no `.as_str()` |
| 3 | `AX_CONC_VIEW_NOT_SHARE` at the call `join(path, ...)` | the concurrency checker classifies every callee named `join` as a scoped-spawn join (name table in `compiler/own/unsafe.ax`, `conc_is_scoped_spawn_call_name` / `conc_def_is_free_spawn_fn`), so `std.path.join(Str, Str)` is rejected |
| 4 | `AX_TYPE_MISMATCH` at `len(p)` / `create_dir_all(p)` | `std.path.parent` returns `Option<String>`, fs.ax used the result as `Str` |
| 5 | `AX_VERIFY_*` ("index projection on non-indexable type", call argument mismatch) in `run`/`build` | `Str` indexing `a[i]` and `Str` -> `view<[u8]>` argument coercion are accepted by `check` but not lowered to MIR |
| 6 | `AX_MOVE_USE_AFTER_MOVE` (`exists(path)` then `metadata(path)`; `match e` then `Err(e)`; `mut_view` `w` passed twice) | `Str` is deliberately not Copy (`type_is_copy`: `TY_STR` is false); `FsError` has a non-Copy payload enum; `mut_view` params must be re-borrowed with `mut_view(*w)` |
| 7 | `AX_UNSAFE_INTERP_UB` pointer arithmetic outside allocation (`write`) | `*(address_of(bytes) as *const *const u8)` is not the data pointer of a `view<[u8]>` in the interpreter |
| 8 | `AX_UNSAFE_INTERP_UB` use after free in `String` drop (`read_dir` sort, `remove_dir_all`) | `let entry = unsafe { *(entries.ptr + i) }` copies a `DirEntry` (two `String`s) out of the Vec, so both copy and Vec drop free it |
| 9 | `AX_CAP_OUTLIVES_OWNER` | `view(unsafe { (*e).name })` views a temporary |

## Rule applied

Per `spec/diagnostics.md` (`AX_NAME_DUPLICATE`: "name defined twice in one scope") and SPEC-102 section on
`organize_imports` ("if two candidate imports in scope would introduce a conflicting binding name (`AX_NAME_DUPLICATE`)
... preserve explicit aliasing `use pkg.mod.Item as ModItem`"), an import and an item of the same name in one module
are a duplicate, and the remedy is an explicit alias. The resolver already does exactly that (`std/process/process.ax`
uses `use std.core.host.exit as host_exit` for the same reason). So the fix is on the std side, as the task prescribes
("the std side if the resolver behaves as specified"). No resolver change was needed or made.

## Change (only `std/fs/fs.ax`)

- `use std.core.host.read/write/metadata as host_read/host_write/host_metadata` (+ call sites).
- Dropped the three non-existent `std.text.string` imports; local helpers `fs_string_as_str(view<String>) -> Str`,
  `fs_str_at(ptr, len) -> Str` (a fresh `Str`, since `Str` is not Copy), `fs_entry_name/path(*const DirEntry) -> Str`.
- `std.path.join` replaced by a local `fs_join_entry` (defect 3); `std.path.parent` used through a `view<[u8]>`
  reinterpretation of the `Str` and its `String` result converted with `fs_string_as_str`.
- `str_cmp`, `fs_join_entry`, `parent` read bytes through a `view<[u8]>` obtained from the `Str` (the established idiom of
  `std/meta_effects/mod.ax`, `std/pkg/lockfile/mod.ax`).
- `write` stages the bytes in a heap buffer instead of reading a pointer out of a `view<[u8]>`.
- `read_dir` / `remove_dir_all` no longer copy `DirEntry` values out of the Vec (pointer access only).
- `create_dir_all`, `remove_dir_all`: a path needed twice is rebuilt with `fs_str_at`; `FsError` is `@derive(Copy)`;
  `binary_writer_*` re-borrow `mut_view(*w)`.

## Follow-ups (outside this task's locks)

1. `compiler/own/unsafe.ax` classifies calls by callee name (`join`, ...): a user fn or `std.path.join` named `join`
   taking views is reported as `AX_CONC_VIEW_NOT_SHARE`. The std side avoids the name; the checker should resolve the
   callee symbol instead of the name for non-std defs (`conc_def_is_free_spawn_fn` also keys on the name for std defs).
2. typeck lets `Str` indexing and `Str` -> `view<[u8]>` coercion through; the MIR verifier then reports them with internal
   codes (`AX_VERIFY_TYPE_MISMATCH` "index projection on non-indexable type", `AX_VERIFY_CALL_SIGNATURE`) instead of a type error
   (wording corrected after QA round 0).
3. `std.path.parent/file_name/extension/normalize` emit `AX_NAME_SHADOW_MODULE` warnings (parameter named `path` in a
   module that is also a name); `std.text.string` lacks `as_str`.

## Tests

`tests/modules/std_fs_import/` (each runs interp + native + native-O1, exact stdout, exit 0):
- `fs_alone.ax` - `use std.fs.exists/is_dir/is_file` only.
- `fs_with_std.ax` - `std.fs.exists` with `std.io`, `std.env`, `std.text.string`, `std.core.*`.
- `fs_with_async_file.ax` - `std.fs.exists` with `std.fs.async_file.AsyncFile` (+ `std.asyn.executor`).
- `fs_read_dir_run.ax` - create_dir_all (nested), write, read, binary writer, read_dir (sorted names), remove_dir_all.

## Results

Compiler under test: `build-T428v/axiomc.exe` (`python tools/build_axiomc.py --out build-T428v`), tests with `-j 2`. The
build holds the stage-2 fixed point (`FIXED-POINT (O1) OK`, sha256 87048a1c..., `STAGE0-GUARD OK`); no compiler source
was changed by this task. The main tree also holds T428t's uncommitted `compiler/interp/*` edits, which are in this build;
no failure below comes from them.

| Run | Result |
|---|---|
| `axtest modules/std_fs_import` (new tests, interp + native + native-O1; run earlier with the T428t axiomc) | 12/12 PASS |
| `axtest modules/ resolve/ ui/resolve/` (build-T428v) | TOTAL 129 PASS 129 FAIL 0 |
| `axtest std/` (`tests/std/**`, build-T428v) | TOTAL 689 PASS 682 FAIL 0 XFAIL 7 (the 7 XFAIL are pre-existing declared expected failures) |
| `taskgate --task T428v --changed @_workspaces/T428v_changed.txt` | STILL RUNNING when this report was written (started 10:25, log `_workspaces/T428v_taskgate.log` is written only at the end); the QA gate will run it in the snapshot anyway |
| stage-2 fixed point | holds |

Before the fix `use std.fs.exists` alone gave 3x `AX_NAME_DUPLICATE`, 3x `AX_NAME_UNRESOLVED_IMPORT` and
`AX_NAME_UNRESOLVED`; after it `check` is clean and `run` passes in interp, native and native-O1.

## Round 1

QA verdict FAIL round=0 (`_workspaces/T428v-qa.md`), one blocking finding.

**F1 - `read_dir` sort corrupted the Vec.** The selection sort swapped two `DirEntry` values with
`ptr_copy_nonoverlapping<u8>(.., 64)` but a `DirEntry` is two `String`s = 48 bytes, so each swap read/wrote 16 bytes of the
neighbour (interp `AX_UNSAFE_INTERP_UB`, native `0xC0000374`). My `fs_read_dir_run.ax` never swapped because its names were
already in byte order - a gap in my round-0 test; QA's `qa_fs_readdir_sort.ax` (c, a, B, d) covers it.

Fix (`std/fs/fs.ax` only): the swap now exchanges the two whole elements byte by byte over `size_of<DirEntry>()`
(`@intrinsic fn size_of<T>()` declared next to `address_of`), with no temp buffer and no overlap; the now-unused
`ptr_copy_nonoverlapping` declaration is removed. Grep of `fs.ax` for other hard-coded element sizes: the only `64`s were
this swap; the remaining literals (`512` name buffer, `[2]u64` metadata out-array, `4096` writer capacity) are buffer sizes,
not element sizes.

Results (compiler `build-T428v/axiomc.exe`, rebuilt after the fix, `-j 2`, taskgate not run in the main tree):

| Run | Result |
|---|---|
| `axtest --no-cache modules/std_fs_import` (6 files x interp/native/native-O1, incl. `qa_fs_api.ax`, `qa_fs_readdir_sort.ax`) | TOTAL 18 PASS 18 FAIL 0, WEAK-NATIVE 0 |
| `axtest modules/ resolve/ ui/resolve/ std/` | TOTAL 824 PASS 817 FAIL 0 XFAIL 7 (pre-existing declared XFAIL) |
| `build_axiomc.py --out build-T428v` | `FIXED-POINT (O1) OK` sha256 42a519d7..., `STAGE0-GUARD OK` |

Note: `std/fs/fs.ax` is an input of the axiomc build (the size changed 9607168 -> 9607680 and the build log lists
`std/fs/fs.ax` among the changed sources), so the rebuild was needed, not just formality. The log also lists
`compiler/types/typeck.ax` as a changed source: that is another task's uncommitted edit in the shared tree, not mine.

## Files changed
- std/fs/fs.ax
- tests/modules/std_fs_import/fs_alone.ax
- tests/modules/std_fs_import/fs_with_std.ax
- tests/modules/std_fs_import/fs_with_async_file.ax
- tests/modules/std_fs_import/fs_read_dir_run.ax
- tests/modules/std_fs_import/qa_fs_api.ax
- tests/modules/std_fs_import/qa_fs_readdir_sort.ax

STATUS: COMPLETE round=1
