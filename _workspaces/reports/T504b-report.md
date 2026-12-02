# T504b report — GNU-ld cross-link regressions from T504

Task: fix B1 (`__imp_<fn>` for program-defined `extern "C" fn`) and B2 (dynamic `@addr(base + off)` crash under GNU ld).
Round 0. Everything below was built and run in `build-snap-T504b` (HEAD ccb32b1 + the files listed below).

## Root causes

### B1 — defined `extern "C" fn` referenced as `KERNEL32.dll$<fn>`
`lb_format_fn_item_sym_name` (LIR builder) gives every item with an ABI and no `@link` the default name `KERNEL32.dll$<fn>`;
the definition itself is emitted as the bare symbol `<fn>`. In a self-link, `linker_rewrite_resolved_dollar_relocs` maps
`<dll>$<fn>` onto the defined `<fn>`. In `--emit=obj`, `pipe_lower_dll_imports_for_obj` instead turned every undefined
`<dll>$<fn>` into a `jmp [rip+__imp_<fn>]` thunk (`pipe_is_dll_import_sym` answers true for any `*.dll` prefix), so the object
referenced `__imp_cmp_i32`, `__imp_cmp_abs`, `__imp_twice` that no import library provides. The T504 programs were the first
to reference a *defined* C-ABI function (callbacks / `fn_addr`), which is why nothing failed before.

Fix (`compiler/driver/pipeline.ax`): new `pipe_is_local_extern_def_ref` classifies by the item's definition: an HIR fn item with
an ABI, a body and no `@link` whose name equals `<fn>`, and no bodiless `@link` declaration of the same name (a genuine import
that merely collides keeps its own `<dll>$` prefix and stays an import, T541 rule). For such a reference
`pipe_lower_dll_imports_for_obj` now turns the undefined symbol into a local alias of the definition (section, value, size
copied; `pipe_find_defined_sym` finds the definition), so every call and every value use is a direct REL32 / ADDR64. No test
names or constants are special-cased.

### B2 — shadow address left the user address space (the object was fine; the runtime path assumed the self linker's base)
Case that applied: the "object / runtime path depends on the self linker's layout" branch of the task, not layout-dependent UB.
Evidence (baseline compiler, HEAD): `ld -m i386pep` marks the image `DYNAMIC_BASE | HIGH_ENTROPY_VA` (`objdump -p`:
`DllCharacteristics 0x160`), so the image loads near the top of the user space (`fn_addr(foo)` printed 140695576973536 =
`0x7ff63de310e0`, stable across 3 runs), while the self-linked PE sits at `0x140000000` (5368717536). The native `@addr`
lowering (`lb_fixed_xlat`) redirects a committed, non-writable page (the image's `.text`) to the shadow address `A + 2^40`
= `0x80f63de310e0` > `0x800000000000` (2^47, end of user space) in the GNU image, so the backing `VirtualAlloc` fails and the
first overlay store faults (`0xC0000005`). The self linker never exceeded 2^47, so only the cross-link oracle saw it.
The programs themselves are valid and layout-independent (every overlay is an offset inside the code page, redirected to
shadow memory by design), so the 4 tests are unchanged.

Fix (`compiler/lir/builder.ax`, `lb_fixed_xlat`): shadow address `A ^ 2^44` instead of `A + 2^40`. It stays below 2^47 for any
`A` below 2^47, never equals `A`, and needs no branch. Shadow addresses are never observable (address-taking keeps the nominal
address), so no expected output changes.

## Regression tests (`tests/link/gnu_ld_t504/`)
- `gnu_ld_t504.test` + `gnu_ld_t504_oracle.py`: reuses the helpers of `tests/link/dll/gnu_ld_run_oracle.py` (not modified), builds
  `axiom_rt.obj` and the host-provider lib, then for each of the 7 T504 programs and the 2 programs below checks that the `.obj`
  has no `__imp_<fn>` for a function it defines, links with GNU `ld`, and that gnu.exe equals self.exe (exit code, stdout,
  stderr) and the declared `// stdout:`.
- `b1_import_and_local_callback.ax`: imports a C function (msvcrt `abs`) and defines an `extern "C" fn` that is called directly and
  used as a value (`fn_addr` equality).
- `b1_callback_value_only.ax`: the defined callback is only referenced by value (passed to `qsort`), never called by Axiom.
These two are also ordinary native `// test: run` programs (native, native-O1).

On HEAD (baseline `axiomc2.exe` of the snapshot, before the fix) the new test fails, 9/9:
`ffi/callback_qsort.ax: object imports functions it defines itself: ['__imp_cmp_i32']` (likewise `cmp_abs`, `twice`,
`by_value`, `add_abs`) and the 4 `@addr` programs `gnu.exe rc=0xc0000005 ... != self.exe rc=0x0`.
After the fix: `GNU-LD-T504-ORACLE ok (9 programs)`.

## Results (snapshot `build-snap-T504b`, compiler `build/axiomc2.exe`, built by `python tools/build_axiomc.py --out build`; fixed point B==C OK)
- `axtest -j 2 --no-cache link/dll/gnu_ld_run.test link/gnu_ld_t504`: `TOTAL 6 PASS 6 FAIL 0` (`link/dll/gnu_ld_run.test` PASS, all 1246 programs).
- `axtest -j 2 --no-cache run/ffi/ run/unsafe/ link/ conformance/p13/`: `TOTAL 225 PASS 222 FAIL 0 SKIP 3`.
- The 7 programs, all declared modes (`interp`, `native`, `native-O1`): `TOTAL 18 PASS 18 FAIL 0`, `WEAK-NATIVE 0`.
- `python tools/taskgate.py --task T504b ...` (affected selfhost groups abi/backend/driver/lir/obj_link_driver, modules, run/native, smoke,
  archcheck): `Failing ids: none`, `archcheck: 252 files scanned, 0 violations`, `TOTAL 359 PASS 348 FAIL 0 SKIP 11`,
  `WEAK-NATIVE 0 in the task's own/changed tests`, exit 0.

## Notes / decisions
- Decision: classify by definition (item with body and no `@link`) rather than "bare symbol is defined", so a genuine `@link`
  import with a colliding local name stays an import.
- Decision: bit-flip shadow instead of choosing add or subtract by comparing with a limit (branch-free, same bijection for any base).
  Residual risk, unchanged from before: the shadow range could in principle coincide with another mapping; `VirtualAlloc`
  reserve fails harmlessly and the commit succeeds on existing RW memory only if something else lives exactly there.
- `tests/conformance/p13/e13_1_unsafe_ffi_addr` cases owned by T504a/T501a were not touched.

## Files changed
- compiler/driver/pipeline.ax
- compiler/lir/builder.ax
- tests/link/gnu_ld_t504/gnu_ld_t504.test
- tests/link/gnu_ld_t504/gnu_ld_t504_oracle.py
- tests/link/gnu_ld_t504/b1_import_and_local_callback.ax
- tests/link/gnu_ld_t504/b1_callback_value_only.ax
- _workspaces/reports/T504b-report.md

STATUS: COMPLETE round=0
