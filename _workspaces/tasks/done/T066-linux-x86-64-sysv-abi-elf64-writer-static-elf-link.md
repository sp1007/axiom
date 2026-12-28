---
id: T066
title: E16.9 — SysV AMD64 calls at the `extern "C"` boundary; `.o`/`.a` output and input on Linux
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T216, T650, T066b, T066c, T651b]
priority: 93
status: done
attempts: 1
paths: [compiler/abi/sysv64.ax, compiler/abi/win64.ax, compiler/abi/mod.ax, compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, compiler/backend/session.ax, compiler/lir/builder.ax, compiler/elf/object.ax, compiler/driver/target_linux.ax, compiler/driver/pipeline.ax, compiler/driver/stages/objemit.ax, compiler/driver/stages/build.ax, compiler/driver/stages/inspect.ax, tests/run/linux_c_abi, tests/ui/linux_c_abi, tests/ui/linux_target, tests/selfhost/abi/gen_abi_tests.py, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/isel/gen_isel_tests.py, compiler/elf/start.ax, tools/affected_map.txt, compiler/obj/coff.ax, tests/selfhost/obj/qa_obj_model.ax.in]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, 0192, 0053]
covers: [REQ-TGT-041, REQ-TGT-042, REQ-TGT-043, REQ-TGT-101]
timeout_min: 300
started: 2026-12-28 21:05:02
unblocks: 1
finished: 2026-12-28 22:47:44
---
# T066 — E16.9 — SysV AMD64 calls at the `extern "C"` boundary; `.o`/`.a` output and input on Linux

## Goal
Axiom programs for Linux can call C code and be called by it, and can write and link `.o` and `.a` files.

## Scope
- `CallConv.SysV64` classification and lowering (`AXS-ELFS-010..019`) for `extern "C"` / `extern "system"` definitions, calls and calls through function pointers on `x86_64-linux`. Plain `fn` keeps the Axiom convention (`AXS-ELFS-020`, ADR-0068 D2).
- A call from Axiom code to a SysV function treats `rdi`, `rsi`, `xmm6..xmm15` as clobbered; a SysV definition preserves at least `rbx`, `rbp`, `r12..r15`.
- `--emit=obj`, `--kind obj`, `--kind lib` write ELF `.o` / GNU `.a`; `.o`, `.a`, `-L`, `-l` inputs are accepted. Remove these entries from the rejection list of `AXS-ELFS-058`. `@link` of a shared library stays rejected (T659).

## Acceptance
- [ ] Both directions against objects compiled by `clang --target=x86_64-linux-gnu -c` (or checked-in fixtures made by it, with the C source): 1 to 10 integer and float arguments, mixed structs of 1 to 24 bytes, struct returns in each class, hidden return pointer, variadic call with `AL`, callback from C into Axiom that keeps callee-saved registers, a caller whose live values sit in `rdi`/`rsi`/`xmm6+` across the call.
- [ ] Every case runs at `-O0` and `-O1` in WSL with exact expected values.
- [ ] Windows output is byte-identical to the output before this task (fixed point and an object comparison).
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T066-report.md` with exact `## Files changed`.

## Round 3 (architect, 2026-12-28; `_workspaces/reports/unblock-T066.md`)
Keep the uncommitted code of round 2. Fix only the three findings of T066-qa.md, Round 2; SPEC-80 is already updated.

1. **Packed structs** (`compiler/abi/sysv64.ax`, AXS-ELFS-013 rule 1). In `sysv64_classify_fields` remove the `packed_align != 0` exit and
   classify the fields. At a scalar or vector leaf, `base_off` that is not a multiple of the natural alignment of the leaf makes the aggregate
   `MEMORY`. `type_align` of a packed struct is not the alignment of its fields, so check leaves, not the struct. For an enum of at most 8 bytes use its
   size as the alignment when that is a power of two, else `type_align`. `sysv64_is_vec256` drops its packed exit too (its one non-empty field is at offset 0).
   Packed structs bring sizes that were never in registers before (5, 9, 13): a register result must not write past the slot of the
   struct, nor an argument load read past it.
2. **Section size and alignment.**
   - `.bss`: `lx_load_elf_obj_into_ctx` (`target_linux.ax`) uses `elf_obj_read_from_buf_ext` and, for every NOBITS section with `sh_size > 0`, adds
     a local symbol at offset 0 with that size to the section (as `lx_got_slot` does with `$got`; before `lx_lower_elf_relocs`, whose slot symbols must stay consecutive). `lnk_objmodel_bss_raw_size` then gives the right size and
     `compiler/link` does not change. An `sh_size` of 4 GiB or more is `AX_LINK_BAD_OBJECT` (the linker keeps 32 bits).
   - Alignment: `coff_align_flag` (`compiler/obj/coff.ax`) gets the rest of the COFF table: 128, 256, 512, 1024, 2048, 4096, 8192 = codes 8 to 14
     (`0x00800000` to `0x00E00000`). `pe_section_align_from_chars` and the ELF layout already read them. Axiom's own sections are all created with
     alignment 16 or less, so Windows output cannot change. Update the check for 128 in `tests/selfhost/obj/qa_obj_model.ax.in` (128 and 8192 have a flag; 3 and 16384 give 0).
   - `sh_addralign` above 8192, or not a power of two, in a loaded section is `AX_LINK_BAD_OBJECT` (check the 64-bit value before it is cast to `u32`).
3. **Constructors and ifuncs: refuse** with `AX_LINK_BAD_OBJECT` that names the file, the feature and what to change, like the `__thread` message.
   - Sections with `SHF_ALLOC`, `sh_size > 0` and a type other than PROGBITS, NOBITS, NOTE (7) or X86_64_UNWIND (0x70000001). For types 14, 15, 16 say
     "constructors and destructors of C code are not run; call the function from `main`"; for other types give the number.
   - PROGBITS sections named `.ctors`, `.dtors` (also with a `.` suffix), `.init` or `.fini` with `sh_size > 0`: the same constructor message.
   - A defined symbol of type `STT_GNU_IFUNC` (10): name the symbol.
   - Only objects that are loaded are checked: an archive member that is not needed must not cause the error.

Acceptance of this round:
- [ ] `run/linux_c_abi/qa_foreign_objects` passes without a change to its expectations. All other `run/linux_c_abi` and `ui/linux_c_abi` tests still pass.
- [ ] Packed structs against clang, both directions (argument and result), `-O0` and `-O1`: `{i32, i8}` (5), `{i64, i8}` (9), `{i64, i32, i8}` (13), a packed struct at an
      aligned and at an unaligned offset of an outer struct, `{i8, f64}` (`MEMORY`). Bytes next to the result are checked and unchanged.
- [ ] Refusals: `.init_array`, `.ctors`, ifunc and alignment 16384 give `AX_LINK_BAD_OBJECT` with the file name; an unused archive member with a constructor links.
- [ ] Windows output equals HEAD for a sample of run programs (`-O0`, `-O1`, `--kind obj`); `selfhost/obj` and `obj/elf_object` pass; fixed point; task gate.

Not in this round: running constructors, ifuncs, weak and common symbols, `.o`/`.a` names, the Windows target (T066e).

## Out of scope
- Changing the Axiom convention. Shared libraries, PIE, libc (`T658`, `T659`).
- Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Errors here are silent at run time: compare with the C compiler, not with a second Axiom program only.
- Under `--profile kernel` no code may use memory below `rsp` (SPEC-92, ADR-0057 D8).
- Run Linux programs from Windows with `wsl.exe -d <distro> --exec <path>`, never `wsl.exe -- bash -c` (it expands `$` twice). Do not install packages in WSL: it has binutils and python3, but no gcc and no `python` command.

## Log
- 2026-11-03 08:35:00 refined by T216 (added T313, T650 depends, narrow paths, covers)
- 2026-12-08 17:02:22 architect (plan-bootloader, ADR-0057 D8): under --profile kernel the SysV lowering must never use memory below rsp (no red zone) - SPEC-92 rule
- 2026-12-23 rescoped (SysV only at the C boundary; T313 removed; image writer moved to T066b, object files to T066c) by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-28 07:48:21 started (attempt 1) T066-impl
- 2026-12-28 orchestrator: QA round 1 FAIL; paths += compiler/elf/start.ax (its stubs are called with SysV registers now) and tools/affected_map.txt (the task gate does not select the Linux tests for ABI/backend changes)
- 2026-12-28 17:40:50 block: QA round 2 FAIL: (1) @repr(packed) struct with aligned fields classified MEMORY, C uses registers (compiler/abi/sysv64.ax); (2) foreign ELF .bss sized from symbols instead of sh_size, section alignment >= 128 lost (needs compiler/obj/coff.ax, outside paths); (3) C constructors never run, ifunc calls hit the resolver: refuse with an error. Test run/linux_c_abi/qa_foreign_objects. See T066-qa.md round 2
- 2026-12-28 architect: unblocked, Round 3 section added; paths += compiler/obj/coff.ax, tests/selfhost/obj/qa_obj_model.ax.in; SPEC-80 updated; follow-up T066e
- 2026-12-28 21:04:12 unblocked (cycle 1) 
- 2026-12-28 21:05:02 started (attempt 1) T066-fix3
- 2026-12-28 22:47:44 accepted by QA -> done
