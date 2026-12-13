# T515 report

## Summary

Implemented the E13.3 freestanding boot-without-std and modular runtime composition conformance suite under `tests/conformance/p13/e13_3_freestanding_runtime` (covering `REQ-FFI-005`, `REQ-FFI-008`, `REQ-FFI-066`, `REQ-ABI-031`, `REQ-ABI-102`, per `spec/SPEC-52-freestanding-runtime-composition.md` and `ADR-0058`):

- **End-to-end freestanding boot binary (`boot_ring_buffer.ax`)**: Compiles with `--profile freestanding`, defines `@entry`, `@panic_handler`, `@section` (`.boothdr`, `.fwdata`, `.fwtext`), `@used`, `@no_mangle`, `@naked`, and `extern "interrupt"` handlers (`timer_irq`, `fault_irq`), exercises `.text`/`.rdata`/`.data`/`.bss` plus custom sections, formats structured boot telemetry into a 64-byte wrap-around ring buffer via `std.core.fmt.BufWriter` without OS/heap, and exits cleanly with `73` in `--interp`, `[native]`, and `[native-O1]`.
- **Kernel profile boot (`kernel_profile_boot.ax`)**: Certifies the unified Axiom semantic model (`REQ-FFI-066`) under `--profile kernel` with `@entry`, `@panic_handler`, `@section(".kboot")`, `@used`, `extern "interrupt"`, lock-free `Atomic`, and heap-free `BufWriter`, exiting with `59` across `--interp`, `[native]`, and `[native-O1]`.
- **Modular runtime composition (`runtime_composition_alloc_dma.ax`)**: Exercises `--profile freestanding` with `@global_allocator` (`StaticBumpAllocator` over static arena driving `Box`/`Vec` with zero OS heap), independent local `FixedBufAllocator` (`AllocBox`/`VecIn`), two distinct `ForeignBox<T, A>` / `ForeignDeleter` domains (`REQ-FFI-005`, `REQ-FFI-008`), and `DmaBuffer<T>` / `DmaTransfer<T>` polled transfer with memory/cache completion barriers, exiting with `84` across `--interp`, `[native]`, and `[native-O1]`.
- **Freestanding `@panic_handler` `PanicInfo` delivery (`panic_handler_ring_info.ax`)**: Verifies `PanicInfo` (`message`, `file`, `line`, `col`) formatting into a static ring buffer via `BufWriter` with zero heap allocation (native-only due to explicit `@link("kernel32")` `ExitProcess`, exiting `77`).
- **PE32+ & object-level audit oracle (`freestanding_pe_audit.test`, `freestanding_pe_audit_oracle.py`)**: Independently verifies via PE header inspection and GNU `objdump -p/-d/-t` that `boot_ring_buffer.ax`, `kernel_profile_boot.ax`, and `runtime_composition_alloc_dma.ax` emit **zero** DLL imports (Import Directory `(0, 0)`, IAT `(0, 0)`, no `.idata`, no `DLL Name:` / `KERNEL32` / `MSVCRT` / `UCRTBASE` / `VCRUNTIME`), that custom `@section`s are sorted after standard sections with exact flags and `@used` byte retention, that `.bss` occupies 0 file bytes, that `@naked` emits no prologue/epilogue/`ret`, that `extern "interrupt"` preserves all 15 GPRs and terminates with `iretq` (no `ret`), and that native and `--interp` exit codes agree.
- **Negative conformance UI tests**:
  - `ui_freestanding_forbidden_caps.ax`: rejects reachable ambient OS I/O, global heap allocation without `@global_allocator`, `@blocking`, thread creation, and `@thread_local` under `--profile freestanding` (`AX_DRIVER_PROFILE_FORBIDDEN_CAP`), while permitting unreachable dead helpers.
  - `ui_freestanding_forbidden_imports.ax`: rejects Layer-3 hosted OS imports (`std.{os,io,fs,net,process,thread,env,time}`) under `--profile freestanding` (`AX_NAME_FREESTANDING_FORBIDDEN_IMPORT`), while permitting `std.core`.
  - `ui_interrupt_forbidden_ops.ax`: rejects direct/transitive heap allocation (even with `@global_allocator`), blocking, thread creation, ambient OS I/O, `.await`, and `Drop` glue calling `heap_free` inside `extern "interrupt"` (`AX_UNSAFE_INTERRUPT_FORBIDDEN_OP`, `REQ-ABI-102`).
  - `ui_entry_panic_alloc_contracts.ax`: rejects invalid `@entry`, `@panic_handler`, `@naked`, and `@section("")` contracts (`AX_TYPE_ENTRY_SIGNATURE`, `AX_TYPE_INVALID_PANIC_HANDLER`, `AX_TYPE_INVALID_NAKED_FN`, `AX_TYPE_INVALID_SECTION`).
  - `ui_dma_active_conflict.ax` & `ui_dma_active_write_conflict.ax`: reject CPU read (`view`) and CPU write (`mut_view`) access to a `DmaBuffer<T>` while a `DmaTransfer<T>` is in flight (`AX_CAP_DMA_ACTIVE_CONFLICT`). Split into separate read/write UI tests because the ownership pass stops after the first function with an error, and one behaviour per UI test matches `axiom-testing`.

## Files changed
- tests/conformance/p13/e13_3_freestanding_runtime/boot_ring_buffer.ax
- tests/conformance/p13/e13_3_freestanding_runtime/freestanding_pe_audit.test
- tests/conformance/p13/e13_3_freestanding_runtime/freestanding_pe_audit_oracle.py
- tests/conformance/p13/e13_3_freestanding_runtime/kernel_profile_boot.ax
- tests/conformance/p13/e13_3_freestanding_runtime/panic_handler_ring_info.ax
- tests/conformance/p13/e13_3_freestanding_runtime/runtime_composition_alloc_dma.ax
- tests/conformance/p13/e13_3_freestanding_runtime/ui_dma_active_conflict.ax
- tests/conformance/p13/e13_3_freestanding_runtime/ui_dma_active_write_conflict.ax
- tests/conformance/p13/e13_3_freestanding_runtime/ui_entry_panic_alloc_contracts.ax
- tests/conformance/p13/e13_3_freestanding_runtime/ui_freestanding_forbidden_caps.ax
- tests/conformance/p13/e13_3_freestanding_runtime/ui_freestanding_forbidden_imports.ax
- tests/conformance/p13/e13_3_freestanding_runtime/ui_interrupt_forbidden_ops.ax

## Tests

All commands executed inside `build-snap-T515` (refreshed via `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T515`, `HEAD 526bed6 + 12 changed`):

- Targeted E13.3 conformance suite (`--no-cache`):
  `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter conformance/p13/e13_3_freestanding_runtime --no-cache -j 2 --verbose`
  Result: `TOTAL 18 PASS 18 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (all native run tests pin non-zero computed exit codes `73`, `59`, `77`, `84`; `freestanding_pe_audit.test` checks `stdout-contains: E13-3-PE-AUDIT ok` and verifies zero DLL imports via `objdump -p`).
- Smoke suite:
  `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --smoke -j 2`
  Result: `SMOKE seed=1110159733 always=3 groups=33`, `BASELINE OK`, `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`.
- Architecture layer check:
  `python tools/archcheck.py` -> `archcheck: 271 files scanned, 0 violations`.
- Requirement coverage:
  `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict` -> `gaps: 0`, `COVERAGE OK`.
- Harness check:
  `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK`.

## Spec deviations

none

## Follow-ups

none

STATUS: COMPLETE round=0
