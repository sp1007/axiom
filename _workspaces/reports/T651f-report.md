# T651f — no direct kernel32 calls; default target = host; Linux compiler bundle

(in progress; state of 2026-12-25 08:30; rewritten after the file was truncated by a stop)

## Done (main tree; build-snap-T651f holds the same files)
- `compiler/driver/pipeline.ax`: the `extern "system"` block is gone. OS memory counters come from
  `host.process_memory`, `--low-memory` children from `host.process_run_self`. The initial `ctx.target` is the host.
- `compiler/driver/opts.ax`: `driver_host_target()` (from `host.os_kind`); an empty `--target` means the host.
- `compiler/driver/target_linux.ax`: `set_executable` after the image is written (AXS-ELFS-035);
  `run_report_foreign_target`.
- `tests/selfhost/bundle_common.py`: `build_prelude_text(target=...)`, Linux provider set, `@no_mangle` on
  `__ax_linux_stack0`, forwarding bodies for the host services that axiom0 does not know.
- `gen_driver_tests.py`, `gen_obj_link_driver_tests.py`: pass the target on (`axiomc_bundle_text(target)`).
- New test `tests/driver/default_target/`.

## Decisions
- `run` with a target this host cannot run (AXS-ELFS-059): the file is built, named in `AX_TARGET_UNSUPPORTED_OP`, not
  started; exit 2. A compile error keeps its own exit code and no file is written.
- The Linux provider files are used in the bundle as they are; only `__ax_linux_stack0` gets `@no_mangle`, because the
  image writer finds it by name and in the bundle it counts as a program's own item.
- Only the host services that axiom0 does not know get a forwarding body in the bundle.

## First step result (compiler built from HEAD 3cb71465, the bundle of HEAD, `--target x86_64-linux`)
One kind of refusal only: 119 x `AX_TARGET_UNSUPPORTED_OP` "`@link` declarations" (the kernel32 heap shim and providers
of std/sys/windows in the bundle, and the extern block of pipeline.ax). With the new Linux bundle the only other error
was a use after move in my own new code (fixed). That compile took about 10 minutes at 650 MB working set, against
about 140 s for a Windows stage 2; still to be measured with `--time-passes`.

Compiler of HEAD built in the snapshot before the change: FIXED-POINT (O1)
`f1f765598199e1deee0913d012b897d48f5d0ae74b207f96764e135e30ebdd01`, STAGE0-GUARD OK.

## Next
1. Running: `sh <scratchpad>/T651f/withlock.sh 4096 python -u tools/build_axiomc.py --full-chain --stage 3 --target
   x86_64-linux --time-passes` in build-snap-T651f, log `<scratchpad>/T651f/new-build.log`.
2. `--low-memory` fixed point (same command with `--low-memory`, without `--target`), `--mem-report` fields.
3. Linux acceptance in WSL with `build-snap-T651f/build/linux/axiomc`.
4. `python tools/taskgate.py --task T651f --changed @changed.txt --compiler build/axiomc2.exe -j 2` in the snapshot.

`<scratchpad>` = `C:\Users\sp\AppData\Local\Temp\claude\s\392722426017\scratchpad`. In `T651f/`: `head.exe` (compiler
of HEAD), `withlock.sh <MB> cmd` (takes BUILD-LOCK), `files.txt` (changed files to copy into the snapshot).

## Patch for tools/bootstrap.py (not applied in the main tree)
File: `_workspaces/parked/T651f/bootstrap.patch` (`git apply --check` passes on the main tree of 08:30). It is applied
in build-snap-T651f only. It also changes `tools/tests/build_axiomc/test_t651a.py` (the stub of `load_bundle_text`);
both files are outside `paths:` now and must go together. Content: `load_bundle_text(root, target=None)` gives the
bundle with the providers of `target` (None: of this host), and `cross_build` passes its target. Without it the cross
build and a build on a Linux host compile the Windows bundle.

## Files changed
- compiler/driver/pipeline.ax
- compiler/driver/opts.ax
- compiler/driver/target_linux.ax
- tests/selfhost/bundle_common.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py
- tests/driver/default_target/default_target.py
- tests/driver/default_target/default_target.test
- _workspaces/reports/T651f-report.md
