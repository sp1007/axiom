# T558f QA

## Round 0

Snapshot: `build-snap-T558f` = HEAD cf6f8a25 + the change (four tracked files and the task report). Compiler rebuilt there with
`python tools/build_axiomc.py`: `FIXED-POINT (O1) OK`, sha256 `ba6c66c470187b4a...` (differs from the implementer's `9f4de2b0...` because T528b changed
`compiler/mir/builder.ax`), `STAGE0-GUARD OK` including the Xin chào thế giới program.

### Taken over, not repeated
The implementer's full task gate on HEAD d37afba9 + the change: `taskgate-T558f.json` read, not re-run. It says 612 ids, `TOTAL 1135 PASS 1128 FAIL 0
SKIP 6 XFAIL 1`, `BASELINE OK`, no new failures, archcheck clean, MEMGATE PASS, exit 0. T528b passed its own gate. I found no reason to run the complete gate.

### Run here with the new compiler
| Check | Result |
|---|---|
| The eleven ids, `--no-cache -j 2` | `TOTAL 11 PASS 11 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK` |
| Ids observing `coff.ax`/`pass_contracts` (all of them), 60 drawn from the `mir.ax` observers, `tests/run/attr_int_fn` (4 files), a draw over the other groups; `--gate -j 2` | `TOTAL 355 PASS 350 FAIL 0 SKIP 5 XFAIL 0`, `BASELINE OK` |
| One more id each for fuzz, inspect, link2, perf, resolve, typeck (the draw above had hit non-test files there) | `TOTAL 12 PASS 12 FAIL 0`, `BASELINE OK` |
| `memgate --corpus small` | `MEMGATE PASS` (5 workloads, M2; largest arena change +0.5 %) |
| `archcheck` | 286 files, 0 violations |

The 5 skips are the `axiom0-internal` tests in the selection. The 355 run also listed 7 `UNKNOWN-ID` entries: fixture files my draw picked, not tests.

Affected-set derivation: taken from the implementer's JSON (`affected.ids` reasons). I selected the ids whose reason names `coff.ax` or `pass_contracts`,
then a seeded draw of 60 of the `mir.ax` observers.

### Caller's checks
1. Diff: `@derive(Copy)` on `SectionId`, `MirLocalId`, `Fingerprint128`, and 11 removed lines in the baseline, none added, no other line lost. Comment: see F1.
2. No file under `tests/` is changed, so no expectation was changed. Native liveness: a wrapper (scratch only) loaded the real oracle, altered the first line
   of one expected string and ran `main()`. All four FAIL at a native executable:
   - `opt_slp_vec` `EXPECTED_PROBE_STDOUT`: `stdout mismatch ... under -O0`
   - `opt_loop_vec` `EXPECTED_PROBE_STDOUT`: `stdout mismatch ... under -O0`
   - `translation_val` `EXPECTED_EQUIV_STDOUT`: `equiv run mismatch (-O0)`
   - `e15_6_lto_pgo_gc` `EXPECTED_PROBE_STDOUT`: `stdout mismatch ... under -O0`
3. No `Drop`, `Copy` or `Clone` impl for the three types in `compiler/` or `std/`; each holds plain integers (`u32`, or two `u64`) and owns nothing. Deriving
   `Copy` only accepts more programs; it cannot turn an accepted program's move into a double release. `compiler/query/db` has a separate struct also named
   `Fingerprint128`; it is unchanged and `query.db` passes `check`.
4. Module sweep (my own script, `check` on each non-bundle module with its `use compiler.` closure):
   - Control, the three sources at HEAD: the six modules fail with `AX_DERIVE_FIELD_BOUND` 7, 7, 5, 5, 1, 2 (perf_telemetry, gc_icf, vec_lower, slp,
     vectorize, translation_val), the same counts as the report. This reproduces the cause.
   - With the change: all modules outside the bundle pass, not only a sample: 96 of 96 `rc=0`, no `AX_DERIVE_FIELD_BOUND`. My script counts 96 modules
     against the report's 94 (my bundle list is derived differently); the superset passes.

### Findings
F1 (note, not blocking): `_workspaces/baseline-failures.txt:30-32`. The header "Admitted 2026-12-23 ... (T559a-report)" and its two lines "Evidence:
AX_DERIVE_FIELD_BOUND since T558 ... The first id was rerun alone and fails; the second is from T559a's gate" describe only the removed ids. They now sit
directly above `selfhost/fixedpoint/fixedpoint.test` (T798) and `build/stage1_bundle/reduced_compiler.test` (T796), which have other causes (added later by
eef3e7a8 without a header of their own). Expected: the three lines removed or replaced by one that names T798/T796. The report says the comments were kept.
Repro: `sed -n 30,34p _workspaces/baseline-failures.txt` in the snapshot. Comment only; no tool reads it as an entry. Best fixed before `accept`.

### Follow-ups (for the architect)
- No single test says "every module outside the axiomc bundle type-checks". The breakage was visible only through eleven engine tests, which the gate of
  the task that introduced the rule evidently did not select, and they stayed red at HEAD. Proposed: one test, for example
  `tests/build/nonbundle_modules_check`, that assembles each such module with its closure, runs `check` and names every failing module; select it in
  `tools/affected_map.txt` for changes under `compiler/types`, `compiler/resolve` and `compiler/hir`. The sweep took about a quarter of an hour
  sequentially here, so it may need to be split into several ids.

### Not done
No QA test added: the eleven existing tests already cover the change, and the guard above needs its own task (runtime and selection rules).

## Files changed

VERDICT: PASS round=0
