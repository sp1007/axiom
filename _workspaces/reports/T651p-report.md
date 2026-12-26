# T651p report

## Design

Both tables (253 usable file slots, 64 listing slots) are in one region that the Windows provider makes with
`VirtualAlloc` at the fixed address `0x7A5100000000` (`win_handle_region` in `std/sys/windows/fs.ax`).

- Why no `static`: the task's scope says to check the frozen axiom0 first. It rejects every `static` item
  (`AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`, `types/typeck.c`; probed with `static mut` scalar and array). The stage-1 bundle
  concatenates these files, so no static form can be used. The stage-1 heap provider (`tests/selfhost/bundle_common.py`)
  keeps its counters in a page at a fixed address; this is the same solution. A fixed address in the source cannot be
  steered by the environment and is not inherited by child processes.
- First use with several threads: `MEM_COMMIT` on the region, else `MEM_RESERVE|MEM_COMMIT` (succeeds for one thread
  only), else `MEM_COMMIT` again. A magic word rejects a foreign mapping at that address (result: the same error as a
  failed table allocation before).
- Slot claim and release are under an SRW lock in the region (all-zero is its initial state). A listing slot is marked
  open before `FindFirstFileW` and released if it fails.
- `self_process.ax` no longer hides and restores `AX_FT` / `AX_DT`.

## Verification

- No-seed full chain (`--force`, empty cache dir), `build-snap-T651p/build_t651p.log`: `FIXED-POINT (O1) OK`
  (sha256 `ae630e2221f4e3c8...`). 2956 s in total, 875 s of it waiting for BUILD-LOCK; stage 1 reduced 448 s, stage 1
  complete 649 s, stage 2 496 s, stage 3 193 s on a fully loaded machine.
- Seeded build at HEAD 3e54a7f (seed = the compiler of the chain above), `build-snap-T651p/build_seeded.log`:
  `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK` (7 smoke programs).
- Before the build, with the compiler of T799l and this task's std: `handle_tables.ax` and `handle_threads.ax` right at
  -O0, -O1 and interp; the environment script passes. With the old std the program dies with `AX_FT=1000`.
- Task gate with `build-full/dir_stage2_O1/axiomc2.exe`, `-j 2` (`build-snap-T651p/gate_t651p.{md,json,err}`, 6613 s):
  589 ids, 1344 results, 1342 PASS, 2 FAIL; archcheck clean, memgate PASS, WEAK-NATIVE 0; the 3 own ids pass. Neither
  failure comes from this change, and both pass when run again:
  - `selfhost/drop/drop_oracle.test`: the C oracle was looked for beside the compiler under `build-full`, where no C
    drivers are built. With `--build-dir build`: PASS (12 fixtures).
  - `std/async/waker_qa/qa_wake_during_poll.ax` `[native-O1]`: `lost 1` instead of `lost 0` once. Rerun of the test
    (interp, native, native-O1) PASS, and 20 runs of its -O1 program all print `lost 0`.
- `build-snap-T651p/build-full` is deleted.

## Follow-ups

- `tests/std/fs/qa_binary_file_buf.ax` carries its own copy of the old provider code (environment-variable tables), so it
  still fails with `AX_FT=x`. It is outside this task's paths; architect may file a task to delete the copy.
- The stale stage-1 stub list met in the no-seed build (`mb_emit_storage_dead`) is already corrected by T651f.
- `std/async/waker_qa/qa_wake_during_poll.ax` can report a lost wake natively on a loaded machine (seen once, above).
- Stage-1 `AX_FT`/`AX_DT` copies also exist in the sources under `tests/perf` (out of scope by the task).

## Files changed
- std/sys/windows/fs.ax
- std/sys/windows/io.ax
- std/sys/windows/self_process.ax
- tests/std/handle_tables/handle_tables.ax
- tests/std/handle_tables/handle_tables_env.py
- tests/std/handle_tables/handle_tables_env.test
- tests/std/handle_tables/handle_threads.ax

STATUS: COMPLETE round=0
