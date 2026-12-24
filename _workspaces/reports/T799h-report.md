# T799h report (in progress; paused for quota)

## State at the pause
Scratch: `C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T799h` (S below).

Done:
- Product change in the main tree: `compiler/verify/verifier.ax` (`verify_mir_own`: rows padded to 8 bytes,
  zero/load/OR by words, `bb_out` and the compare removed: the OR push is idempotent; async checks take the stride).
  The byte copy of verifier.ax at the previous HEAD is `S/verifier.head.ax`.
- Test: `tests/perf/own_scaling/verify_rows.{py,test}`. `--only mir` 404 bodies OK with a compiler holding the OLD
  verifier (`S/c1.exe`); `--only rows` OK (native -O0/-O1 and interp), two hand mutations of the helpers were
  caught; `--only interp` 53 bodies OK with `S/new.exe` (new verifier, base a8fce27). The whole `.test` run in one
  piece has not been done yet.
- Snapshot build on a8fce27 + change (`S/build-a8fce27.log`) and on 1e2586b + change (`S/build-1e2586b.log`):
  `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, both `command rc=0`.

Queued, not started when paused:
- `sh S/locked.sh 2500 sh S/measure.sh > S/measure.log` (background): builds old.exe (HEAD verifier), alternating
  profile runs old/new x3, -O0/-O1 byte identity. Waits for BUILD-LOCK; it releases the lock itself.

To do (HEAD has since moved to b002fc69: refresh the snapshot and rebuild first):
- `python S/identity.py OLD NEW ROOT S/idw ui` and `... run` (check output of tests/ui, exe bytes of programs).
- CPU time of `verify_mir_own` (sample_profile report of the measure.sh pickles) and of the whole self-build.
- `tools/memgate.py --corpus full --build-log S/build.log`, `tools/taskgate.py -j 2`.
- Final report.

Note for the final report: from the T799 profile, about 3.5 of the 18.4 % of `verify_mir_own` is `drop_zero_u8` in
`compiler/mir/drop.ax` (the needs-drop cache is cleared whenever verifier and drop elaboration alternate). It is
outside this task's paths and can keep the "at least three times lower" criterion out of reach; not measured yet.

## Files changed
- compiler/verify/verifier.ax
- tests/perf/own_scaling/verify_rows.py
- tests/perf/own_scaling/verify_rows.test
