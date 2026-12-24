# T651m QA (in progress, paused for quota; no verdict yet)

Snapshot `build-snap-T651m` (not refreshed; its four `std/sys/windows` files equal the main tree).
Scratch: `C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T651m-qa` (`atk.py`).

## Round 0: done so far
- Attack program, interpreter / -O0 / -O1 with new std: over-long (1023, 1024, 1025, 5000, Vietnamese, pair at or across the limit) and 17 invalid byte
  strings give -4 for open 0-2, async open 0-3, metadata, link_metadata, dir_open, remove, mkdir; no file changed (only the three directories the good
  cases create). Paths at the limit work. `dir_open` refuses 1019+ units (cleanly). HEAD std at -O1 changes many neighbour files: fault shown.
- Env names: 255/256 bytes -> -4 (HEAD read the cut name).
- Pipe output split at every byte across two writes is byte-exact (interp, -O0, -O1).
- `tests/std/long_paths` own tests: 5 of 5 pass. My test `qa_refused_names.ax`: 3 of 3 pass.
- `std/fs_links/qa_paths_linux.test` alone: PASS.
- `gen_selfhost_bundles.py --check` in the snapshot: 47 generators, 163 files.
- Logs: fixed point OK (3be7d254..., equal to the snapshot's axiomc2.exe), memgate PASS (5 workloads), gate 1361 of 1362, archcheck clean.
- Remaining UTF-8 to UTF-16 conversions: `process.ax` `__ax_host_env_get`, `self_process.ax` `wide_text`, `io.ax` `write_console` (display only).

## Older faults seen (follow-ups, same at HEAD; not introduced here)
- `env_get`: a name with an embedded NUL reads the variable named by the prefix; invalid bytes become U+FFFD and read that variable; a 4-byte
  character (emoji) is not converted, so a set variable is not found.
- `process_run_self`: `wide_text` substitutes U+FFFD for malformed input.
- Non-`\\?\` names with trailing dots or spaces: Win32 drops them, so open-for-write and remove of `n.` act on `n` (`link_metadata` refuses).

## Pending
- `std/float_fmt/qa_adv.ax` alone and time against HEAD std (compare binaries first).
- Real console: a character cut across two writes (`con_split.py` prepared, not run).
- Bundle users of `io.ax` without `fs.ax` (grep running).
