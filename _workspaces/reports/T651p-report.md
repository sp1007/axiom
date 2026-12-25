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

## State at 2026-12-26 ~00:50 (paused for the usage limit)

Done:
- No-seed full chain build in `build-snap-T651p/build-full` (empty cache dir): `FIXED-POINT (O1) OK`
  (sha256 `ae630e2221f4e3c8...`). Total 2956 s, of which 875 s waiting for BUILD-LOCK; stage 1 reduced 448 s, stage 1
  complete 649 s, stage 2 496 s, stage 3 193 s (machine fully loaded). Log: `build-snap-T651p/build_t651p.log`.
- The reduced stage-1 bundle failed in that build (`stage-1 stub reached #00259` =
  `compiler.mir.builder.mb_emit_storage_dead`, not code of this task) and the build fell back to the complete bundle.
- With the compiler of T799l (copy) and this task's std: `handle_tables.ax` right at -O0, -O1 and interp;
  `handle_threads.ax` right at -O0, -O1 and interp; the environment script passes. With the old std the same program
  dies with `AX_FT=1000` (segmentation fault), so the test fails before the change.

Left to do:
1. Run the task's tests and the gate with `build-snap-T651p/build-full/dir_stage2_O1/axiomc2.exe`
   (`python tools/taskgate.py --task T651p --compiler <that> -j 2` inside the snapshot; `python
   tools/axtest.py --compiler <that> -j 2 tests/std/handle_tables`). Run the snapshot command first if HEAD moved.
2. Check the `STAGE0-GUARD OK` acceptance line (the full chain log does not print it).
3. Delete `build-snap-T651p/build-full`, finish this report.

## Follow-ups

- `tests/std/fs/qa_binary_file_buf.ax` carries its own copy of the old provider code (environment-variable tables), so it
  still fails with `AX_FT=x`. It is outside this task's paths; architect may file a task to delete the copy.
- `tests/perf/memory/stage1_stubs.txt` at HEAD is stale (stub `mb_emit_storage_dead` is reached), which costs every
  full-chain build a second stage 1.
- Stage-1 `AX_FT`/`AX_DT` copies also exist in the sources under `tests/perf` (out of scope by the task).

## Files changed
- std/sys/windows/fs.ax
- std/sys/windows/io.ax
- std/sys/windows/self_process.ax
- tests/std/handle_tables/handle_tables.ax
- tests/std/handle_tables/handle_tables_env.py
- tests/std/handle_tables/handle_tables_env.test
- tests/std/handle_tables/handle_threads.ax

STATUS: IN PROGRESS round=0
