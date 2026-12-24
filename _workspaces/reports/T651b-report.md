# T651b report

## Summary
`axiomc build --target x86_64-linux` writes a static x86-64 ELF executable with std (milestone M1).

- Target names are read in one place (`driver_target` in `opts.ax`), giving a `DriverTarget { os }` record
  (AXS-ELFS-059). An unknown name lists the short names. Without `--target` the output is Windows, unchanged.
- Host providers come from `std.sys.linux.` or `std.sys.windows.` by target only (AXS-ELFS-057).
- New module `compiler/driver/target_linux.ax`: the rejections of AXS-ELFS-058 (`AX_TARGET_UNSUPPORTED_OP`, code 350),
  a few object fix-ups (no Windows symbol name reaches an image) and the link with `compiler.elf`.
- A Linux build always takes the single-object path (no per-module objects, no per-module `--low-memory` children), so
  normal, multi-module and `--low-memory` builds give the same bytes by construction (AXS-ELFS-056).
- Default executable name has no extension (AXS-ELFS-035). The JSON report names the target.
- Cache keys: the driver has no object cache that could mix targets (only in-memory comptime statistics).

## Tests
Compiler: one single-pass build of the snapshot sources (HEAD 41b3620 plus this change set, without T651e), 0 errors,
no warning from the new module. Hello world was also run by hand in Ubuntu-26.04; the test scripts call `wsl.exe --exec` (the default distribution), as
`tests/run/linux_sys` does.

| Command (in `build-snap-T651b`) | Result |
|---|---|
| `python tests/run/linux_x64/linux_x64.py <axc> . <tmp> basic` | PASS 10 builds, 10 runs |
| same, `freestanding` | PASS 2 builds, 2 runs |
| same, `numeric` (SSE2, SSE4.1, AVX2, float, math, i128) | PASS 28 builds, 28 runs |
| same, `multi` (multi-module package, file list, `--low-memory`, determinism) | PASS 8 builds, 4 runs |
| same, `examples` (wc, grep, json_fmt against the Windows build) | PASS 6 builds, 8 runs |
| `python tests/ui/linux_target/linux_target.py <axc> . <tmp>` | PASS 25 cases |
| Windows output, T651e compiler vs new one, same std: 8 programs at `-O0`, `-O1`, `-O1 --low-memory` | 22 identical, 2 fail to build with both (first finding below) |
| `python tools/archcheck.py` | 286 files, 0 violations |

Not run yet, all to be done after T651e is accepted (refresh the snapshot, then one build covers them):
`tools/build_axiomc.py --stage 3` (frozen axiom0 compiles the sources, fixed point, warning-free), `tools/memgate.py`,
the selfhost `driver` and `obj_link_driver` groups (module list changed in `gen_driver_tests.py`), and the task gate.
The new tests were run by calling their scripts directly, not through `tools/axtest.py`.

## Spec deviations
- AXS-ELFS-059: `run --target x86_64-linux` refuses and says which `build` command to use; it does not build the file
  itself.
- `--harden=cet` sets a PE header flag and has no effect on a Linux image (no diagnostic).
- The image is written with the host's default file mode; on a Windows host it needs `chmod 755` on Linux.

## Findings (not from this task)
- Windows: `build` of a multi-module program fails with `AX_LINK_UNDEFINED_SYMBOL` (`std.path.is_separator`,
  referenced by `shapes.obj`) when only a module other than the first calls a non-generic std function;
  `--low-memory` links it. The T651e compiler does the same.
- A function `-> i32` that ends in a call of `panic` (`-> never`) is refused with `AX_INIT_USE_UNINIT`.

## Follow-ups
- A Linux compiler self-build will need its own memory plan: the per-module `--low-memory` path is not used for Linux.
- Fix task for the first finding.

## Files changed
- compiler/diag/code.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/driver/target_linux.ax
- tests/selfhost/driver/gen_driver_tests.py
- tests/run/linux_x64/basic.test
- tests/run/linux_x64/examples.test
- tests/run/linux_x64/freestanding.test
- tests/run/linux_x64/multi.test
- tests/run/linux_x64/numeric.test
- tests/run/linux_x64/linux_x64.py
- tests/run/linux_x64/programs/files.ax.in
- tests/run/linux_x64/programs/freestanding.ax.in
- tests/run/linux_x64/programs/hello.ax.in
- tests/run/linux_x64/programs/panic.ax.in
- tests/run/linux_x64/programs/process.ax.in
- tests/run/linux_x64/programs/std_basics.ax.in
- tests/ui/linux_target/linux_target.py
- tests/ui/linux_target/linux_target.test

STATUS: BLOCKED waiting for T651e; bootstrap, memgate and task gate not run
