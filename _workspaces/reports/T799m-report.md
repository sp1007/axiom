# T799m report

## Summary

**The unwind data was wrong, in our own images too.** For a normal frame that saves XMM6-XMM15, `.xdata` gave the save
slots relative to RSP. The frame has a frame pointer (RBP, FrameOffset 0), and then the Windows unwinder counts them
from RBP. So during a panic it read XMM6-XMM15 from `rbp + 0x1830` and up instead of `rbp - 0xe0` and up:

- the address is still on the stack: the caller silently gets wrong XMM6-XMM15 values (our own images);
- the address is above the stack top: access violation inside ntdll (the image linked by GNU ld).

GNU ld, its relocations and the runtime object are correct. Only the distance from the frame to the stack top decided
between "passes" and "crashes", which is why the image address, `--disable-high-entropy-va` and gdb seemed to matter.

Affected: a program built with `--panic unwind` in which a panic passes through a function with inline asm. No other
function saved XMM6-XMM15 in the images inspected.

## Evidence

Crashing `gnu.exe` in gdb with ASLR on. The fault is in `ntdll!RtlVirtualUnwind2` at `mov r8, [r9+8]`:

| value | |
|---|---|
| `r9 - rbp(boom2)` | 0x1830, exactly the offset recorded for XMM15 in the `.xdata` of `boom2` |
| `r9 - stack top` | 0xEE0, so the address is outside the stack |
| real XMM15 slot of `boom2` | `rbp - 0xe0` (= 0x1830 - 56 bytes of pushes - frame 0x18d8) |

`self.exe` and `gnu.exe` contain the same unwind codes.

Our own linker, compiler `build-snap-fullrun-16`, the new test with smaller arrays (exit mask: bits 7-16 = XMM6-XMM15):

| array in `huge` | catch after panic: small / page / huge / aligned |
|---|---|
| 65000 | 130944 / 130944 / 130944 / 0: all ten XMM registers wrong, exit 0 |
| 60000 | 130944 / access violation |

Smallest shape (the asm block is the one of `tests/run/tls_clobber/qa_asm_unwind_realign.ax`; the full program is
`tests/run/tls_clobber/unwind_xmm_restore.ax`):

```
fn small(a: i64, d: i64) -> i64 {
    unsafe asm("...overwrites every register...", clobbers("flags"))
    a / d
}
fn small_panics() -> i64 { small(8, 0) }
// catch_unwind<i64>(small_panics) returns with XMM6-XMM15 of its caller destroyed
```

The existing test passed with our linker because `check` only calls a function that returns normally; nothing looked at
XMM6-XMM15 after a panic.

**T799k did not write the bug but exposed it.** The offset formula is from T523 (59d0a665). Three cached compilers from
2026-12-24 07:35 to 09:14, before T799k was accepted, save no XMM register in any frame of the test program, so the
formula was never used. Since T799k, functions with inline asm save XMM6-XMM15.

## Fix

1. `compiler/target/x64/frame.ax`: one function, `x64_note_frame_base`, describes the frame for both unwind prologues.
   It picks FrameOffset so that `RBP - 16 * FrameOffset` is at or below the lowest save slot, and the XMM offsets count
   from there. Realigned frames already did this and were correct; their up to 28 placeholder pops of RAX became one
   allocation code. The codes no longer depend on the size of the locals. The machine code of the prologues is unchanged.
2. `tests/link/dll/gnu_ld_run_oracle.py`: the providers are now every `*.ax` in `std/sys/windows`, and the sources a
   provider uses come from its `use` lines. That adds `os.ax` and `self_process.ax`. It also repairs a second failure
   that arrived with T651m (`bddc2911`): `io.ax` and `iocp.ax` now use `utf8_to_wpath` of `fs.ax`, and four `host/`
   programs failed with "multiple definition of `utf8_to_wpath`".
3. New test `tests/run/tls_clobber/unwind_xmm_restore.ax`: four frame shapes, each once returning and once panicking.
   The compiler before the fix does not build it: it stops with `panic: assertion failed` in the compiler, because the
   wrong offset of the 4 MB frame does not fit the 16-bit field. With smaller arrays it builds and fails as shown above.

## Files changed
- compiler/target/x64/frame.ax
- tests/link/dll/gnu_ld_run_oracle.py
- tests/run/tls_clobber/unwind_xmm_restore.ax
- tests/run/tls_clobber/qa_unwind_xmm_chain.ax
- tests/run/tls_clobber/qa_unwind_probe_overflow.ax

## Tests

All in `build-snap-T799m`, based on `bddc2911`.

| command | result |
|---|---|
| `python tools/build_axiomc.py` | FIXED-POINT (O1) OK, `c5074dc60498d30e`, 13076480 bytes; STAGE0-GUARD OK |
| `python tools/taskgate.py --task T799m --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` | exit 0: 231 results, 219 PASS, 0 FAIL, 12 SKIP, BASELINE OK, WEAK-NATIVE 0, archcheck clean, memgate small PASS |
| `link/dll/gnu_ld_run.test` (in that gate, not cached) | PASS in 604 s, no program removed or skipped |
| `python tools/memgate.py --corpus full` | PASS, 8 workloads (self-build 938.5 MB, cap 1024; low memory 326.8 MB, cap 512) |
| `unwind_xmm_restore.ax`, arrays of 500000, 65000 and 60000, `-O0` and `-O1` | all masks 0 |
| `link/gnu_ld_t504` (7), `run/panic_hook_slot/panic_hook_link` (1) | PASS |

An earlier gate run failed `gnu_ld_run.test` with 9 of 1569 programs: the four `utf8_to_wpath` programs of fix 2, and
five programs for which the compiler or `ld` itself died or timed out (0xC0000005, 0xC000012D = commit limit) while the
machine was short of memory. Those five passed alone and in the final run. The compiler ending with 0xC0000005 instead
of an out-of-memory message is probably the same shortage; I did not investigate it.

## Not run

- Nothing was rebuilt on the current HEAD `975dcb80` (T799h, `compiler/verify` only); the gate snapshot must do that.
- The full-bundle selfhost ids that the task gate defers to the full run.

## Spec deviations
none

## Follow-ups
- `tests/link/gnu_ld_t504/gnu_ld_t504_oracle.py` (outside this task's paths) has its own fixed provider list, also
  without `os.ax` and `self_process.ax`. It passes today, but has the same weakness.

## Fix round 1

QA finding 1 is right and was my mistake: ALLOC and SET_FPREG were noted after the stack allocation, so nothing described
the frame while the probe loop moved RSP. They are relative to RBP and true as soon as the callee-saved GPRs are pushed.
`x64_note_frame_base` is now called there in both prologues: before the allocation, and in the realigned one before
`and rsp`. The code bytes do not change.

Evidence of round 1. The implementer was paused by the quota after the code change; the orchestrator ran the commands below in
`build-snap-T799m` (HEAD 3cb71465 + this change set). Logs: `_workspaces/artifacts/T799m/round1-*.log`.

- `tools/build_axiomc.py --stage 3 --opt O1`: `FIXED-POINT (O1) OK` (a132422f…, 13214208 bytes), `STAGE0-GUARD OK`.
- `tools/taskgate.py --task T799m --compiler build/axiomc2.exe -j 2`: 235 PASS, 0 FAIL, 0 SKIP, BASELINE OK. This includes the complete
  `link/dll/gnu_ld_run.test`, `qa_unwind_probe_overflow.ax`, `qa_unwind_xmm_chain.ax` and `unwind_xmm_restore.ax`.
- `tools/memgate.py --corpus full`: PASS (8 workloads).
- Not done: the decoder `dec.py` was not run on the new images, and the two QA programs were not looked at separately under GNU ld.

STATUS: COMPLETE round=1
