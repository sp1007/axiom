# T428v QA gate

Task: std.fs importable next to other std modules (`_workspaces/tasks/doing/T428v-fix-std-fs-import-with-other-std-modules.md`).

## Round 0

Snapshot: `build-snap-T428v` (HEAD bc0c15d + task files). Compiler under test: `build-snap-T428v/build/axiomc2.exe`.

### Checks performed

1. **Change set** (`taskctl.py changes T428v`): stages the report, `std/fs/fs.ax` and the four tests, no REFUSED line.
2. **Build** (`python tools/build_axiomc.py --out build` in the snapshot, log `_workspaces/T428v_qa_build.log`): exit 0,
   `FIXED-POINT (O1) OK` sha256 87048a1c..., `STAGE0-GUARD OK`. The compiler sources are unchanged, so the stage-2
   compiler is the HEAD one (seed cache hit on the same input hash).
3. **Root cause / rule** (the task's hypothesis is wrong, the engineer is right):
   - A user module with `use std.core.host.read` plus `fn read` gives exactly one `AX_NAME_DUPLICATE`; the same module with
     `use std.core.host.read as host_read` is clean (`axiomc2 check`). `spec/diagnostics.md` line 452 defines
     `AX_NAME_DUPLICATE` as "name defined twice in one scope"; `std/process/process.ax` already uses the
     `as host_exit` remedy. So the resolver behaves per spec and no `compiler/resolve` change is needed.
   - The directory-vs-module hypothesis is refuted by the passing `fs_with_async_file.ax`
     (`use std.fs.exists` next to `use std.fs.async_file.AsyncFile`).
4. **The four task tests** (`axtest --no-cache -j 2 -v modules/std_fs_import`): 4 files x 3 modes (interp, native,
   native-O1) = 12/12 PASS, WEAK-NATIVE 0. They compare an exact `stdout:` and `exit: 0`.
   - **Fail on HEAD's fs.ax**: with `--std-root` pointing at a copy of std carrying `git show HEAD:std/fs/fs.ax`,
     all 12 FAIL with `AX_NAME_DUPLICATE` at `fs.ax:6:5`.
   - **Native proof (step 4a)**: in the snapshot only, `fs_with_std.ax` line 3 `env-ok` changed to `env-BAD`;
     `axtest fs_with_std` gave TOTAL 3 FAIL 3 (interp, native and native-O1), native-O1 diff
     "stdout differs at byte 10 ... expected `env-BAD`, actual `env-ok`". Restored (byte-identical to the main tree).
5. **Adversarial tests I added** (`tests/modules/std_fs_import/qa_*.ax`):
   - `qa_fs_api.ax`: missing paths (exists/is_file/is_dir false; metadata, read, remove_file, read_dir, remove_dir_all,
     write into a missing dir all return `Err(NotFound)` = 1, never a panic), write/metadata/read round trip of
     "Xin chào thế giới" (22 bytes, byte-compared and printed back as UTF-8), overwrite truncates, `create_dir` on an
     existing dir = AlreadyExists, `create_dir_all` idempotent and AlreadyExists on a file, `read_dir` of a file and
     `remove_dir` of a non-empty dir are `Err`, a `BinaryWriter` dropped without `close` flushes and releases its handle
     (the file is then removable), Vietnamese file name `tệp.txt` through `read_dir`/`path()`/`metadata()`,
     `remove_dir_all` leaves nothing. Result: **PASS in interp, native, native-O1** (no AX_UNSAFE_INTERP_UB, so no
     double free in that path; handle release shown by the successful `remove_file`/`remove_dir_all` afterwards).
   - `qa_fs_readdir_sort.ax`: four files created c, a, B, d; the OS lists them case-insensitively (a B c d) but
     `read_dir` sorts by bytes (B a c d), so the sort has to swap. Result: **FAIL in all 3 modes** (finding F1).
6. **Follow-ups** from the report, checked:
   - Follow-up 1 (name heuristic) confirmed, but with a correction: the culprit is the multi-branch call-name table
     (`par_join`, `join`, `par`, ... in `compiler/own/unsafe.ax`, `conc_check_call_concurrency` /
     `conc_is_multi_branch_call_name`), not only the scoped-spawn table. Repro: a user `fn join(a: view<String>, b:
     view<String>)` called as `join(view(x), view(y))` gives two `AX_CONC_VIEW_NOT_SHARE`; the identical program with the
     function renamed `glue` is clean. A `join` taking `Str` or `view<[u8]>` is not rejected.
   - Follow-up 2 confirmed in a corrected form: `check` does report the problem (not "accepts"), but with the
     internal-verifier codes instead of a type error: `s[0]` on a `Str` gives `AX_VERIFY_TYPE_MISMATCH` ("index
     projection on non-indexable type"), `total("ABC")` for a `view<[u8]>` parameter gives `AX_VERIFY_CALL_SIGNATURE`.
     So typeck lets a `Str` through where the MIR verifier rejects it (a user error reported as an AX_VERIFY_* code).
     Record for the architect.
7. **Scope/spec/mode checks**: no change under `bootstrap/axiom0` or `compiler/`; only `std/fs/fs.ax` of the
   task's locks was edited; no new diagnostics; no BOOTSTRAP-SHORTCUT; the run tests use the default modes (no
   mode restriction). Cache hygiene: the run tests write only under `build/` and read nothing outside their own file and
   std, so no `nocache:` is needed for them (my two tests declare `// nocache:` anyway).

### Findings

**F1 (FAIL, blocking): `std.fs.read_dir` corrupts its own `Vec<DirEntry>` whenever the sort swaps.**
`std/fs/fs.ax:338-346`: the swap copies `64` bytes per element through `ptr_copy_nonoverlapping<u8>(pi, ptmp, 64)`, but
`DirEntry` is two `String`s = 2 x 24 = **48** bytes. Each swap therefore reads/writes 16 bytes of the neighbouring
element (and the last element's 16 bytes past it), and for adjacent elements the two ranges overlap.
- Expected: `read_dir` returns the entries sorted by name with every name/path intact.
- Actual (repro `tests/modules/std_fs_import/qa_fs_readdir_sort.ax`, any directory whose OS order is not byte order, e.g.
  `a.txt` + `B.txt`):
  interp `error[AX_UNSAFE_INTERP_UB]: ptr_copy_nonoverlapping with overlapping ranges --> <std>/fs/fs.ax:344:21`;
  native and native-O1 die with status 3221226356 (0xC0000374, heap corruption).
- The engineer's `fs_read_dir_run.ax` passes only because its four names (a.txt, b.txt, w.bin, x) are already in byte
  order, so no swap ever runs. The line is pre-existing, but the task rewrote the comparison lines of this very loop,
  declares `read_dir` working, and owns the file (`locks: std/fs/fs.ax`); a crash in a public API of the module the
  task claims to make usable is a FAIL.
- Suggested fix (inside fs.ax): swap with the real element size (`size_of<DirEntry>()` if the intrinsic is available, else
  swap the six words of the two `String`s field by field), or sort an index array instead of moving structs. Keep
  `qa_fs_readdir_sort.ax` as the regression test (expected stdout is in its header).

Notes (not FAILs): `_workspaces/T428v-report.md` Follow-up 2 wording ("check accepts") should be corrected as in
check 6; the report's "taskgate STILL RUNNING" row is not evidence.

### Gate scope run

- `taskgate --task T428v --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`
  was started in the snapshot at 11:48 (log `_workspaces/T428v_qa_taskgate.log`, written only at the end) and was still
  running at the time of this write-up (more than 60 minutes on the shared machine). Its result does not change the
  verdict, since F1 is already a FAIL; if it later reports a failure outside `_workspaces/baseline-failures.txt` it must be
  added as a further finding. The engineer's own run reported `tests/std/**` 689 (682 PASS, 7 XFAIL) and
  `modules/ resolve/ ui/resolve/` 129/129 PASS, which I have not independently re-run.

### Follow-ups for the architect

1. `compiler/own/unsafe.ax`: the concurrency checker classifies calls by callee name (`join` and the other multi-branch /
   scoped names), so any user fn with such a name taking `view<non-Share>` args is rejected with `AX_CONC_VIEW_NOT_SHARE`;
   it should resolve the callee symbol (std spawn/join API) instead of the identifier.
2. typeck lets `Str` indexing and `Str` -> `view<[u8]>` argument coercion through; the MIR verifier then reports
   `AX_VERIFY_TYPE_MISMATCH` / `AX_VERIFY_CALL_SIGNATURE` (an internal code for a user-level type error). Needs either a
   real coercion/index rule or an `AX_TYPE_MISMATCH` in typeck.
3. `std.path.parent/file_name/extension/normalize` `AX_NAME_SHADOW_MODULE` warnings (engineer's follow-up 3).

## Files changed
- tests/modules/std_fs_import/qa_fs_api.ax
- tests/modules/std_fs_import/qa_fs_readdir_sort.ax

VERDICT: FAIL round=0

## Round 1

Re-gate after the engineer's fix of F1 (`std/fs/fs.ax` swap now exchanges whole elements byte-wise over
`size_of<DirEntry>()`, the unused `ptr_copy_nonoverlapping` declaration removed). The round-0 taskgate was stopped
because the snapshot was refreshed under it (stale compiler and pre-fix std); every result below is from the refreshed
`build-snap-T428v` (HEAD bc0c15d + the task files, `std/fs/fs.ax` byte-identical to the main tree).

### Checks performed

1. **Rebuild** (`python tools/build_axiomc.py --out build`, log `_workspaces/T428v_qa_build_r1.log`): exit 0,
   `FIXED-POINT (O1) OK` sha256 87048a1c... (stage2 == stage3, 9607168 bytes), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
   No compiler source is changed by the task, so the fixed point is the HEAD one.
2. **F1 fixed**: read the new loop (`let esz = size_of<DirEntry>()`, byte-wise swap of `pi`/`pmin`, no temp buffer, no
   overlap since `i != min_idx`, no hard-coded 64). `qa_fs_readdir_sort.ax` (round-0 repro: c, a, B, d) now PASSES in
   interp (no `AX_UNSAFE_INTERP_UB`), native and native-O1.
3. **Own tests** (`axtest --no-cache -j 2 -v modules/std_fs_import`): 7 files x 3 modes = `TOTAL 21 PASS 21 FAIL 0`,
   `WEAK-NATIVE 0`. Native legs compare exact stdout + `exit: 0`; the round-0 mutation proof (`env-ok` -> `env-BAD`
   failing interp/native/native-O1) and the round-0 failure of `qa_fs_readdir_sort` natively (0xC0000374) show the native
   legs are live. HEAD's fs.ax fails all 12 original test legs (round 0, `AX_NAME_DUPLICATE`).
4. **Extended sort test** (new, `qa_fs_readdir_sort_many.ax`, PASS x3 modes): empty dir (0 entries), one entry
   (`only.txt`), and 20 entries named `a1 B1 c1 D1 ... T1` whose case-insensitive OS order is the opposite of byte
   order (many swaps, uppercase first after sorting): the 20 names come back in exact byte order, every `path()` ends
   with `<sep><name>` (`paths_ok=20`), every `is_file(path)` holds (`files_ok=20`), and no double free/UB in interp.
   Together with `qa_fs_readdir_sort.ax` (4 entries, sorted order plus path separators including a base with a trailing
   separator) this covers reverse-ish order, mixed case, 0, 1, 4 and 20 entries. Case-duplicate names cannot be created
   on NTFS (case-insensitive), so "duplicate-insensitive" is covered by names that differ only in case ordering
   (a1/B1/...), not by two names that are equal ignoring case.
5. **taskgate** (`taskgate.py --task T428v --compiler build/axiomc2.exe --build-dir build --exclude-requires
   axiom0-internal -j 2`, log `_workspaces/T428v_qa_taskgate_r1.log`, wall 6362 s): `TASKGATE T428v exit=0`,
   `axtest: TOTAL 1282 PASS 1278 FAIL 0 SKIP 4 XFAIL 0`, `Failing ids: none`, `BASELINE OK`,
   `archcheck: clean (252 files, 0 violations)`, smoke-check OK, `unmatched changed files: none`, no UNRESOLVED /
   MAP-NOTE / DEFERRED lines, cache `CACHED 0` (nothing cached), `mismatch none`.
   Parts: own 7 ids/21 results PASS 21; affected 541 ids/1226 results (PASS 1222, 4 SKIP); smoke 34 ids/57 PASS.
   Affected-set rule: `std/fs/fs.ax` change -> every test referencing the public names / `use std.fs` paths (std 142
   ids, run 164, conformance 68, selfhost 89, ...) per `tools/axtest_affected.py`; per-id rules are listed in the log.
   `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`: the 3 are outside the task (not mine).
6. **Suites not verified in round 0** (`axtest --no-cache -j 2 --baseline _workspaces/baseline-failures.txt std/ modules/
   resolve/ ui/resolve/`, log `_workspaces/T428v_qa_suites_r1.log`): `TOTAL 827 PASS 820 FAIL 0 SKIP 0 XFAIL 7`,
   `BASELINE OK`, `WEAK-NATIVE 0`. The 7 XFAIL are the declared `tests/std/num` entries (`// xfail: T454`), unrelated.
7. **Process hygiene**: the stale round-0 taskgate/axtest processes were killed; no axtest/axiomc process of mine is left.

### Findings

None. F1 is fixed and has regression tests; no new finding. Notes (not FAILs):
- Follow-ups 1-3 of round 0 (join name heuristic in `compiler/own/unsafe.ax`; typeck accepting `Str` indexing /
  `Str` -> `view<[u8]>` that the MIR verifier rejects with `AX_VERIFY_*`; `AX_NAME_SHADOW_MODULE` warnings in
  `std.path`) stay open for the architect; none is caused by this task.
- The engineer's report Follow-up 2 should say "`check` reports AX_VERIFY_* instead of a typeck error", not "accepts".

## Files changed
- tests/modules/std_fs_import/qa_fs_api.ax
- tests/modules/std_fs_import/qa_fs_readdir_sort.ax
- tests/modules/std_fs_import/qa_fs_readdir_sort_many.ax

VERDICT: PASS round=1
