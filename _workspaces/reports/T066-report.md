# T066 Report — SysV AMD64 C ABI & ELF64 `.o`/`.a` Emit/Link on `x86_64-linux`

## Summary

Implemented `CallConv.SysV64` classification and lowering (`SPEC-80 AXS-ELFS-010..020`, `ADR-0068 D2`) at the `extern "C"` / `extern "system"` boundary on `x86_64-linux` (definitions, direct calls, and indirect function-pointer calls), while keeping the shared Axiom calling convention (`compiler/abi/win64.ax`) for plain `fn` and byte-identical Windows output. Wired `--emit=obj`, `--kind obj`, `--kind lib` to emit ELF64 `.o` and GNU `.a` archives using `T066c`'s `compiler/elf/{object,archive}.ax`, and enabled `.o`, `.a`, `-L`, and `-l` inputs on `x86_64-linux`.

## Key Changes

1. **SysV AMD64 ABI (`compiler/abi/sysv64.ax`, `compiler/abi/mod.ax`):**
   - Added eightbyte classification (`NO_CLASS`, `INTEGER`, `SSE`, `MEMORY`) with associative merge rules for scalars, pointers, fat pointers, arrays, and structs up to 16+ bytes.
   - Added parameter assignment (`RDI, RSI, RDX, RCX, R8, R9`, `XMM0..XMM7`, stack copy with 0 shadow space and 0 red zone — never touches memory below `rsp`).
   - Added return classification (`RAX`, `XMM0`, `RAX:RDX`, `XMM0:XMM1`, `RAX:XMM0`, `XMM0:RAX`, hidden `sret` pointer in `RDI` returned in `RAX`).
   - Added `lir_lower_sysv64_abi_in_arena` encoding `AL` vector register count and SysV return metadata on calls and definitions.
2. **Backend Lowering (`compiler/lir/builder.ax`, `compiler/target/x64/isel.ax`, `compiler/target/x64/frame.ax`, `compiler/backend/session.ax`):**
   - Added `lir_lower_ext_opt_sysv` to allocate local copy slots for indirect SysV incoming aggregates, initialize `(*ainst).val.v = LIR_VREG_NONE` for scalar incoming params, and capture all incoming SysV `LIR_INST_ABI_ARG`s before emitting any `emit_store` (preventing `emit_store` from clobbering `RCX`, the 4th SysV integer argument).
   - Updated `x64/isel.ax` (`x64_isel_raw_sysv_in_arena`, `x64_isel_opt_sysv_in_arena`) to lower SysV reg/pair/mem args, `sret` in `RDI -> RAX`, `AL` setup before `call`, and dual-register returns, while keeping `callee_ret_in_mem` strictly tied to `SYSV_RET_SRET` on SysV definitions.
   - Tagged `X64MI.call_abi = ABI_KIND_SYSV64` on SysV calls so `x64/frame.ax` treats `rdi`, `rsi`, and `xmm6..xmm15` as clobbered (`SYSV64_ALL_CALLER_SAVED_MASK`) and respects `SYSV64_ARG_REG_MASK`.
   - Added `backend_lower_fn_to_mc_checked_target` in `compiler/backend/session.ax`.
3. **Driver & Linker (`compiler/driver/target_linux.ax`, `compiler/driver/stages/build.ax`, `compiler/driver/stages/inspect.ax`):**
   - Wired `--emit=obj` (`inspect.ax` and `build.ax`), `--kind obj`, and `--kind lib` to emit ELF64 `.o` (`elf_obj_write_to_buf`) and deterministic GNU `ar` `.a` (`gnu_ar_write_to_buf`).
   - Implemented `linux_link_with_inputs` with demand-driven fixed-point archive extraction for `.o`, `.a`, `-L`, and `-l`.
   - Removed `.o`, `.a`, `-L`, `-l`, `--kind obj`, `--kind lib`, `--emit=obj`, and bodyless `extern "C"` declarations from the `AXS-ELFS-058` rejection list; kept `.so`/`.so.*`, `--kind dll`, `--rt-obj`, `--panic unwind`, `--stack-protector`, and `@link` rejected.
4. **Tests (`tests/run/linux_c_abi/`, `tests/ui/linux_c_abi/`):**
   - C fixture `c_abi.c`, compiled by the test with `clang --target=x86_64-linux-gnu -c -O1 -ffreestanding -fno-stack-protector -mno-red-zone`.
   - 30 bidirectional checks running at both `-O0` and `-O1` in WSL Ubuntu via `wsl.exe --exec`: 1–10 int args, 1–10 float args, mixed int+float args, structs 1–24 bytes in every SysV class (both arg and return directions), hidden `sret`, caller-saved clobber (`rdi`, `rsi`, `xmm6..xmm15`), C->Axiom callback preserving `rbx`/`rbp`/`r12..r15`, and indirect fn-ptr call, plus `--kind obj` and `--kind lib` magic checks.
5. **Supporting fixes for bootstrap & registration:**
   - Registered `compiler.abi.sysv64`, `compiler.elf.object`, `compiler.elf.archive` in the bootstrap bundle lists (`tests/selfhost/driver/gen_driver_tests.py`, `backend/gen_backend_tests.py`, `isel/gen_isel_tests.py`, `abi/gen_abi_tests.py`).
   - Fixed `while b.len < target` -> `while target > b.len` in `compiler/elf/object.ax` for `axiom0` parser compatibility.
   - Fixed `AX_LINK_BAD_ARCHIVE` / `AX_LINK_LIBRARY_NOT_FOUND` import path in `compiler/driver/target_linux.ax`.

## Round 1 (fixes for T066-qa.md)

1. Archive extraction (`target_linux.ax`): a member is pulled when its symbol is an undefined global or the target of an undefined relocation. Tested with `-L`/`-l` on a `--kind lib` archive and on a three-member `ar` archive (dependency stored before its user; an unused member with an unresolved reference stays out).
2. Liveness (`frame.ax`): SysV calls use `SYSV64_ARG_REG_MASK` plus `RAX`/`AL`. `RDX`/`XMM1` count as live at `ret` only for a SysV two-register return (the `RET` is tagged in `isel.ax`), so other functions are unchanged.
3. `.test` manifests now use `cmd:` form; `main.ax` carries `// test: helper`.
4. `c_abi.c` is compiled into the temp directory; the ignored `c_abi.o` in the source tree was deleted.
5. `tests/ui/linux_target/` refusal cases updated (the two files are in T066 `paths:`).
6. New runtime checks: real `va_arg` variadic callee, pure-SSE `struct { float; float; }` both ways, nine ints and nine doubles from C kept live across a direct SysV call and across a plain function that calls C.

Two further defects found while testing, both fixed:

- **Uninitialised `X64MI.call_abi`.** The nine inline MI allocators in `isel.ax` never set the new field, so on every target (Windows included) a `CALL`/`RET` could read arena garbage. Found by the Windows byte comparison (`tests/run/float_const/statics.ax` at the default level). All nine now set 0.
- **Callee-saved registers around SysV calls (`-O1`).** An Axiom-convention function that calls a SysV function did not save `RSI`, `RDI`, `XMM6..XMM15` for its own caller. Frame lowering now adds them for SysV calls (checked by `objdump`). `-O0` needs no change: it saves all GPRs and keeps no value in `XMM6..XMM15` across a call.

## Verification (round 1, `build-snap-T066/`)

- Build: fixed point `axiomc2 == axiomc3` (7491584 bytes, sha256 `fb0102baf4c5247a`), STAGE0-GUARD OK.
- Targeted tests `run/linux_c_abi`, `ui/linux_c_abi`, `ui/linux_target`: 4 of 4 PASS (WSL, `-O0` and `-O1`).
- `axtest.py --smoke -j 2`: 61 of 61 PASS. `archcheck.py`: 294 files, 0 violations.
- Windows identity against `build-snap-T592/build/axiomc.exe`: 62 run programs at default, `-O0`, `-O1` (186 comparisons) and the whole compiler bundle at `-O1`: all byte-identical.
- Observation: the reduced stage-1 bundle fails on `tests/run/str/hello.ax` (stub #00457) and `build_axiomc.py` falls back to the full bundle with a warning. The stub list lives in `tools/bootstrap.py`, outside this task's paths; whether HEAD has the same warning was not checked.
- Axiom has no `...` in declarations, so a variadic C function is declared with the fixed list of the call shape; `AL` is set on every SysV call.

## Round 2 (fixes for T066-qa.md, Round 1)

| # | Finding | Result |
|---|---|---|
| 1 | runtime stubs | `__ax_linux_clone` reads the SysV registers. For a Linux image `elf_add_sysv_runtime_stubs` (called by `linux_link_with_inputs`) defines a SysV `__ax_panic_hook_set` and an `axiom_panic` that passes the hook its arguments in both conventions, because the slot may hold a plain `fn` or an `extern "C" fn`. The default stubs, which `link/elf_image` links with Win64 objects, are unchanged. Stub bytes were compared with GNU `as` |
| 2 | `i128`, `str`, slice views | the call side takes a value from its slot and an address through a register, by the type of the vreg; the definition copies all bytes. Both isel paths |
| 3 | 128-bit vectors | new class SSEUP: one XMM register. A 256-bit vector uses a YMM register when AVX is enabled in the function, otherwise the stack; no `VZEROUPPER` is put between a YMM argument or result and its `CALL`/`RET` |
| 4 | structs of 4096 bytes and more | the size is in `LirInst.bit_width`, the offset has 32 bits; no mask |
| 5 | `f16` | supported, class SSE (psABI) |
| 6 | `--kind lib` | archives a foreign `.o`. A `.a` input, and any input of `--kind obj`, is an error that says what to do (never dropped) |
| - | `isel_insert_vzeroupper` | sets `call_abi` and `unwind_bb` |
| - | `tools/affected_map.txt` | the rows of abi, backend, driver, elf, lir and target select the Linux groups; `--check-map` OK, taskgate self-tests 57 of 57 |

Other std externs and stubs checked for the mismatch of finding 1: only `std/sys/linux/{thread,fiber}.ax` declare linker stubs `extern "C"` (the two above). Two more cases existed and are fixed:
an `extern "C"` `@panic_handler` got `PanicInfo` in RCX only (an adapter now moves it to RDI); a program's own `@no_mangle extern "C"` `axiom_panic`, `__ax_host_print` or
`__ax_host_print_int`, which compiled code calls with Axiom registers, is refused with the text to change.

### Further defects found and fixed

- **Result slot too small.** A SysV function that returns more than 8 bytes in registers (16-byte struct, `i128`, vector) had 8 bytes for its result and overwrote saved registers of its caller. New test `keep`, written in assembly, checks `rbx`, `rbp`, `r12..r15`.
- **Relocations of C objects.** The reader turned every unknown type into "none" and the link ignored it. `GOTPCREL`, `GOTPCRELX`, `REX_GOTPCRELX`, which clang writes for the address of an external function,
  left a zero displacement: the program called garbage. They now read a constant in `.got`. `R_X86_64_32` was too small by the image base and `R_X86_64_32S` was dropped (`-fno-pic` code): fixed. Other types are errors.
- **C thread-local variables** linked and crashed. They are now an error that names the relocation type and says to remove `__thread`.
- **`--kind lib` and `--kind obj` skipped the Linux checks and rewrites**, so `@thread_local` kept the Windows `gs:[0x58]` code and `@link` was accepted. They now use the same path as an executable. `axiom_panic` of a freestanding library
  goes to the `@panic_handler` of the executable, or traps without one.

New test `run/linux_c_abi/sysv_runtime` covers all of this at `-O0` and `-O1` against C compiled by clang.

Known limits: caller and callee must agree on AVX for 256-bit vectors (as in C); 512-bit vectors always go to the stack; weak undefined symbols of C objects are reported as undefined.

### Verification (round 2, `build-snap-T066/`, sources equal to the main tree for every file listed below)

- Official build: `RC=0`, `FIXED-POINT (O1) OK` `0d27da11e98523a8`, `STAGE0-GUARD OK`. The reduced stage-1 bundle failed (stale stub list, T588) and the full bundle was used, as expected.
- Linux: all `linux`/`elf` ids plus `link/objdump_validate`, `--no-cache`: 34 PASS, 0 FAIL, and `build_native/linux_host` (skipped in that run) PASS after a cross build. This includes `qa_sysv_edge`, `qa_sysv_fuzz` and
  the thread and fiber tests of finding 1. Not run: `perf/typeck_scaling/qa_linux_first_error`, which is in the baseline (T799u).
- `sysv_runtime` is live: the round-1 compiler fails it with 12 mismatches (measured before the thread-local and library cases were added).
- Windows output against `build-snap-fullrun-18/build/axiomc2.exe` (`537a225b04a72b7b`): 214 programs x 6 option sets (`-O0`, `-O1`, `-O2`, `--kind obj`, `--panic unwind`, `+avx2`) = 1284 comparisons, 1266 of them images,
  0 different. The other 18 are builds that fail with the same exit code. The HEAD compiler and the new one also build the same compiler image from the T066 bundle (seed stage A = `0d27da11`).
- Smoke: 61 PASS, `BASELINE OK`. archcheck: 0 violations.
- selfhost `abi backend driver isel link lir obj obj_link_driver`: 44 PASS, 3 FAIL, all in `obj_link_driver`:
  - `qa_obj_link_driver_diff.ax` native and native-O1, exit 103: in the baseline (T442a).
  - `qa_t442_obj_link_driver_bounds.test`: **not in the baseline, but it fails at HEAD too**. The HEAD compiler gives the same message (292 bytes, expected 302), both compilers write the same object, and the expected blobs of both snapshots are equal.
    For the architect: add it to T442a and to the baseline.
- `taskgate` was not run; QA runs the full gate.

### Text for the architect (SPEC-80, outside this task's paths)

- **AXS-ELFS-020**, replace the last sentence ("Until T066 is done, ... (`AXS-ELFS-058`).") with:
  > ELF64 objects (`.o`) and GNU archives (`.a`) that follow this ABI can be linked, by name or with `-L`/`-l`; shared libraries and `@link` are rejected (`AXS-ELFS-058`).
- **AXS-ELFS-055**, add after the second sentence:
  > Linux images are linked from objects whose `extern "C"` is SysV: `__ax_panic_hook_set` and `__ax_linux_clone` therefore take their arguments in the SysV registers. `axiom_panic` calls the hook with `(ptr, len)` in `RCX, RDX` and in `RDI, RSI`, so the hook can be a plain `fn` or an `extern "C" fn`.
- **AXS-ELFS-058**, replace the list after "for:" with:
  > `aio_*` intrinsics, `@link` declarations, shared-library and Windows object or library inputs, `--rt-obj`, `--panic unwind`, the stack protector (`--stack-protector strong`, also as part of `--hardened`), `--kind dll`, archive inputs of `--kind lib`, object and archive inputs of `--kind obj`, and `@no_mangle extern "C"` definitions of `axiom_panic`, `__ax_host_print` and `__ax_host_print_int`. An ELF relocation type that the linker does not support, and thread-local variables of C objects, are `AX_LINK_BAD_OBJECT` with the file and the type.

  The present list also names `thread_local`, `std.thread`, fibers and hosted `@at`, which tests at HEAD show as working on Linux (`run/linux_threads`, `run/linux_fiber`, `link/fixed_addr_linux`).
- **AXS-ELFS-011**, add: "`f16` is class `SSE`."

## Round 3 (fixes for T066-qa.md, Round 2)

1. **Packed structs** (`sysv64.ax`, AXS-ELFS-013 rule 1). The fields are classified; only a scalar at an offset that is not a multiple of its natural alignment makes the struct `MEMORY`.
   `sysv64_is_vec256` has no packed exit any more.
   - Found while checking the new sizes, by reading `isel.ax`: loading an eightbyte of 3, 5, 6 or 7 bytes from a frame slot used `R10` as the address and could overwrite it. The second register load of a
     two-register return (struct of 11, 13, 14 or 15 bytes) destroyed the first result, and a 6-byte `SSE` value (three `f16`) lost its address half way. The pieces are now read from the slot directly.
2. **Section size and alignment** (`target_linux.ax`, `coff.ax`).
   - Every NOBITS section gets a local symbol with its `sh_size`, so assembler buffers and stripped objects get their memory. 4 GiB or more is refused.
   - `coff_align_flag` knows 128 to 8192; a larger alignment, or one that is not a power of two, is refused. `qa_obj_model.ax.in` is updated.
3. **Refusals** (`elf_obj_find_unsupported` in `object.ax`, message in `target_linux.ax`): constructor and destructor tables, `.init`/`.fini`, ifuncs, and loaded sections of an unknown type are `AX_LINK_BAD_OBJECT` with the file,
   the section or symbol, and what to do. Beyond the task text: `.init_array`/`.fini_array` marked `@progbits`, and relocation sections of type `SHT_REL` and `SHT_CREL`, which the reader would have dropped.
   Archive members that the link does not need are not checked.

New test `run/linux_c_abi/foreign_objects`: 11 structs of 5 to 16 bytes against clang (`-O0`, `-O2`) at Axiom `-O0` and `-O1`, as argument and result in both directions, with guard bytes, array neighbours and values at the end of a page
before an unmapped page; 10 refusals; 3 look-alikes that must link; an archive with an unused and a used constructor member.
The round 2 compiler fails it in every struct case that uses registers and in every refusal. QA's `qa_foreign_objects` passes with its expectations unchanged.

### Verification (round 3, `build-snap-T066/`, HEAD `4dfc1481` + the files below)

- Official build with `--target x86_64-linux`: `RC=0`, `FIXED-POINT (O1) OK` `c7df287a5f5ded71`, `STAGE0-GUARD OK`, Linux cross build OK. The reduced stage-1 bundle fell back to the full one, as expected (T588).
- Linux ids, `--no-cache`: 38 PASS, 1 FAIL, `BASELINE OK`. The failure is `perf/typeck_scaling/qa_linux_first_error` (T799u). `build_native/linux_host` passes.
- Windows output against `build-snap-fullrun-18/build/axiomc2.exe`: 1284 comparisons (214 programs x `-O0`, `-O1`, `-O2`, `--kind obj`, `--panic unwind`, `+avx2`), 1266 of them images, 0 different.
- Smoke: 58 PASS. memgate (small corpus): PASS. archcheck: 294 files, 0 violations.
- selfhost `abi backend driver isel link lir obj obj_link_driver` (there is no `elf` group): 44 PASS, 3 FAIL, `BASELINE OK`; the failures are the two baseline ids of T442a.
- `taskgate` was not run; the orchestrator runs it.

## Files changed

- compiler/abi/mod.ax
- compiler/abi/sysv64.ax
- compiler/backend/session.ax
- compiler/driver/stages/build.ax
- compiler/driver/stages/inspect.ax
- compiler/driver/target_linux.ax
- compiler/elf/object.ax
- compiler/elf/start.ax
- compiler/lir/builder.ax
- compiler/obj/coff.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- tests/run/linux_c_abi/c_abi.c
- tests/run/linux_c_abi/foreign_objects.py
- tests/run/linux_c_abi/foreign_objects.test
- tests/run/linux_c_abi/linux_c_abi.py
- tests/run/linux_c_abi/linux_c_abi.test
- tests/run/linux_c_abi/main.ax
- tests/run/linux_c_abi/qa_foreign_objects.py
- tests/run/linux_c_abi/qa_foreign_objects.test
- tests/run/linux_c_abi/qa_sysv_edge.py
- tests/run/linux_c_abi/qa_sysv_edge.test
- tests/run/linux_c_abi/qa_sysv_fuzz.py
- tests/run/linux_c_abi/qa_sysv_fuzz.test
- tests/run/linux_c_abi/qa_sysv_fuzz_mixed.py
- tests/run/linux_c_abi/qa_sysv_fuzz_mixed.test
- tests/run/linux_c_abi/sysv_runtime.py
- tests/run/linux_c_abi/sysv_runtime.test
- tests/selfhost/abi/gen_abi_tests.py
- tests/selfhost/backend/gen_backend_tests.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/isel/gen_isel_tests.py
- tests/selfhost/obj/qa_obj_model.ax.in
- tests/ui/linux_c_abi/linux_c_abi.py
- tests/ui/linux_c_abi/linux_c_abi.test
- tests/ui/linux_target/linux_target.py
- tests/ui/linux_target/qa_refused.py
- tools/affected_map.txt

STATUS: COMPLETE round=3
