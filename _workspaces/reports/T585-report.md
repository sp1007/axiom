# T585 report
## Summary
Native `--panic unwind` now keeps the panic payload (message pointer + length) per thread (SPEC-54 AXS-PAN-005
"static thread-local / per-context unwind state", AXS-PAN-011 per-thread unwind state; REQ-CONC-081).

Before: `__ax_unwind_raise` stored the message in two process-global `.data` cells (`__ax_unwind_msg_ptr/len`),
`__ax_unwind_resume` re-raised with them, `__ax_unwind_payload` and the `__ax_main_guard` landing pad read them. Two
threads unwinding at the same time overwrote each other's payload.

After: the 16-byte payload cells are the symbol `__ax_unwind_tls` in the image's implicit TLS template, so every
thread the loader runs (main thread, every `CreateThread` thread) owns a zero-initialised copy. Raise, payload and the
guard pad address it exactly as compiled `@thread_local` accesses do:
`mov rax, gs:[0x58]` / `mov r10d, [rip + _tls_index]` / `mov rax, [rax + r10*8]` / `[rax + __ax_unwind_tls@SECREL]`.

### Options considered (decision: (c), the implicit TLS block)
- (a) payload in `EXCEPTION_RECORD.ExceptionInformation[]`: rejected as the only mechanism. The payload must survive
  after `RtlUnwindEx` hands control to a landing pad (catch pads call `__ax_unwind_payload`, cleanup pads end in
  `__ax_unwind_resume` with no record in hand), so a per-thread copy is needed anyway; carrying it in the record too
  would add code without removing the per-thread cell.
- (b) TEB slot / `TlsAlloc` index: `TlsAlloc`/`TlsGetValue` are new kernel32 imports (forbidden by the task) and need
  start-up code to allocate the index; using an unreserved TEB field (`ArbitraryUserPointer`, a raw `TlsSlots[]`
  entry) is undocumented and clobbered by the loader / other code.
- (c) chosen: a 16-byte block in the existing implicit TLS area used by `@thread_local`. No import, no heap
  allocation, no start-up code, no runtime cost beyond 3 instructions; the PE TLS directory machinery
  (`linker_build_tls_directory_pre_rva`, `_tls_index`, `_tls_used`) already exists in both link paths and runs after
  `linker_emit_unwind_runtime`, so a program without its own `@thread_local` simply gets a 16-byte `.tls` section and a
  TLS directory.

### Double-panic state
There is no global double-panic counter in the native runtime: the double-panic abort is structural (a cleanup pad
whose callee unwinds is wired to `__ax_unwind_abort_double` by the LIR builder), so nothing else needed to become
per thread. `__ax_unwind_fmtbuf` (the 1 KiB report buffer) stays process-global: it is only written on the way to
`axiom_panic` -> `ExitProcess(101)` (uncaught panic in `main`, FFI-boundary abort, double-panic abort); concurrent
uncaught panics in several threads are the thread-root work of T586.

### New runtime blob (`AXIOM_UNWIND_RT_CODE`, 360 bytes; GNU `as` 2.46 Intel syntax, bytes taken from the object and re-checked with `objdump -d` on a linked image)
```
0x00 raise:   48 83 EC 48              sub rsp,0x48
              65 48 8B 04 25 58 00 00 00  mov rax,gs:[0x58]
              44 8B 15 <REL32 _tls_index @0x10>  mov r10d,[rip+_tls_index]
              4A 8B 04 D0              mov rax,[rax+r10*8]
              48 8B 11                 mov rdx,[rcx]
              48 89 90 <SECREL tls+0 @0x1E>  mov [rax+tls],rdx
              48 8B 51 08              mov rdx,[rcx+8]
              48 89 90 <SECREL tls+8 @0x29>  mov [rax+tls+8],rdx
              EB 04                    jmp 0x33
0x2F resume:  48 83 EC 48              sub rsp,0x48
0x33          B9 50 58 41 E0 / BA 01 00 00 00 / 45 31 C0 / 45 31 C9
              FF 15 <REL32 __IAT_RaiseException @0x45>  call [rip+RaiseException]
              CC
0x50 payload: gs/_tls_index(@0x5C)/index as above; 48 8B 90 <SECREL @0x67>; 48 89 11; 48 8B 90 <SECREL+8 @0x71>;
              48 89 51 08; 31 C0; 48 89 41 10; 48 89 41 18; 48 89 41 20; C3
0x90 abort_ffi:    48 83 EC 28; 48 8D 0D 75 00 00 00 (lea msg @0x97); BA 32 00 00 00; E8 <report @0xA1>; CC
0xB0 abort_double: 48 83 EC 28; 48 8D 0D 87 00 00 00 (lea msg @0xB7); BA 26 00 00 00; E8 <report @0xC1>; CC
0xD0 guard:   48 83 EC 28; E8 <main @0xD5>; 90 90; 48 83 C4 28; C3
0xE0 pad:     gs/_tls_index(@0xEC)/index; 48 8B 88 <SECREL @0xF7>; 48 8B 90 <SECREL+8 @0xFE>; E8 <report @0x103>; CC
0x110 messages (50 + 38 bytes)
```
`objdump -d -M intel` of `thread_messages_not_mixed.exe` (O0, self-linked) shows the blob at 0x14000cc20 with
`mov r10d,[rip+0x17dc] # 0x14000e410` (`_tls_index` in `.data`) and SECREL displacements 8 / 0x10 (the program's own
`@thread_local ID` occupies `.tls` offset 0); `objdump -p`: `Entry 9 ... 00000028 Thread Storage Directory [.tls]`,
`.tls` size 0x18. The guard's UNWIND_INFO / C scope (`guard+8 .. guard+10 -> guard+16`) is unchanged;
`AXIOM_UNWIND_RT_SIZE_RAISE` 54 -> 74, `AXIOM_UNWIND_RT_SIZE_GUARD` 36 -> 56 (both `.pdata` writers use the constants).

### Both link paths
- Self-linker (`linker_emit_unwind_runtime`): appends the 16 zero bytes to the merged `.tls` section (created when the
  program has no `@thread_local`), defines `__ax_unwind_tls`, adds `REL32 _tls_index`, `SECREL __ax_unwind_tls (+0/+8)`
  relocations; the global `__ax_unwind_msg_ptr/len` cells are gone. All blob offsets are now named constants
  (`AXIOM_UNWIND_RT_OFF_*`, `AXIOM_UNWIND_RT_RELOC_*`) shared by both writers.
- `--rt-obj` (`pe_build_runtime_coff_obj`): new section `.tls$AXU` (16 bytes, global `__ax_unwind_tls`), which GNU `ld`
  places between `.tls$AAA` and `.tls$ZZZ`; `AX_RELOC_X86_64_TLSREL` (COFF `IMAGE_REL_AMD64_SECREL`) relocations;
  `.tls$ZZZ` stays 8 bytes and `.rdata` 48 bytes (pinned by `link/dll/qa_t431`). `__ax_unwind_fmtbuf` moved from
  `.data` 32 to 16 (the old 16-byte cells were removed).
- The compiler itself is built in abort mode (it does not use `--panic unwind`), so the unwind blob is only data inside
  it; the stage-2 binary differs from the seed only because the blob/linker code changed.

## Files changed
- compiler/link/import.ax
- tests/run/catch_unwind_threads/thread_messages_not_mixed.ax
- tests/run/catch_unwind_threads/thread_resume_payload_kept.ax
- tests/run/catch_unwind_threads/main_and_thread_payload_independent.ax

## Tests
New directory `tests/run/catch_unwind_threads/` (interp / native / native-O1, `// flags: --panic unwind`, exact
`// stdout:` and `// exit: 0`, no `xfail`):
- `thread_messages_not_mixed.ax`: the T577 QA program with the 3-thread scenario repeated 200 rounds inside the
  program; messages are compared byte-wise (`msg-one`/`msg-two` have the same length, so the QA program's length check
  could not tell them apart); exit 10+n / 20+n on a mismatch / `Ok`.
- `thread_resume_payload_kept.ax`: two threads, inner `catch_unwind` -> yields -> `resume_unwind(err)` through a frame
  whose guard yields in `drop` -> outer `catch_unwind`; outer sees its own message, and the same `line` and `file`
  length as the inner boundary; 100 rounds.
- `main_and_thread_payload_independent.ax`: the worker's destructor (running during its unwind) signals through an
  `Atomic<i64>` and waits, yielding, until main has raised and caught its own panic; both boundaries get their own
  message (deterministic interleaving).

Pre-fix evidence (cached stage-2 compiler of HEAD 74c58a43, `axiomc2_O1_e393bb93ad5cf762.exe`, whose
`compiler/link/import.ax` hash equals HEAD's): interp PASS for all three; native and native-O1 FAIL for all three
(`thread_messages_not_mixed` exit 11, `thread_resume_payload_kept` exit 11, `main_and_thread_payload_independent`
exit 4). 20 consecutive runs of the pre-fix O0 image of `thread_messages_not_mixed`: **20/20 failed** (exit 11 x19, 12 x1).

After the fix (snapshot `build-snap-T585`, HEAD 74c58a43 + this change set):
- `python tools/build_axiomc.py --out build`: `STAGE1 OK`, `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`,
  `FIXED-POINT (O1) OK` (seeded B==C, sha256 80165dd83f59...), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
- `thread_messages_not_mixed` built at O0 and at O1, each run 20 times: **0/20** failures at O0, **0/20** at O1.
- `axtest.py --compiler build/axiomc2.exe --no-cache -j 2 run/catch_unwind_threads conformance/p13/e13_5_panic_unwinding
  run/catch_unwind run/panic_ std/thread link/dll/qa_t431 link/dll/rt_tls link/objdump_validate
  conformance/p11/e11_5_executors std/async/structured`: **TOTAL 451 PASS 451 FAIL 0**, WEAK-NATIVE 0.
  (Same set minus the last three with the stage-1 compiler: TOTAL 371 PASS 371.)
- GNU `ld` path, by hand: `--rt-obj` + `--emit=obj` of `thread_messages_not_mixed` and
  `main_and_thread_payload_independent` + the `heap` and `thread`/`fiber` host-provider objects, linked with
  `gcc -nostdlib -Wl,-e,axiom_start ... -lkernel32 -lntdll -lsynchronization`: 5/5 runs each print the expected line,
  exit 0; `payload_message_run.ax` linked the same way prints its 4 expected lines. `objdump -dr` of the runtime object
  shows `IMAGE_REL_AMD64_REL32 _tls_index` and `IMAGE_REL_AMD64_SECREL __ax_unwind_tls` at blob +0x10/+0x1E/+0x29 etc.
- Mutation: a copy of `thread_messages_not_mixed.ax` comparing against `"msg-twX"` exits 12 in the interpreter and
  natively (the test detects a wrong message on both sides).
- `axtest.py --compiler build/axiomc2.exe -j 2 link/dll/gnu_ld_run link/link.test run/panic_hook_slot
  link/gnu_ld_t504 conformance/p18/e18_7`: **TOTAL 44 PASS 44 FAIL 0** (includes the `gnu_ld_run` oracle that
  cross-links every native run test with GNU `ld` using the new `--rt-obj`).
- `axtest.py --compiler build/axiomc2.exe -j 2 --smoke`: **TOTAL 55 PASS 55 FAIL 0**; WEAK-NATIVE 1 =
  `opt/qa_dce_run.ax [native]` (an optimizer test that does not use `--panic unwind`; unrelated to this change).

## Spec deviations
none

## Follow-ups
- Same-thread nesting is still one slot per thread: if a destructor running during an unwind contains its own
  `catch_unwind` that catches a second panic, the outer unwind continues with the inner panic's message
  (`drop_catches_own_panic_during_unwind_run.ax` only checks that the outer boundary catches, not its message). A
  per-thread payload stack (push on raise, pop in `__ax_unwind_payload`) would fix it; proposed as a small follow-up
  for the architect (not in T585's scope, which is cross-thread).
- Observation (interpreter, not changed): `thread_spawn(entry, ctx, 0)` with a 16-byte `heap_alloc` context reports
  `AX_UNSAFE_INTERP_UB: out-of-bounds pointer access` at the spawn call; with 64 bytes it runs. Worth a look by the
  interpreter owner (the context is never read beyond 8 bytes by the test).

STATUS: COMPLETE round=0
