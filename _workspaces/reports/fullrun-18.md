# Full run 18 (tier 1, non-selfhost) on df6737fc

## Setup
- Worktree: `build-snap-fullrun-18` (detached at df6737fc).
- Script: `_workspaces/artifacts/fullrun-18/run.sh` (restart with `sh run.sh`; logs `build.log`, `suite.log`, `suite.err` in the same folder).
- Previous sweep 17 (a64bc7c4): 2 new failures (perf/build_scaling_o1, perf/own_scaling).

## Progress
- Build + suite started in the background.
- Build: BUILD-EXIT 0, fixed point sha256(axiomc2)==sha256(axiomc3)=537a225b... (seeded stage 2). The reduced stage-1 bundle failed again (`axiomc1: stage-1 stub reached #00457`), so stage 1 was rebuilt complete (+654 s, peak 4.9 GB). This is baselined (`build/stage1_bundle/reduced_compiler.test`, T796) but the stub list needs re-recording.
- Suite: `TOTAL 10466 PASS 10425 FAIL 7 SKIP 34 XFAIL 0`; 7 = 1 baselined (reduced_compiler) + 6 new.

## New failures (triage)
Culprits found with the cached O1 compilers of accepted snapshots (`compiler-cache/*.inputs.json` matched to commits); no extra builds.

1. `link/freestanding/freestanding_image.test` and `conformance/p13/e13_3_freestanding_runtime/freestanding_pe_audit.test`: REAL COMPILER BUG, silent miscompile. Fails alone (-j 1, no cache). A `@naked` function whose body is `loop {}` emits ZERO bytes (`.fwtext` size 0; without `@section` the symbol sits at the start of the next function and execution falls through). Before: `jmp` to itself. Repro: `@naked pub unsafe fn spin() -> never { loop {} }` + `--profile freestanding --emit obj`, `objdump -d`. Compiler at 2e413504 (T558i) emits the jumps; compiler at 71b1252e (T534a) emits nothing. Culprit: **T534a** (71b1252e, "`@naked` functions contain only the author's code"; the only non-product commit in between is 536c2341). Proposed fix task: priority 0, axiom-backend (`compiler/target/x64/frame.ax` / `encode.ax`), with a native test on the emitted bytes.
2. `perf/typeck_scaling/qa_linux_first_error.test` (case `repeat`): STALE TEST. The build now succeeds because T651j (9c05e2a3, Linux threads) implements `std.thread.yield_now` on Linux; the ELF runs in WSL Ubuntu with exit 0. Compilers up to a4b5b5fc refuse with AX_TARGET_UNSUPPORTED_OP, from 9c05e2a3 on they accept. Proposed: small QA task, use an op that is still Windows-only in the `repeat` case (`tables` passes).
3. `perf/own_scaling/own_wave2_subtimers_and_scaling.test`: STALE TEST. `time-own` now has the sub-timer `mark_copy`, added by **T595** (f6818630); the expected list in the `.py` lacks it. Proposed: small QA task.

Side note found while probing (not a sweep failure, not bisected): in a freestanding `@entry` body, `unsafe { spin() }` as the tail expression with `spin() -> never` gives `AX_VERIFY_CALL_SIGNATURE: call destination type mismatch`.

4. `perf/build_scaling/build_scaling.test`, `build_scaling_o1.test`: timing tests, solo reruns below.

## Paused for quota (2026-12-28 13:29)
State: `_workspaces/artifacts/fullrun-18/perf.sh` runs in the background (log `perf.log`). It is still in its quiet-machine wait (T559 taskgate and a T588 memgate were running): NO perf rerun numbers yet, memgate NOT run yet.
The script does: wait for quiet (up to 4 h) -> 3 rounds of build_scaling O0/O1 and own_scaling, HEAD `axiomc2.exe` against `old_a64.exe` (a64bc7c4) -> `perf.log` ends with `PERF-DONE`; then wait for quiet -> `fullrun.py memgate --root build-snap-fullrun-18` -> `memgate.log` ends with `MEMGATE-EXIT <rc>`; neighbours during memgate in `memgate-neighbours.log`. Restart if it died: `sh perf.sh`.

Remaining:
1. Judge build_scaling (O0, O1) from `perf.log`: real or load noise; if real, find the culprit with cached compilers. own_scaling already PASSED in the sweep suite on HEAD.
2. Record the memgate result (and whether it ran alone).
3. Final verdict. So far: REGRESSIONS (freestanding_image, freestanding_pe_audit [product bug, T534a]; qa_linux_first_error [stale, T651j]; own_wave2_subtimers_and_scaling [stale, T595]; build_scaling x2 open).

## Results read after the pause (orchestrator, 2026-12-28 13:57)
- Timing, solo, 3 rounds, two compilers alternating (`perf.log`): `build_scaling_o1` fails in each round with one compiler (ratio 5.08-5.12, limit 5.00; 150 units 0.330 s, 600 units 1.69 s) and passes with the other (4.75-4.78; 0.55 s, 2.64 s). Reproducible, not load noise. `build_scaling` (4.45) and `own_scaling` (6.96, limit 8) pass solo.
- memgate: FAIL on `b5_axiom0_stage1` only (4940.9 MB, complete stage 1 because of the stale stub list). T588 records the list again (3590 MB there).
