# T651m QA

## Round 0

Snapshot `build-snap-T651m` (not refreshed; its four `std/sys/windows` files and `bundle_common.py` equal the main tree).
Scratch: `C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T651m-qa`. No must-fix item.

### 1. UTF-8 to UTF-16 places in `std/sys/windows`
- `fs.ax` `utf8_to_wpath` (public, strict): used by remove, mkdir, metadata, link_metadata, dir_open, `io.ax` open, `iocp.ax` async open. Too long, NUL or
  invalid UTF-8 gives -4.
- `process.ax` `__ax_host_env_get`: own loop; names above 254 bytes now -4, so the buffer no longer cuts. Still substitutes (follow-up 1).
- `self_process.ax` `wide_text`: heap buffer, lengths checked, no cut; substitutes U+FFFD for bad input (follow-up 2).
- `io.ax` `write_console`: display only.
- `std/sys/windows` has no library loading, rename, copy, temp-file or link-creation call.

### 2. Attack (`atk.py`; interpreter, -O0, -O1; new std)
- Over the limit (1023, 1024, 1025, 5000 units, Vietnamese, surrogate pair at or across the limit, appended separator or dot): open read/write/append,
  async open modes 0-3, metadata, link_metadata, dir_open, remove, mkdir all return -4.
- 17 invalid byte strings (NUL, overlong 2/3/4 bytes, lone surrogates, truncated, bad continuation, bad lead, above U+10FFFF): all -4.
- No file was created or changed, neighbours included; the only differences on disk are the three directories the good directory cases create.
- At the limit (1021, 1022, 1023 with a pair at the end): all work. `dir_open` refuses directory paths of 1019 units and more with -4 (same at HEAD).
- Empty path: -1 or -4, nothing created. Env names of 255 and 256 bytes: -4.
- Same program on HEAD std at -O1: 25 differences (neighbour files emptied, stray files created, long env names read the cut name). The fault is real and fixed.
- Trailing dot or space without `\\?\`: see follow-up 3.

### 3. Console and pipes
- Pipe output split at every byte across two writes: byte-exact in interpreter, -O0, -O1.
- Real console (`con_split.py`, -O0 and -O1), a text with an emoji and a Vietnamese letter split at every byte: a cut character shows one U+FFFD per byte and
  nothing else is lost. This is what `io.ax` documents; HEAD decodes a cut sequence the same way (from reading).
- Chunk borders around a surrogate pair: the task's `console_write_windows.test` passed (in my `tests/std/long_paths` run).
- The failure and short-write branches of `write_console` were not exercised.

### 4. Good paths and stack
- Covered by section 2 and the task's tests. No buffer grew: `write_console` holds the same `[512]u16` that `__ax_host_write` held, the open buffers are unchanged.
  I ran no separate deep-recursion probe.

### 5. `bundle_common.py`
- The one-line replacement covers the only `use std.sys.windows.` line among the bundled files. `gen_interp_opt_tests.py` has its own file list, which holds
  `fs.ax`, and builds its prelude through the same function.
- `gen_selfhost_bundles.py --check` in the snapshot: 47 generators, 163 files, exit without a reported difference. `bundles_current` tests ran in the engineer's gate.

### 6. Evidence
- Logs: fixed point OK (sha256 `3be7d254...`, equal to the snapshot's `axiomc2.exe`), memgate PASS (5 workloads), archcheck clean, gate 1361 of 1362.
- `std/fs_links/qa_paths_linux.test` alone: PASS.
- `std/float_fmt/qa_adv.ax` alone: 3 of 3 pass, 856 s wall on a busy machine. Its -O0 and -O1 executables built with HEAD std and with the new std are
  byte-identical, so the change cannot affect their run time. Interpreter time against HEAD was not measured.
- `tests/std/long_paths` (task's tests): 5 of 5.
- The gate ran on HEAD `bfabde0b`; HEAD is now `1e2586b2`, which differs in `compiler/target/x64/frame.ax` only among `std`, `compiler` and `bundle_common.py`.

I did not rerun the task gate, the fixed point or memgate myself.

### Tests added
`qa_refused_names.ax`: remove, mkdir, metadata and dir_open refuse bad byte strings; pipe output stays exact across split writes. 3 of 3 pass
(interp, native, native-O1); it failed natively while my expected text was wrong, so the comparison is live. It has no Windows-only directive and was
written for the Windows host.

### Follow-ups (same at HEAD, not introduced by this task)
1. `env_get`: a name with an embedded NUL reads the variable named by the prefix; invalid bytes become U+FFFD and read that variable; a 4-byte character is not
   converted, so a set variable is reported unset. Suggested: convert it with `utf8_to_wpath`.
2. `process_run_self` substitutes U+FFFD for a malformed name or value. Arguments, environment values, the executable path and directory entries with a lone
   surrogate also come back with U+FFFD, and such a listed name then refers to another file.
3. Without `\\?\`, Win32 drops trailing dots and spaces: open for write and `remove` of `n.` act on `n` (only `link_metadata` refuses). Worth a task of its own,
   since it is also "another file".

## Files changed

- tests/std/long_paths/qa_refused_names.ax
- _workspaces/reports/T651m-qa.md

VERDICT: PASS round=0
