# T799 report

## Summary
- One self-build costs about 700 s of CPU; 577 s are typeck, nearly all of it in one function, `sec_find_mut_static_by_path` (compiler/types/check/unsafe_check.ax), which walks all items for every path expression.
- Two patches in a private copy: fix1 702 -> 161 s, fix1 + fix2 -> 111 s, output byte-identical at `-O1`. They are on the board as T799e and T799f. No compiler source was changed here.
- Method calls have a similar problem that the self-build cannot show (it has 26 `impl`s): draft B.
- A gate's third self-compile proves only determinism when the first two results are equal, as in all 20 logged pairs: draft D, with what is lost.
- Numbers, ranking and drafts: `_workspaces/reports/T799-profile.md`.

## Open points
- **The compiler with fix2 crashed once** (0xC0000005) while the machine was short of memory. Cause not established; what is known and how to close it: profile, section 8.
- **Scope item without a measurement:** the bundle at `-O0`. Runs on the bundle were stopped at the coordinator's request to leave the memory to T799e. Commands: profile, section 9.
- `fix2` at `-O1` was run once with timing; byte identity of the patched compilers at `-O0` is not checked.
- The compiler built at `-O2` is byte-identical to the one built at `-O1`, because the driver treats `-O2` as `-O1`: no gain possible (profile, section 1).
- Bundle times include the cost of the attached sampler.
- Module reuse and parallel lowering are estimates from the stage times, not experiments.
- Private inputs (`base.exe`, `c1.exe`, `c2.exe`, `c2_O2.exe`, `b1.ax`, `b2.ax`) are in `C:\Users\sp\AppData\Local\Temp\claude\s\392722426017\scratchpad\T799`, which may be cleaned; the patches are in `_workspaces/parked/T799`.

## Files changed
- tools/bench/compile_speed/compile_speed.py
- tools/bench/compile_speed/sample_profile.py
- tools/bench/compile_speed/mem_limit.py
- _workspaces/reports/T799-profile.md

## Tests
- `compile_speed.py` with three compilers, five runs, workloads hello, json_fmt, scale: table and growth table as in the profile; `--opt O0`; a failing compile stops it with exit 1 and the error text; the wait for free memory was seen working.
  The bundle workload has not completed a run (first the crash above, then the stop).
- `sample_profile.py record` and `report` on the 4x program (4343 samples); this found the `impl` walk.
- `mem_limit.py` with 0, 40 and 20 MB on the unpatched and the fix2 compiler.
- Windows only; the Linux branch of `compile_speed.py` was not run.
- In the snapshot (HEAD d6e5cbd3 plus these files): `tools/archcheck.py`, 0 violations.
- `tools/taskgate.py`: not run by me (memory was reserved for T799e); QA ran it in round 0: 62 results, 62 PASS, BASELINE OK.

## Round 1
Text of the profile only; no tool changed, nothing compiled except `json_fmt` once.
- `-O2`: measurement replaced by the byte identity and its reason (sections 1, 9); section 8 corrected.
- Every share names its window and has the share of the whole run. Recomputed from the recorded samples; this corrected the gain of rank 4 from about 15 to at most about 12.7 s.
- Draft D has its byte-identical condition. The sampler is mentioned beside the times. `conc_find_static_item` is cause 10, marked weak.
- QA's notes on `compile_speed.py` (docstring names an `output` column that does not exist, rows lost when a later workload fails, no time limit) are not blocking and not changed.

## Spec deviations
none

## Follow-ups
- Drafts B (method calls and `impl`s), C (growth guard for typeck), D (third self-compile), E (own, drop, LIR) in the profile, section 10.
- A compiler that runs out of memory ends with an access violation and no message; it should report an error.
- `struct` fields on separate lines without a comma are refused by the parser ("Expected item"), although AXS-GRM-016 allows a line break as separator. Seen with `struct P {`, `a: i32`, `b: i32`, `}` on four lines.

STATUS: COMPLETE round=1
