# T651a QA report

## Round 0
Snapshot `build-snap-T651a` (HEAD f574c7df + change set); the tool and test files are byte-identical to the main tree.

### Windows behaviour unchanged
- Implementer evidence checked in `before.log`/`after.log` (unchanged vs new scripts, `--stage 3`, sources 53170bb7):
  axiomc1 `1016c02f...` and axiomc2 = axiomc3 = `ca3e0393...` in both; recorded producer/source/bundle hashes agree.
- Own seeded build with the new scripts (sources 95636e8d, cached seed): rc 0, seeded A = B = C
  `26f0b70274ba118b...`, FIXED-POINT OK, STAGE0-GUARD OK (6 programs, incl. Xin chào thế giới).
- A second run reused every stage (REUSED lines, same log format).
- `memgate.parse_build_log` finds all four SEED-A/STAGE lines of the new log.
- HEAD's and the new `bootstrap.py` give identical full and reduced bundle text (2489 functions stubbed).
- Diff review: Windows argv order, seed choice, stage-1 fallback, peak query and `--check-budget` are unchanged.
- `--target x86_64-linux` with the real compiler of today: rc 1, `FAIL cross build ... unknown target`, no output file.

### Linux paths (WSL Ubuntu-26.04, Python 3.14.4, uid 1000, stub compilers)
- `tools/tests/build_axiomc`: 70 tests OK, 1 skipped (needed the `tests/selfhost/*.py` helpers copied beside `tools/`).
- Added cases (`test_t651a_qa.py`): path with a space; read-only cache directory (PermissionError, non-zero);
  compiler dies by SIGSEGV, exits 3 with a complete output, exits 0 with no or empty output, for each of the three
  producers; outputs of an earlier run after a failed rebuild; explicit seed without exec bit (original untouched);
  SIGTERM and SIGINT sent to the tool only, compiler and its child both die, no manifest written.

### Failure never looks like success (mutants of bootstrap.py in private copies)
Caught: hash check removed, fixed-point check removed, ELF magic check removed, cross output kept, stage B or C
exit status ignored (only by the QA tests), no process-tree kill, no chmod, no exec-bit copy.
Survived: removing the manifest drop after a failed seeded A (note 2).

### Unit tests, selftests, gate
- Windows: build_axiomc 70 OK (5 skipped), memsched 46, memgate 65, hostenv 29 (4 skipped), taskgate 54, all OK.
- `taskgate --task T651a -j 2` with the freshly built compiler: `TOTAL 73 PASS 72 FAIL 1 SKIP 0 XFAIL 0`,
  exit 1; tool selftests PASS (archcheck, build_axiomc, gatecheck, memsched, taskgate); archcheck 286 files,
  0 violations; WEAK-NATIVE 0; CACHE: 0 hits, no mismatch; memgate not run (no compiler/ or std/ change).
  Affected set: the 13 ids naming `tools/bootstrap.py`/`build_axiomc.py` (cache-inputs) plus 38 smoke ids.
  JSON: `build-snap-T651a/_workspaces/artifacts/taskgate-T651a-qa.json`.
- The one failure, `build/stage1_bundle/reduced_compiler.test` (reached stub `mb_emit_storage_dead`, #259, rc 97),
  is known: baseline line added in eef3e7a8, task T796 (the snapshot's baseline predates it). It does not come from
  this task: the reduced bundle is identical with HEAD's scripts, and the implementer reproduced rc 97 at HEAD.

### Findings
No blocking finding. Notes:
1. A failed build drops the manifests but leaves the older `build/axiomc` binaries in place (same as HEAD). Only the
   exit code and the manifest tell that they are stale.
2. No test covers the manifest drop after a failed seeded A (`bootstrap.py`, `run_seeded_for_opt`, code from before
   this task). The stale manifests describe older inputs, so the reuse check would reject them.
3. Linux with a read-only cache directory ends in a Python traceback after the fixed point (`store_compiler_cache`,
   unchanged code): non-zero, but no clear message.
4. The "stage B/C fails but leaves a complete output" case was untested before the QA file.

### Not proven
No Linux compiler exists, so the native chain on Linux, a real seed, real `ru_maxrss` peaks of a compiler and a
successful cross build remain for T651g/T651h.

### Leftover
WSL directory `/tmp/t651aqa.s4dcBQ` (my copy of `tools/` and test helpers) was not removed: a safety check refused a
command that contained its removal. It can be deleted by hand.

## Files changed
- tools/tests/build_axiomc/test_t651a_qa.py
- _workspaces/reports/T651a-qa.md

VERDICT: PASS round=0
