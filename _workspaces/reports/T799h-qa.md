# T799h QA

## Round 0

Snapshot `build-snap-T799h`, HEAD `bddc2911` + the task's 4 files + my 2 test files. Evidence files: `C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T799h-qa/`.

### Review of the diff
- **Row layout.** `stride` is `lc` rounded up to 8, all rows (`bb_in`, `cur`, the async `cur`) come from `arena_alloc_raw(.., 8)`, and block offsets are multiples of 8, so every word access is aligned. Every write into `bb_in` or `cur` by a local index is guarded by `< lc` (all sites read), so padding stays 0; it cannot make a row look reachable or changed.
- **Merge.** Old: `new = old | src` per byte, changed if any byte differs. OR has no carry between bytes, so the word form gives the same bytes and the same answer for every byte value. The masked push patches `cur[v]` for one push and restores it.
- **`bb_out` removed.** The terminator of a block is fixed, so an unchanged output has already been pushed to the same successors, whose rows only grow: the repeated OR changes no byte, no `dirty` and no `changed`. The first visit of an unreachable block pushes zeros, also a no-op. The same blocks are therefore visited in the same sweeps and the final `bb_in` is identical. Errors are only emitted by the last pass over the blocks (index order), which changed only in how it loads a row, so their order is unchanged.
- **Async checks.** Same offsets with `stride`; no check was dropped.

### Runs by me
| check | result |
|---|---|
| `build/axiomc2.exe` in the snapshot was stale (built on b002fc69; 4 `std/sys/windows` files changed since). Rebuilt with `python tools/build_axiomc.py` | `FIXED-POINT (O1) OK` sha256 `90b43ecc9691d79b...`, `STAGE0-GUARD OK` |
| bundle identity `-O1`: the seed compiler of that build has HEAD's old `verifier.ax` (hash compared) | its output (SEED-A) and that of the new compiler (STAGE2) are both `90b43ecc9691d79b` |
| `check` on every file of `tests/ui` and `tests/verify`, old against rebuilt compiler (implementer's `identity.py`, read first) | 875 comparisons, 0 differ, 778 with diagnostics |
| `check` on the 243 files of `tests` with `async`/`await` (not the generated bundles), old against the implementer's new compiler | 0 differ; 15 guard and 8 view across-await errors among them |
| own fuzzer: random MIR bodies, 1 to 129 locals, 1 to 25 blocks, all terminators except suspend, drop flags; same two compilers, exit code and full output | 8300 bodies, 0 differ; about 7700 rejected, each of the 4 ownership codes in at least 1800 bodies |
| `python tools/taskgate.py --task T799h --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` | exit 0, block below; includes `selfhost/verify` and the final `verify_rows.test` with the UNINIT_USE cases |
| the 12 deferred selfhost ids (`own_mir_verify`, `backend`, `driver`, `interp_opt`, `obj_link_driver`, `opt`), `--no-cache -j 2` | `TOTAL 31 PASS 31 FAIL 0`, BASELINE OK |

The gate rules leave the 12 deferred ids to the periodic run; I ran them because of the risk of this change. My first attempt matched 0 ids (CRLF in the id file) and is not counted.

### Mutations
- **"Changed" looks only at the last changed word and ignores its top byte** (`verify_row_or`), full compiler rebuilt: `verify_rows.py --only mir` FAILS (7 bodies, `loop_carried` with local 7 and others), my fuzzer finds 8 of 600. The `rows` part with the same mutation FAILS in the interpreter and natively at `-O0` and `-O1` (exit 6), so the native leg is live.
- **`cur[v]` not restored after a masked push**, full compiler rebuilt: no MIR body can see it, because nothing reads `cur[v]` before it is overwritten or reloaded. The `rows` part checks the restored byte directly (return 10); I did not run that part with this mutation.

### Acceptance
1. Identical output, fixed point, `check` on `tests/ui`: met. The `-O0` identity I did not rerun; I read the implementer's `measure.log` (both `32db44831d47a9c5`).
2. Time (amended criterion): met. Recomputed from the implementer's recorded profiles, not measured again: 26.5/8.6, 20.3/6.8, 20.5/7.2 s; without `drop_zero_u8` 21.5/4.2, 16.6/3.3, 17.1/3.2 s, about 5 times; medians with it 2.85 times. The figure without it is a subtraction, as the report says.
3. Broken MIR at all sizes and borders: met (452 bodies, plus my 480).
4. Interpreter: met (`rows` and 59 bodies in the interpreter, `selfhost/verify` and `own_mir_verify`).
5. memgate PASS, task gate exit 0, report complete: met.

The report's claims that I checked hold. Not checked: its 3454 `tests/run` comparisons (log line read only) and the `--corpus full` memgate (log read only).

### Findings
None.

Notes, not findings:
- `verify_rows.test` takes about 6 to 7.5 minutes on the loaded machine (timeout 1500 s).
- For `.mir` input the diagnostics have no span and are printed grouped by code, so no `.mir` test can observe the emission order; that rests on the argument above and on the `.ax` comparisons.

### Task gate
```
planned: 103 ids (own 11, affected 67, smoke 37; deduplicated), 10 under selfhost/
| own | 11 | 15 | 15 | 0 | 0 | 0 | 0 |
| affected | 67 | 104 | 104 | 0 | 0 | 0 | 0 |
| smoke | 37 | 60 | 60 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 103 | 163 | 163 | 0 | 0 | 0 | 0 |
unmatched changed files: none
CACHED 0, miss 50, uncacheable 53, mismatch none
WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
BASELINE OK; failing ids: none
archcheck: clean, 290 files scanned, 0 violations
| b1_hello_O0 | 0.13 (+0.8 %) | 0.85 (+0.1 %) | 11.4 (-0.9 %) | PASS |
| b1_hello_O1 | 0.13 (+0.8 %) | 0.85 (+0.1 %) | 11.7 (+0.0 %) | PASS |
| b2_json_fmt_O1 | 13.26 (-0.5 %) | 24.75 (+0.8 %) | 39.1 (+1.3 %) | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.74 (+0.0 %) | 59.1 (+0.2 %) | PASS |
| b4_gen_large_O1 | 8.33 (+1.5 %) | 27.07 (+0.5 %) | 60.7 (+0.7 %) | PASS |
MEMGATE PASS (5 workload(s))
TASKGATE T799h exit=0
```
Affected set: `compiler/verify` maps to `tests/verify`, `selfhost/verify`, the pass-contract and translation-validation groups; everything in `tests/perf/own_scaling`; `bundles_current` of each bundle that embeds the verifier.

### Follow-ups
- `tools/bootstrap.py` looks for a seed by reading the whole compiler cache (about 7 GB): some 15 minutes on this disk between stage 1 and the seed, with the shared build lock held. The cache needs pruning or a cheaper lookup.
- `tools/axtest.py --id-file` exits 0 with `TOTAL 0` when no id matches; it should be an error.

## Files changed
- tests/perf/own_scaling/qa_verify_edges.py
- tests/perf/own_scaling/qa_verify_edges.test

VERDICT: PASS round=0
