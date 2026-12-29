# T534e — tls_clobber unwind probe overflow crash: investigation

## Conclusion
No code change in task paths. The probe/unwind codegen is structurally correct at HEAD
`f9276853`; the crashes did not recur in the next hosted run (9322 total, only
`low_memory_per_module` failing) nor in run #329 (9330 total, only the two
module-relative legs failing — both `qa_unwind_probe_*` tests were in the `group: run`
selection and passed). Between the crashing run and the clean run the only compiler
change was T799i (`f03dcb35`: LIR feature lookup, MIR drop-cache epoch, `mb_ga_lookup`
cache) — the drop-cache epoch change touches cleanup generation on the unwind path and
is the plausible fix; a stack-commit/ASLR flake cannot be excluded from Linux. Final
proof is Windows CI, which has now passed these legs in at least two hosted runs.

## Structural proof (cross-compiled on Linux, PE parsed)
Built both tests `--panic unwind --target x86_64-windows` at `-O0` and `-O1` (4 PEs).
In every PE the recursive `deep` frame (16 KiB locals, probe loop
`sub rsp,4096 / test [rsp],eax / sub rax,4096 / cmp rax,4096 / ja`) has:
- prologue `push rbp; mov rbp,rsp; push rbx` then probe loop (realigned variant adds
  `and rsp,-64; test [rsp],eax` before the loop),
- `UNWIND_INFO` SizeOfProlog=5, FrameRegister=RBP, FrameOffset=1,
- codes `SET_FPREG off=5`, `ALLOC_SMALL 8 off=5`, `PUSH_NONVOL rbx off=5`,
  `PUSH_NONVOL rbp off=1` — i.e. the frame is described from RBP alone
  (`x64_note_frame_base`, T799m) before the allocation moves RSP, so a fault in the
  page probe unwinds correctly.
Simulating the Windows unwinder for fault offsets 0x5/0x17/0x29/0x100 all restore
rbx/rbp and land RSP exactly on the return address. Stack reserve 1 MiB, commit 4 KiB.
No `_resetstkoflw` import: after a caught overflow the guard page is not restored by
the program; the realigned test's second overflow runs on a fresh spawned thread, so
this is not exercised twice on one stack. Recorded as a residual risk, outside task
paths (runtime/driver), not observed failing since the first run.

## Tests
- `axtest --filter tls_clobber --no-cache` in snapshot: TOTAL 24 PASS 8 FAIL 0 SKIP 16
  (native legs windows-only on Linux, as classified).
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- No files changed in task paths; this report only.

## Files changed
- _workspaces/reports/T534e-report.md

STATUS: COMPLETE round=0
