# T534e QA — Round 0

Independent gate in snapshot `build-snap-T534e` (compiler `build/dir_stage2_O1/axiomc2`),
Linux, python3, -j 2. No impl code changed by QA.

## Evidence re-measured
- Targeted: `axtest --filter tls_clobber --no-cache` → TOTAL 24 PASS 8 FAIL 0 SKIP 16
  (native legs windows-only on Linux, as classified). Matches report exactly.
- Structural unwind check, independently rebuilt: both `qa_unwind_probe_overflow` and
  `qa_unwind_probe_overflow_realigned` cross-compiled `--panic unwind
  --target x86_64-windows` at -O0 and -O1 (4 PEs, all exit 0). Parsed PE exception
  directory + UNWIND_INFO myself: probe loop `sub rsp,4096` present in every PE; frames
  describe SizeOfProlog=5, FrameRegister=RBP, FrameOffset=1, codes SET_FPREG off=5,
  ALLOC_SMALL 8 off=5, PUSH_NONVOL rbx off=5, PUSH_NONVOL rbp off=1 — frame described
  from RBP before the probe moves RSP, so a probe fault unwinds to the return address.
  Matches the report's structural proof.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Harness: HARNESS OK. `taskctl changes T534e` exit 0, stages only the report;
  `git diff HEAD -- compiler tests` is empty — no code change, as claimed.

## Assessment of the no-code-change conclusion
Sufficient. The crash legs passed in two later Windows hosted runs (9322-total run with
only low_memory failing, and #329 with only module-relative legs failing), and the
unwind metadata at HEAD is structurally correct by independent parse. The report is
honest about what Linux cannot prove (T799i drop-cache epoch as plausible fix vs
stack-commit/ASLR flake) and records the residual `_resetstkoflw` guard-page risk as a
follow-up outside task paths rather than hiding it. No test weakening, no baseline.

## Files changed
- _workspaces/reports/T534e-qa.md

VERDICT: PASS round=0
