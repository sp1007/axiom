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
All on a snapshot of HEAD `bfabde0b` plus this change set.

| Command (in `build-snap-T651b`) | Result |
|---|---|
| `python tools/build_axiomc.py --stage 3` | rc 0; STAGE0-GUARD OK (axiom0-built and self-built compiler agree on 6 programs); FIXED-POINT (O1) `ee6ac9de...`, 13083136 bytes; 56 `AX_NAME_SHADOW_MODULE` warnings, none in `target_linux.ax` |
| `python tools/memgate.py --corpus full --compiler build/axiomc.exe --build-log <full.log>` | MEMGATE PASS, 8 workloads; b2_json_fmt_O1 heap_peak 24.83 MiB (+1.1 %) |
| `python tests/run/linux_x64/linux_x64.py build/axiomc.exe . <tmp> basic` | PASS 12 builds, 12 runs (includes std.path, std.fs, std.process, std.process.memory) |
| same, `freestanding` / `numeric` / `multi` / `examples` | PASS 2 / 28 / 8 builds (multi: multi-module, file list, `--low-memory`, repeat, byte-identical) / 6 builds |
| `python tests/ui/linux_target/linux_target.py build/axiomc.exe . <tmp>` | PASS 25 cases |
| Windows output, compiler of HEAD `bfabde0b` vs new one: 11 programs at `-O0`, `-O1`, `-O1 --low-memory` | 31 identical, 0 differ, 2 fail to build with both (first finding below) |
| `python tools/archcheck.py` | 0 violations |
| `python tools/taskgate.py --task T651b -j 2 --extra selfhost/driver selfhost/obj_link_driver run/linux_x64 ui/linux_target` | PASS: 229 ids, 337 results, 337 PASS, 0 FAIL, 0 SKIP; baseline OK; archcheck clean; memgate small PASS; 2524 s |
| `python tools/axtest.py --filter selfhost/obj_link_driver -j 1` | 10/10 PASS (the `selfhost/driver` ids ran inside the gate) |

The first bootstrap attempt failed in stage 1: axiom0 reads `sv.len < want.len {` as generic arguments. The line now
compares the other way round (`want.len > sv.len`).

The gate printed `UNKNOWN-ID` for the four group names given to `--extra` (it takes full ids); the two new groups were
its "own" tests anyway. 42 heavy selfhost ids are deferred by the gate to the periodic full run.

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
- tests/run/linux_x64/programs/host_services.ax.in
- tests/run/linux_x64/programs/panic.ax.in
- tests/run/linux_x64/programs/process.ax.in
- tests/run/linux_x64/programs/std_basics.ax.in
- tests/ui/linux_target/linux_target.py
- tests/ui/linux_target/linux_target.test

STATUS: COMPLETE round=0
