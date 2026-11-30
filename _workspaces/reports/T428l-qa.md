# T428l QA — std has exactly one owned-text `String`

## Round 0

Snapshot `build-snap-T428l` = HEAD b724186a + the task's change set (12 files) + 1 QA test, bundles regenerated
by `taskctl snapshot` (47 generators, 164 files, no BUNDLES FAILED).

### Build
- `cmake -S bootstrap/axiom0 -B build -G Ninja -DCMAKE_C_COMPILER=gcc && cmake --build build`: OK, 0 warnings
  (`_workspaces/T428l_qa_cmake.log`).
- `python tools/build_axiomc.py --out build` (`_workspaces/T428l_qa_axiomc3.log`): STAGE1 OK, seeded STAGE2/STAGE3 O1 OK,
  `FIXED-POINT (O1) OK` sha256 5aca36b3ac61a56f… (identical to the pre-change compiler; the compiler bundle has no
  `use std.`), STAGE0-GUARD OK, BUILD-AXIOMC OK.
- Environment note (not a task finding): my first two `build_axiomc.py` runs failed with
  `bootstrap: FAIL stage1 (axiom0 -> axiomc1) rc=3221225725` (0xC00000FD stack overflow), also on a clean HEAD worktree.
  Cause: running the standard gcc `cmake -S … -B build` step first left `CMAKE_BUILD_TYPE=Debug` in
  `build/CMakeCache.txt`; `build_axiomc.py` then reconfigured for clang but kept the Debug build type, and still wrote an
  `axiom0.exe.inputs.json` manifest that says `build_type: Release`. A Debug axiom0 (2 MB stack) overflows while compiling
  the compiler bundle. Deleting `build/CMakeCache.txt`, `build/CMakeFiles` and `axiom0.exe` and re-running fixed it. See
  Follow-up 3.

### Acceptance criteria
1. `grep -rn "pub struct String" std/` → exactly `std/text/string.ax:13`. PASS.
2. New tests in interp / native / native-O1, WEAK-NATIVE 0:
   `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --verbose std/text/single_string_type` →
   `TOTAL 8 PASS 8`: `one_string_type.ax` [interp, native, native-O1], `one_string_type_io_env.ax` [native, native-O1],
   `qa_drop_edges.ax` (QA) [interp, native, native-O1]; WEAK-NATIVE 0. PASS (for the native-only file, see the mode
   judgement below).
3. `tests/std/**`, `tests/run/**`, `tests/conformance/**` and the stage-2 fixed point: the taskgate affected set selected
   std 214, run 227 and conformance 95 ids (whole groups, through public-name references to the changed std modules). Every
   one PASSED. Fixed point holds (see Build). PASS.
4. Normal gate incl. selfhost groups: taskgate selected 106 selfhost ids. The only failure is
   `selfhost/stage1/stage1_bootstrap.test` (pre-existing, see below). Report has an exact `## Files changed`. PASS.

### taskgate (inside the snapshot)
`python tools/taskgate.py --task T428l --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --baseline ../_workspaces/baseline-failures.txt --json-out ../_workspaces/artifacts/taskgate-T428l.json`
(log `_workspaces/T428l_qa_taskgate.log`, wall 7762 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 3 | 8 | 8 | 0 | 0 | 0 | 0 |
| affected | 1024 | 1876 | 1835 | 1 | 33 | 7 | 0 |
| smoke | 34 | 57 | 57 | 0 | 0 | 0 | 2 |
| **total (dedup)** | 1048 | 1923 | 1882 | 1 | 33 | 7 | 2 |

- Affected-set derivation: `tools/axtest_affected.py` public-name and `use` references to the changed std modules
  (io/env/process/text.string/text.utf16), `cache-inputs:` naming them, and same-directory rule for the golden. This
  selected the whole std, run, conformance, ui, driver and selfhost groups that reference them. Unmatched changed files: none.
  No-op: the two report files. UNRESOLVED / MAP-NOTE / DEFERRED: none.
  Cross-check: every test that `use`s `std.text.utf16` or `std.text.string` (30 files, bundles excluded) is in the set,
  except `std/num/prog/fmt128.ax`, which is a `test: helper`. `ui/freestanding/forbidden_imports.ax` (still
  `use std.io.String`), the three edited `run/same_name_std_types` tests and `modules/std_on_demand/dep_file.test` were all
  selected and PASS.
- Smoke: seed 3915263828. The fixed picks `run/str/hello.ax` (Xin chào thế giới), `ui/typeck/type_unknown.ax` and
  `diff/002-arithmetic.ax` are included. 34 ids, 57/57 PASS.
- Cache: verification sample n=20 of 21 hits, mismatch none, no CACHE-MISMATCH.
- WEAK-NATIVE: 0 in own/changed tests (3 elsewhere in the run, none in this task's files).
- archcheck: clean (252 files, 0 violations).
- taskgate exit 1, solely because `selfhost/stage1/stage1_bootstrap.test` is outside the baseline. Shown below to be
  pre-existing.

### `selfhost/stage1/stage1_bootstrap.test`: pre-existing at HEAD, not caused by T428l
- The failure is step 2 (`check --json` parity, axiom0 vs axiomc1) on `tests/ui/resolve/ui_tests.ax`. That file imports no
  std module, T428l does not touch it, and it was last changed by T428m (31b7dd49).
- Reproduced on a clean HEAD b724186a worktree with HEAD's `std/`:
  `axiom0.exe check --json --std-root std tests/ui/resolve/ui_tests.ax` gives 5 diagnostics, while `axiomc1.exe` (same
  command) gives 6. The extra one is `AX_NAME_UNRESOLVED` at 3:20 (the generic argument T428m makes axiomc resolve, which
  the frozen axiom0 does not bind). The compiler bundle is unchanged by this task (identical stage-2 sha), so axiomc1 is the
  HEAD compiler.
- Pre-existing failure, new to the baseline. For the architect: Follow-up 1.

### Native-evidence (4a)
- Every touched native leg checks an exact `// stdout:` line: `one_string_type.ax`, `one_string_type_io_env.ax`,
  `qa_drop_edges.ax`, the three `same_name_std_types` tests (`stdout: 4 24 90\n` etc.).
- Spot-proof: in the snapshot only, I changed `one_string_type_io_env.ax`'s expectation `file=22/17` to `file=22/18`.
  Result: `FAIL … [native]: stdout differs at byte 27` and the same for `[native-O1]`. Restored (`diff` empty).
- Mutation proof of the vec_push fix (snapshot only, restored, `git diff --stat` back to the task's 4+/40-): I restored
  HEAD's `ptr_copy_nonoverlapping<T>(address_of(val), dst, 1)` in `std/process/process.ax` and ran `qa_drop_edges.ax`.
  - interp: `FAIL … AX_UNSAFE_INTERP_UB: use of dangling pointer (use-after-free) --> <std>/text/string.ax:23`
  - native and native-O1: `CRASH … status 3221226356` (0xC0000374 heap corruption)
  The fix and the new test are both live.
- T134 canaries are in the smoke/affected run; no SKIP or fail among them.

### Mode judgement: `one_string_type_io_env.ax` is `modes: native`
- axiom-testing accepts only two reasons for `modes: native` (direct FFI; a heavy test with an interp twin), and this reason
  is neither.
- The claimed interpreter defect is real and pre-existing. With `use std.io.println; fn main() -> i32 { println("x"); 0 }`,
  `axiomc2 run`:
  - with this task's std: `AX_UNSAFE_INTERP_UB: pointer access to unmapped memory --> <std>/io/io.ax:68` (`write(h, p, slen)`)
  - with HEAD's std: the same error at `io.ax:106`
  No open board task covers it. It is in the interpreter (semantics), not in T428l's change set.
- I do not count it as a FAIL:
  1. The acceptance test the task asks for (`one_string_type.ax`) runs in all three modes. It proves the one-type property
     for all four sources: the std.io/std.env results are bound to `std.text.string.String` and passed to std.text.string
     functions, so the file only compiles with one type. The process and utf16 halves are exercised at runtime in interp.
  2. The native-only file is additional runtime coverage that cannot run in interp until the oracle is fixed.
  3. The task cannot fix the oracle without leaving its scope.
- It must not stay this way silently: Follow-up 2 asks the architect to file the interp fix task, and that task must turn
  this file into `modes: interp native`. A `native-after`-style marker for interp does not exist.
- Note: `std.io` / `std.env` Str entry points are still not testable in interp at all.

### Out-of-paths edits (taskctl WARN lines)
`taskctl.py changes T428l` has no REFUSED lines, only 4 WARN lines. All 4 are justified consequences, not scope creep:
- `tests/modules/std_on_demand/dep_file.golden`: `std.process` now imports `std.text.string` (and through it
  `std.text.utf8`). The dep-file listing of `use std.process.exit` must therefore gain those two files. The golden is
  hand-written; its comment explains the change.
- `tests/run/same_name_std_types/*.ax` (3 files): these T428g tests imported `std.io.String` /
  `std.io.string_with_capacity`, which no longer exist. Only the import paths and comments changed. Expected stdout is
  unchanged and all three PASS in interp, native and native-O1.
- `tests/ui/freestanding/forbidden_imports.ax` still says `use std.io.String`. It still reports
  `AX_NAME_FREESTANDING_FORBIDDEN_IMPORT` and PASSES, and it was not edited.

### Review of the changes beyond the brief
- **`std.process.vec_push` (`*dst = val`)**: correct. By SPEC-50 §(raw store) and SPEC-12 AXS-DROP-007, assigning through a
  raw-pointer dereference is a raw store: no drop of the old (uninitialised) contents, and `val` is moved, so it is not
  dropped at function end. This is identical to `std/alloc/vec.ax:124-126`. The old copy-then-drop code freed every pushed
  String twice, which the mutation above proves. The growth path copies the elements bitwise and frees only the old buffer,
  which is fine.
- **utf16 `String` now has `Drop`**:
  - Inside `utf16.ax` no code frees a String explicitly any more.
  - On the `Err` early return in `utf16_to_utf8` / `utf16_ptr_to_utf8`, the partly built String is now dropped instead of
    leaked (exercised 25× in `qa_drop_edges.ax`, interp oracle clean).
  - `WideString` is untouched.
- **`string_free` in `std/text/string.ax`**: frees with the same `(cap, 8)` as `Drop` and `string_with_capacity`, then
  zeroes ptr/len/cap, so a second `string_free` and the later scope-end `Drop` are no-ops. QA test: free, free, scope drop
  → `freed=0/0/0`, oracle clean.
- **`string_as_ptr` / `String.as_ptr`**: trivial. In the QA test they agree with each other and the byte read through them
  is `X` (88).
- **Allocation consistency**: io/env/process now build Strings only through `std.text.string.string_with_capacity`
  (`heap_alloc(cap, 8)`) and write `s.ptr` / `s.len` directly as before. The alignment and size given to `heap_free` in
  `Drop` match.
- **Layering**: `std/text/string.ax` imports only `std.core.result`, `std.core.host` and `std.text.utf8`.
  `std/text/utf8.ax` imports only `std.core.result`. No cycle with io/env/process/utf16.
- No `pub struct String` copies or helper names remain under `std/`, `compiler/` or non-generated `tests/`, except the
  forbidden-import ui test above.

### Notes (not findings)
- `one_string_type_io_env.ax` prints the lossy-decoding check under the label `slice=`, while `one_string_type.ax` uses
  `lossy=`. Cosmetic.
- `one_string_type_io_env.ax` writes `t428l_single_string.tmp` in the test's working directory. A fixed name: harmless
  under `-j 2` with one test per file, but a unique tmp name would be more robust.

### Tests added by QA
`tests/std/text/single_string_type/qa_drop_edges.ax` (interp, native, native-O1; exact stdout). It covers:
- `std.process.args()` called 40× with 6 args (incl. Vietnamese): each `Vec<String>` drop frees each element once.
- `string_free` twice plus the scope-end `Drop` on a utf16-decoded String.
- The utf16 `Err` path dropping a partial String, 25×.
- `String.as_ptr` vs `string_as_ptr`.
- A utf16 String moved into a by-value parameter.
- Lossy decoding with lone low and lone high surrogates (13 bytes).
PASS in all three modes. It FAILS (interp UB use-after-free; native heap-corruption crash) with the HEAD `vec_push`.

### Follow-ups (architect)
1. `selfhost/stage1/stage1_bootstrap.test` fails at HEAD b724186a since T428m (31b7dd49). The `check --json` parity of
   axiom0 vs axiomc1 differs on `tests/ui/resolve/ui_tests.ax` (axiomc1 reports an extra `AX_NAME_UNRESOLVED` at 3:20
   that the frozen axiom0 cannot produce). It needs a baseline line with an owning task, or a parity exclusion/expectation
   for frozen-axiom0 divergences in `stage1_oracle.py`. Every gate that selects selfhost/stage1 will hit it until then.
2. (semantics, interp) The MIR interpreter rejects the `*(address_of(s) as *const *const u8)` Str-pointer idiom of
   `std.io` / `std.env` when the pointer is handed to a host intrinsic (`AX_UNSAFE_INTERP_UB: pointer access to unmapped
   memory`, `std/io/io.ax:68` for `println("x")`). It reproduces on HEAD std. File a fix task. That task must switch
   `tests/std/text/single_string_type/one_string_type_io_env.ax` to `modes: interp native`.
3. (harness, `tools/build_axiomc.py`) `ensure_stage0` can produce a Debug `axiom0.exe` while writing a manifest that says
   `build_type: Release`. This happens when the build dir was first configured by the QA-protocol command
   (`cmake -S … -B build -G Ninja -DCMAKE_C_COMPILER=gcc`, no build type → Debug): the compiler switch to clang re-runs
   configure but does not force `CMAKE_BUILD_TYPE=Release`. The Debug axiom0 then stack-overflows in stage 1
   (rc 0xC00000FD), which looks like a compiler regression. Fix: always pass `-DCMAKE_BUILD_TYPE=Release` on reconfigure,
   and/or verify the cache's build type before writing the manifest. Alternatively, have the QA protocol use a separate
   build dir for the gcc warning build.
4. Engineer's Follow-ups 2 (`std.alloc.vec.vec_with_capacity<S>` for a struct `S` fails typeck), 4 (`std.fs` +
   other std modules → `AX_NAME_DUPLICATE`) and 5 (snapshot omits lock-only files not listed in `## Files changed`) were
   not re-verified by QA. They are forwarded as reported.

## Files changed
- tests/std/text/single_string_type/qa_drop_edges.ax

VERDICT: PASS round=0
