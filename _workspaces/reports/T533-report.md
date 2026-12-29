# T533 report — E13.7 module-relative host EXE + test DLL conformance suite (impl round 0)

## Summary

Built the end-to-end conformance suite in
`tests/conformance/p13/e13_7_module_relative/` (the only path in scope; no
compiler/std changes were needed on top of T531/T532):

- `module_relative_interp.ax` — interp leg (`modes: interp`,
  `AXIOM_INTERP_MODULES=game_host.exe=0x180000000`): simulated host function
  and `@repr(C)` state at base+RVA; plugin overlays
  `@at(image("game_host.exe") + RVA)` for the host fn and state plus
  `@at(image_self() + RVA)` for its own table; calls the host function,
  mutates host state and sums the self table with ordinary syntax. Exact
  stdout `1 1 1 1 | 83 41 10`, exit 0.
- `module_relative_missing_interp.ax` — negative interp leg: binding
  `@at(image("nonexistent_host.exe") + 0x1000)` fails initialisation before
  user code: `AX_UNSAFE_MODULE_NOT_LOADED`, exit 101, no user output.
- `module_relative_conformance.test` +
  `module_relative_conformance_oracle.py` — native leg. Cross-compiles
  `game_host.exe`, `mod_plugin.dll` and `bad_plugin.dll` with
  `--target x86_64-windows` on every host and structurally verifies entry
  RVA, KERNEL32 `GetModuleHandleW` import, exports, and the descriptor
  entries for `game_host.exe` / `nonexistent_host.exe` (writable
  zero-initialised slot, DIR64 relocs on both pointer fields). The oracle
  also re-runs both interp legs with exact stdout/exit/stderr checks. On
  Windows it executes the host: phase 1 prints `host_add`/`HOST_STATE` RVAs
  computed as `fn_addr(item) - image_self()` /
  `static_addr(item) - image_self()` (REQ-OWNER-008); `mod_plugin.dll` is
  rebuilt binding those RVAs plus its `image_self()`-relative ping/table
  RVAs (export RVA + initialised-bytes table location, iterated to a fixed
  point); phase 2 `LoadLibraryW(mod_plugin.dll)` resolves at attach,
  `plugin_run(40)` calls back into the host, mutates host state
  (gold 40 → 41) and sums its self table (return 94), and
  `LoadLibraryW(bad_plugin.dll) == NULL` because DllMain returns FALSE for
  the missing `nonexistent_host.exe` binding. Host exit code 42 on success.

All new pointer bindings in the generated Axiom sources carry explicit type
annotations (CI #318 lesson).

## Verification (snapshot `build-snap-T533`, Linux, python3, -j2)

- Snapshot created at HEAD `8e7a2416`; stage-3 build in snapshot:
  FIXED-POINT (O1) OK sha256 `f9e61fe18c6b13d8…` (7,991,808 bytes) — same
  compiler as T532, this task adds tests only.
- Direct interp probes with the snapshot compiler: positive prints
  `1 1 1 1 | 83 41 10` exit 0; missing prints
  `panic: AX_UNSAFE_MODULE_NOT_LOADED: module 'nonexistent_host.exe' is not
  loaded` exit 101.
- Targeted: `axtest --compiler build/axiomc2 --exclude-requires
  axiom0-internal -j 2 --no-cache --filter e13_7_module_relative` →
  TOTAL 3 PASS 3 FAIL 0, **WEAK-NATIVE 0** (interp legs exact-output; native
  oracle structural + interp on Linux, real `LoadLibraryW` execution on
  Windows).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5, WEAK-NATIVE 0.
- `tools/archcheck.py`: 511 files scanned, 0 violations.
- `harness_check.py`: HARNESS OK.

## Notes / limits

- Native execution leg runs on Windows (CI); on Linux the PE images are
  cross-compiled and structurally verified, matching the T532 oracle
  pattern. The suite deliberately does not join `tests/windows-only.list`
  (outside T533 paths, and the interp + structural legs run everywhere).
- Overlay fn names in the interp leg use the short `tgt`/`ovl` pair: the
  pre-existing oracle name-dependent dispatch issue recorded in the T531
  report is untouched by this task.

## Files changed

- tests/conformance/p13/e13_7_module_relative/module_relative_conformance.test
- tests/conformance/p13/e13_7_module_relative/module_relative_conformance_oracle.py
- tests/conformance/p13/e13_7_module_relative/module_relative_interp.ax
- tests/conformance/p13/e13_7_module_relative/module_relative_missing_interp.ax

STATUS: COMPLETE round=0
