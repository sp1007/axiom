# T799m QA

## Round 0

**FAIL, one finding.** The XMM offsets are right once the prologue has finished, in every frame form tested. The fix also
moved the frame codes behind the stack probe, so the unwind data of every `--panic unwind` function with a frame larger
than 4096 bytes is now wrong while the probe loop runs. That is a regression users can see.

### Finding 1 (must fix): a stack overflow in a function with a large frame now kills the process

`compiler/target/x64/frame.ax`, `x64_emit_prologue_unwind` and `x64_note_frame_base`. HEAD noted SET_FPREG directly after
`mov rbp, rsp`. The change notes ALLOC and SET_FPREG only after the whole allocation. While the probe loop moves RSP, no
code that has taken effect describes the frame, and the unwinder takes the return address from the wrong place.
The probe loop is where a stack overflow of a large frame is raised.

Reproducer `tests/run/tls_clobber/qa_unwind_probe_overflow.ax`: recursion with a 16 KB local array under `catch_unwind`.

| compiler | 16 KB frame | same program, 160-byte array |
|---|---|---|
| before the change (`build-snap-fullrun-16`) | `start drop caught end`, exit 7 (3 of 3) | same |
| T799m | `start`, then 0xC00000FD; no drop, no catch (3 of 3) | `start drop caught end`, exit 7 |

Decoder, `so.ax`, function at 0x9460, prologue offsets +22 to +37:

| compiler | recovered return address | registers |
|---|---|---|
| T799m | 4096 bytes too low on the first probe step | RBP and RBX wrong |
| before | right | RBX wrong |

No spec rule says that a stack overflow must be caught, so the architect may decide on that separately. It must not
depend on the frame size, though, and debuggers and crash dumps use the same data.

**Suggested fix (tried):** call `x64_note_frame_base` directly after the callee-saved pushes, before the `sub rsp` / probe
loop (in the realigned prologue before `and rsp`), and pass the returned base to `x64_emit_xmm_saves_unwind`. The codes
are relative to RBP, so they are already true there. A compiler built with this change had 0 decoder errors at every
instruction boundary of every prologue in 14 images, realigned frames included. HEAD was wrong there for realigned
frames too. The three groups listed under "General formula" below all pass with it, the reproducer included. The code
bytes do not change. Correct the comment "Called when RSP has its final value" as well.

### Which compiler was tested

The product tests ran with the implementer's compiler (`build-snap-T799m/build/axiomc2.exe`, 2026-12-25 02:18). It
contains this `frame.ax` but not T799h and T651b. I stopped the requested rebuild while it was still waiting for the
shared lock, because the finding was already certain. "HEAD", "old" and "before" mean the compiler of
`build-snap-fullrun-16` (b002fc69); up to 3cb71465 only `compiler/verify`, `compiler/driver` and `compiler/diag` differ from it. The three QA compilers below were built from the refreshed
snapshot, each in a single pass.

### Checks that passed

- **Decoder** (`_workspaces/artifacts/T799m/dec.py`, own `.pdata`/`.xdata` parser). It simulates the prologue one
  instruction at a time and compares each saved register and the return address with the unwind result. After the end of
  the prologue: 0 errors. Forms covered, at -O0 and -O1: small, above 240 bytes, above one page, above 512 KB, realigned,
  leaf, and a call with 10 arguments. HEAD's compiler shows the reported error (`xmm6` real -88, recorded +280).
- **FAR allocation forms** no longer occur: the codes describe at most 240 bytes below RBP. By reading and arithmetic,
  FrameOffset is at most 14 for any 0-7 GPR and 0-10 XMM saves.
- **General formula, for T799l.** Today only functions with inline asm save XMM registers, and always all ten. I built a
  compiler whose -O1 functions save pseudo-random subsets of XMM6-XMM15 and the GPRs. It produced 29 different
  combinations, with 0 errors after the prologue. Its results:

| group | product + random saves | suggested fix + random saves |
|---|---|---|
| `run/tls_clobber` (21) | 19 PASS, 2 FAIL (finding 1) | 21 PASS |
| `run/panic_native` (53) | 53 PASS | 53 PASS |
| `panic_unwind` (120) | 120 PASS | 120 PASS |

- **No other function saves XMM6-XMM15 today**: 23 images (`tests/programs` and a sample of float and async tests, -O1),
  203 functions, none saves one and none writes one without saving it.
- **Behaviour**: new test `qa_unwind_xmm_chain.ax` passes at -O0 and -O1. It covers a panic through five frames of
  different shape with drops that overwrite all registers, nested `catch_unwind`, float variables of an ordinary caller,
  and everything again in a second thread. HEAD's compiler crashes on it. I checked the values 71 and 10899 by hand.
- **Code unchanged**: 140 programs at -O0 and -O1 with `--panic unwind`, old against new object: `.text` identical in all
  274 pairs that both compilers build. The other 6 builds: `unwind_xmm_restore.ax` (2), which the old compiler cannot
  build, and two compile-error tests (4).
- **Mutation**: save offset + 16. `unwind_xmm_restore.ax` and `qa_unwind_xmm_chain.ax` both fail natively at -O0 and -O1
  (mask 130944), so both tests are live.
- **GNU ld oracle**, scratch copy with a test filter: 10 providers found. 78 programs from `tls_clobber`, `panic_native`,
  `catch_unwind*`, `thread_panic*` and `mem_report`: 77 pass, and the one failure is finding 1 (`self.exe`, our linker).
  Leaving out `self_process` or `os` fails with `undefined reference` to `__ax_host_process_memory` or
  `__ax_host_os_kind`. An empty directory and fewer than 500 selected programs are errors (read in the source, not run).

### Not run, needed in round 1

- `tools/build_axiomc.py` (fixed point, STAGE0-GUARD) on the current HEAD
- `tools/taskgate.py` with archcheck and memgate
- the complete `link/dll/gnu_ld_run.test`. It would fail now, because it picks up `qa_unwind_probe_overflow.ax`.

### Notes

- The follow-up about the fixed provider list in `tests/link/gnu_ld_t504/gnu_ld_t504_oracle.py` is reasonable; not checked.
- Evidence in `_workspaces/artifacts/T799m/`: `dec.py`, `dec1.log`, `var.log`, `cmp.py`, `mkb.py`. `dec1.log` comes from an
  earlier `dec.py` that could not follow the probe loop; its "unmodelled", "END" and "unsaved" lines for large frames
  are errors of that version, not of the product.

## Files changed
- tests/run/tls_clobber/qa_unwind_xmm_chain.ax
- tests/run/tls_clobber/qa_unwind_probe_overflow.ax

VERDICT: FAIL round=0

## Round 1

**PASS.** Finding 1 is fixed. The unwind data is right at every instruction boundary of every prologue checked, a stack
overflow is caught with every frame size tried, and the code bytes did not change.

### Two corrections to round 0

- **The decoder checked less than I wrote.** It stopped at the prologue size recorded in `.xdata`. With the fix that size
  ends after the last push when no XMM register is saved, so "0 errors at every instruction boundary" for the suggested
  fix did not include the probe loop of those frames. `dec.py` now walks to the real end of the prologue. All results
  below come from the corrected version.
- **"Only functions with inline asm save XMM registers, and always all ten" is wrong**; the report's narrower statement
  ("in the images inspected") has the same gap. With SIMD operations, functions such as `u8x16.splat` save XMM6 alone at -O1. The old compiler
  recorded a wrong offset for them too. The new data is right. I found no user program that shows the old error this way.

### Compiler under test

`build-snap-T799m/build/axiomc2.exe`, sha256 a132422f. I recomputed the hashes of all 340 source files, of the bundle and
of the exe: all equal the manifest. `axiomc3.exe` is the same file. I did not rebuild. The snapshot's `frame.ax`, oracle
and tests are identical to the main tree.

### Checks

| check | result |
|---|---|
| Decoder, 248 images at -O0 and -O1 (`tls_clobber`, `panic_native`, thread and catch tests, `tests/programs`, 40 random run tests) | 3674 functions, 18783 boundaries, **0 errors**; 32 frames above 4096 bytes, 6 above 512 KB, 48 realigned |
| Decoder, compiler that also saves pseudo-random register subsets | 798 functions, 39 combinations, 7886 boundaries, **0 errors** |
| Tests with that compiler | `run/tls_clobber` 23, `run/panic_native` 53, `panic_unwind` 120: all PASS |
| Stack overflow, arrays of 128 bytes to 1 MB (16 sizes, ten of them from 3200 to 4800), main and second thread, -O0 and -O1 | caught, drop runs, exit 7 in all 64 runs |
| The same with a realigned frame (6 sizes) | caught in all 24 runs; the compiler before the change died with 0xC00000FD in 20 of 24 |
| GNU ld, filtered scratch copy of the oracle | my programs and `unwind_xmm_restore.ax`: 3 runs, all pass; then `tls_clobber`, `panic_native`, `thread_panic_unwind`: 37 of 37 |
| `.text` before and after (140 programs, -O0 and -O1, `--panic unwind`) | identical in all 274 pairs that both compilers build; the same 6 builds as in round 0 have no pair |
| `run/tls_clobber` with the snapshot compiler, no cache | 23 PASS |

"Before the change" is the compiler of `build-snap-fullrun-16`, as in round 0.

**Mutation:** `x64_note_frame_base` moved back behind the allocation in both prologues. `qa_unwind_probe_overflow.ax` and
`qa_unwind_probe_overflow_realigned.ax` die with 0xC00000FD at -O0 and -O1, and the decoder reports 840 errors in 58 images.

**New test:** `qa_unwind_probe_overflow_realigned.ax`, the overflow in a realigned frame, in the main and in a second
thread. It fails with the compiler before the change; no test covered this case.

### Run by the orchestrator; I read the logs and did not repeat the runs

- `round1-build.log`: FIXED-POINT (O1) OK, STAGE0-GUARD OK, same hash as the exe above.
- `round1-gate.log/.json`: exit 0, 235 PASS, 0 FAIL, BASELINE OK, archcheck clean, no WEAK-NATIVE among the task's tests,
  memgate small PASS. It includes the complete `link/dll/gnu_ld_run.test` (PASS, 366 s). My new test was added later, so
  it is not in that gate; it is in the runs above.
- `round1-memgate.log`: 8 workloads PASS.

### Follow-ups (not caused by this task)

- An out-of-range lane index (`simd_insert(v, i, x)` with a run-time `i`) prints `panic: index out of bounds` and ends the
  process with 101 inside `catch_unwind`, with `--panic unwind`. The same error on an array is caught. The compiler before
  the change does the same.
- Six full-bundle selfhost ids stay deferred to the full run.

Evidence in `_workspaces/artifacts/T799m/`: `dec.py`, `qa-r1-*`.

## Files changed
- tests/run/tls_clobber/qa_unwind_probe_overflow_realigned.ax

VERDICT: PASS round=1
