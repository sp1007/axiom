# T651l — `std.fs.remove_dir_all` never deletes through a link

The sections up to "Round 1" describe round 0; its blocked gate, totals and fixed-point hash are superseded below.

## Reproduction (only inside temporary directories made by the test)

The new test run against the HEAD `std` (exported to the scratchpad).

- Windows (junctions; interp, -O0, -O1, all alike): the outside files were deleted for a junction in the tree
  (`dirlink`), for `path` being a junction, with and without a trailing separator (`rootlink`, `rootslash`), and for a
  junction that could not be removed (`stuck`). Dangling junctions and a junction to the parent gave NotFound and left
  the tree. The cases without links (`plain`, `slash`, `readonly`, `isfile`, `missing`, `""`) already gave the results
  that the test expects after the fix.
- Linux (WSL): `std.fs` joins entry paths with `\`, so at HEAD every non-empty tree fails with NotFound. Data was
  still lost for `remove_dir_all("link//")`. With only the join changed to `/` in a copy of HEAD, the outside files
  were also lost for `dirlink`, `dirsym`, `rootlink`, `rootslash` and `stuck`: the defect was latent behind the
  separator bug.

## Fix

- `std/fs/fs.ax`: `remove_dir_all` asks about each path without following it, and enters only a real directory.
  Everything else, links included, goes to `remove_file`, which removes the link itself (`unlinkat`; on Windows
  `DeleteFileW`, then `RemoveDirectoryW` for a junction or directory link). A link that cannot be removed returns that
  error. `read_dir` output is unchanged (`fs_join_entry` now calls `fs_join_with`).
- Link query: no new host function. `host.metadata` gets a request in the two `out` words
  (`0x41584C5354415431`, `0x41584C5354415432`). The provider answers `out[0]` = ack | separator << 8 | kind (1 file,
  2 directory, 3 other, 4 link) and `out[1]` = path length without trailing separators. A provider that does not answer
  with the ack makes the call fail with `Other(-9)`; nothing is entered. `metadata` and `is_dir` behave as before for
  other callers. The MIR oracle passes the interpreted buffer to the provider, so interp works unchanged.
- `std/sys/linux/fs.ax`: the query uses `AT_SYMLINK_NOFOLLOW`; separator `/`.
- `std/sys/windows/fs.ax`: a link is a reparse point whose tag is a name surrogate (symbolic link, junction), read with
  `FindFirstFileW`; a tag that cannot be read counts as a link. Cloud placeholders and other reparse points stay
  ordinary files and directories, as before.

## Decisions

- `path` itself a link: only the link is removed and the call returns Ok, also with trailing separators, the same on
  both systems (stated in the doc comment; this is what Rust's `remove_dir_all` does without the trailing separator).
- Links in the middle of `path` (`link/sub`, `link/.`) are followed, as in every path.
- The contract of `host.metadata` is extended in band because the task prefers no new host function and `host.ax` and
  the interpreter belong to T651e. It should be written into SPEC-04 AXS-EXT-110, or replaced by a proper
  `host.link_metadata`; a follow-up for the architect.

## Tests and results (build-snap-T651l, compiler built there)

- `tests/std/fs_links` (`fs_links_windows.test`: interp, -O0, -O1; `fs_links_linux.test`: -O0, -O1 through WSL with
  the `std.sys.linux` providers): 2 PASS. Both fail on the HEAD `std`, as above. Linux has no interp mode yet.
- Skipped on Windows, with the reason printed (error 1314, symbolic links not permitted here): the directory symbolic
  link (`dirsym`), the file link (`filelink`) and `path` as a file link (`rootfile`). All three run on Linux.
- Affected tests (`fs_links`, `std_fs_import`, `std/fs`, `std/io`, `std/async`, `linux_sys`, freestanding, async io
  conformance and related filters, `-j 2 --no-cache`): TOTAL 462, PASS 462, FAIL 0, SKIP 0.
- Build: `tools/build_axiomc.py --stage 3 --opt O1`: `FIXED-POINT (O1) OK`
  (sha256 766b6d6261a9c2810bd2b803de9579a099d18cd2da1c4baa964e56eecee35239).
- Task gate totals (smoke set, archcheck, memgate): NOT RUN, see above. To run in the snapshot:
  `python tools/taskgate.py --task T651l --changed @<list of the files below, without this report> --compiler build/axiomc2.exe -j 2`

## Remaining risk

- Not atomic: another process that swaps a directory for a link between the query and the listing is followed.
- A compiler binary built before this change has the old provider inside its interpreter: under `run --interp` with
  the new `std`, `remove_dir_all` on a directory then fails with `Other(-9)` (safe, but an error). The axiom0
  interpreter has its own host code and does the same.
- A program that defines its own `__ax_host_metadata` without the query gets the same error.
- `Metadata.is_symlink` is never true for a link to a directory: on Windows such a link reports "directory" (a file
  link reports "symlink"); on Linux `metadata` follows every link, so it is true only for special files.
- The Windows provider still cuts paths at 1024 UTF-16 units without an error (unchanged).

## Follow-ups

- `std.fs.read_dir` on Linux returns `DirEntry.path()` with `\`, which names nothing there (`std/fs/fs.ax`, outside
  this task's scope).
- A compiler built before T651 compiles `asm("syscall", ...)` to nothing, with no diagnostic (seen with the older
  binaries in other snapshots). Unknown asm mnemonics should be an error if they are still dropped silently; not
  checked on a current compiler.

## Round 1

Fixes for the three findings of T651l-qa.md.

- F1 (data loss, Windows). The link query now fails with `Other(-9)` when Win32 would read another name than the given
  one: the last component ends with a space or a dot, except `.` and `..` and paths that start with `\\?\`
  (`name_is_rewritten`, `std/sys/windows/fs.ax`). `remove_dir_all` stops on that error for `path` and for every child,
  before it enters or removes it. A device name (`tree\nul`) was checked on this machine: the query fails with another
  error while the listing would work, so it also ends in an error and nothing is removed.
- F2 (cut paths). `utf8_to_wpath` now gives the empty path when the input does not fit or holds a NUL byte (it
  never gives a shorter name). `remove`, `mkdir` and `metadata` then return InvalidInput (-4), as does `dir_open`.
  These are all the users of the conversion in `std/sys/windows/fs.ax`.
- F3 (memory). The std code is smaller (no `FsEntryInfo` struct, constants, `Option` or `fs_join_entry`). memgate
  passes without touching the baseline: `b2_json_fmt_O1` heap_peak +0.8 %, arenas +1.9 % (limit +2 %, little room).
- New tests. `fs_provider.ax.in` (run by `fs_links_windows`, native -O0 and -O1) brings its own providers and touches no
  file: with no acknowledgement, and with a listable path reported as a file, nothing may be removed. Removing the ACK
  check gives removals `2` instead of `0`; removing the kind check likewise (both run). `fs_links` got a NUL-byte case.

### Behaviour that stays

- On Windows a tree holding a name that ends with a space or a dot (from `\\?\`, WSL, archives or shares) cannot be
  removed through an ordinary path: the call returns `Other(-9)`. Through a `\\?\` path the names are literal.
  At HEAD such an entry either failed or removed the entry with the stripped name.
- `remove_file`, `remove_dir` and `read_dir` called directly still follow Win32 name rules (`x ` means `x`).
- **Not fixed, outside this task's paths:** `__ax_host_open` in `std/sys/windows/io.ax` has its own conversion that
  still cuts a long path silently, so `fs.write` can truncate or overwrite the file with the shorter name. It needs the
  same check in a follow-up task.
- Windows symbolic-link cases are still skipped (error 1314); they run on Linux.

### Results (snapshot of HEAD d37afba + the change set, compiler built there)

- `build_axiomc.py --stage 3 --opt O1`: `FIXED-POINT (O1) OK`,
  sha256 c1047b6868fd421f86f444a15e1c8d2db94a1b03a8d2abc5b79167ddeb3f4d29.
- `fs_links`, `std/io`, `std/fs`, `std_fs_import`, `linux_sys`: TOTAL 53, PASS 53, FAIL 0, SKIP 0. This includes QA's
  `qa_paths_windows` and `qa_paths_linux`, unchanged.
- Task gate (`taskgate.py -j 2 --no-cache`, 12 changed files): `TOTAL 255 PASS 255 FAIL 0 SKIP 0 XFAIL 0`, BASELINE OK,
  archcheck 286 files 0 violations, smoke-check OK, MEMGATE PASS (5 workloads), `TASKGATE T651l exit=0`. WEAK-NATIVE 1
  in the run, 0 in the task's own tests.
- After the gate the NUL-byte case was added to `fs_links.ax.in` / `fs_links.py`; the four `fs_links/` manifests were run
  again: 4 PASS.

## Files changed

- std/fs/fs.ax
- std/sys/windows/fs.ax
- std/sys/linux/fs.ax
- tests/std/fs_links/fs_links.ax.in
- tests/std/fs_links/fs_links.py
- tests/std/fs_links/fs_links_windows.test
- tests/std/fs_links/fs_links_linux.test
- tests/std/fs_links/fs_provider.ax.in
- tests/std/fs_links/qa_paths.ax.in
- tests/std/fs_links/qa_paths.py
- tests/std/fs_links/qa_paths_windows.test
- tests/std/fs_links/qa_paths_linux.test
- _workspaces/reports/T651l-report.md

STATUS: COMPLETE round=1
