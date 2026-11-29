# T428h QA — drop flags of `async fn` locals kept across `.await`

## Round 0

Snapshot `build-snap-T428h` (HEAD 56502ca7 + T428h change set + QA test), refreshed with `taskctl.py snapshot T428h`:
`bundles regenerated in build-snap-T428h: 47 generator(s), 164 file(s)` (no BUNDLES FAILED).

### Change set
`taskctl.py changes T428h`: stages the report, `compiler/mir/async_lower.ax`, `compiler/mir/drop.ax` and the 5 tests.
No REFUSED line other than the QA test `qa_multi_suspend_nested.ax`, which is listed under `## Files changed` below.
`compiler/hir/lower.ax` and `compiler/mir/builder.ax` are dirty in the main tree (other tasks) and are correctly not
in the snapshot. HEAD 3bf8e18e..56502ca7 touches only harness files + the restored bundle (no compiler source).

### Build
- `cmake -S bootstrap/axiom0 -B build -G Ninja -DCMAKE_C_COMPILER=gcc && cmake --build build`: CMAKE_OK, 0 warnings
  (`_workspaces/T428h_qa_cmake.log`).
- `python tools/build_axiomc.py --out build --root . --stage 2` (`_workspaces/T428h_qa_axiomc.log`): axiom0 rebuilt
  Release from clean, `STAGE1 OK` (sha256 7045ff96…), `STAGE2 (O1) OK` sha256 `95246e7904ebe5ec` (identical to the
  engineer's reported stage-2 hash). Environment note (not a finding): my manual gcc configure left a Debug
  `CMakeCache` in `build/`, and the Debug axiom0 stack-overflowed in stage 1 (rc 0xC00000FD); after deleting the cache
  and axiom0 manifest, build_axiomc's own Release configure built cleanly.

### Own tests + adversarial test (native evidence)
`python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 -v run/async/drop_flags_across_await`:
6 files x (interp, native, native-O1) = 18/18 PASS, WEAK-NATIVE 0. Every test checks an exact `// stdout:`.
- Fail on HEAD: with the engineer's HEAD compiler (`_workspaces/T428h_axiomc_head.exe`, copied to
  `qa_head_axiomc.exe`) all 18 results FAIL with stdout diffs (double drop / drop of uninitialized), interp, native and
  native-O1, including the QA test (`two0`: `after d1 =1` duplicated drop on resume path).
- Mutation spot-proof: changed `whole_move.ax` expectation `bor1 eat d1 after =1` -> `bor1 eat d1 after d1 =1` in the
  snapshot only: FAIL interp/native/native-O1 (`stdout differs at byte 18`), restored (cmp against main tree OK).

### Gate scope (taskgate)
`python tools/taskgate.py --task T428h --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428h.json`
(`_workspaces/T428h_qa_taskgate.log`), exit 0:

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 6 | 18 | 18 | 0 | 0 | 0 | 0 |
| affected | 213 | 402 | 400 | 0 | 2 | 0 | 130 |
| smoke | 35 | 56 | 56 | 0 | 0 | 0 | 22 |

`TOTAL 456 PASS 454 FAIL 0 SKIP 2 XFAIL 0`, BASELINE OK, failing ids none, WEAK-NATIVE 0 in task scope (3 in run,
pre-existing), archcheck clean (252 files, 0 violations), smoke-check OK, cache mismatch none, unmatched none.
Affected-set derivation: `compiler/mir` map rows (tests/run/drop, tests/verify, tests/selfhost/{mir,drop}, …),
generator check of every bundle embedding `compiler.mir.drop` (`bundles_current.test` of abi, backend, driver, drop,
interp, interp_opt, lir, mir, obj_link_driver, opt, own_mir_verify, verify) and every regenerated bundle as a changed
test file. `selfhost/own_mir_verify/bundles_current.test` (the implementer's failure) now PASSes; the
`obj_link_driver` smoke bundle also passed in this run.

### Acceptance suites
Since the gate scope does not cover all of `run/async/**`, `std/async`, `conformance/p11`, run explicitly:
`python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal -j 2 --gate --baseline _workspaces/baseline-failures.txt run/async/ mir/async std/async conformance/p11 run/drop/ inspect/async run/intrinsics/`
(`_workspaces/T428h_qa_suites.log`): `TOTAL 654 PASS 654 FAIL 0 SKIP 0 XFAIL 0`, WEAK-NATIVE 0, BASELINE OK
(includes the T134 canaries under `run/intrinsics/` and `inspect/async` layout tests, so layouts of `async fn`s
without moved live locals are unchanged).

### Code / spec review
- SPEC-33 AXS-ASY-043 item 7 last bullet and AXS-ASY-044 item 2 ("if a local in DropLive(SP_k) is only conditionally
  initialized … its conditional drop flag is consulted") are implemented as specified: flags are state fields only for
  live-across locals that are not definitely initialized at some live suspension (`async_local_must_init_at`, AND-meet
  fixpoint, correct first-reach initialization) or that have per-leaf partial-move flags (SPEC-12 AXS-DROP-003).
  Locals wholly and definitely initialized keep poll-frame flags re-armed on restore — exact, and keeps the
  "no flag when the state tag determines initialization" rule. ADR-0050 in-place locals are covered (the `bor`
  variants). The design choice is documented in the report; no silent semantic choice. Recommended for the
  architect to fold into ADR-0050 / SPEC-33 (Follow-ups).
- Cancellation glue: leaf order of `drop_coro_sub_glue` matches declaration-order drop; verified by `nest`
  (`(Guard,(Guard,Guard))`, inner `.1.0` moved: resume and cancel both `d2 d5`) and `enum_partial_move.ax`.
- Locks respected: only `compiler/mir/async_lower.ax` and `compiler/mir/drop.ax` (locks) and tests under `paths:`
  changed; no axiom0, shared-file or diagnostic changes; no BOOTSTRAP-SHORTCUT.

### Notes (not FAIL)
- `drop_async_flag_map` fallback (marker/elaborator leaf mismatch) leaves the slot's state flag fields unwritten while
  `drop_expand_coroutine` still reads them from `f_arr`; unreachable by construction per the report, but if it ever
  triggers the cancellation glue would read stale fields. Suggest clearing the `f_arr` flag entry (or an ICE) in a
  later touch.
- The interpreter-only `block_on(f(-1i64))` panic the implementer found is a pre-existing oracle defect; it should be
  filed by the architect.

### Follow-ups
- Architect: record the state-kept drop-flag layout (fields after sub-futures; whole flag bool, init flag + per-leaf
  u8) and the dispatch-block marker contract in ADR-0050 or SPEC-33 AXS-ASY-041/044.
- Architect: file the interp negative-literal argument defect (report "Pre-existing defects" 1).

## Round 0 (rebase)

Rebase gate after HEAD moved 56502ca7 -> bda2c29d (T428n accepted: `compiler/mir/builder.ax`, `compiler/hir/lower.ax`).
Manual adversarial / native spot-proof steps from Round 0 are not repeated (orchestrator instruction); the change set is
unchanged.

### Change set
`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428h`: stages the two reports, `compiler/mir/async_lower.ax`,
`compiler/mir/drop.ax` and the 6 tests under `tests/run/async/drop_flags_across_await/`; no REFUSED line.
Snapshot `build-snap-T428h` at bda2c29d plus this change set; regenerated bundles present as working-tree changes (20
selfhost bundles), no BUNDLES FAILED.

### Build
The snapshot's `axiomc2.exe` predated T428n (19:34), so it was rebuilt:
`python tools/build_axiomc.py --out build --root . --stage 2` (`_workspaces/T428h_qa_axiomc_rebase.log`): EXIT 0,
REBUILT for sources `compiler/hir/lower.ax`, `compiler/mir/builder.ax`; FIXED-POINT (O1) OK
sha256(axiomc2) == sha256(axiomc3) == 33c9b067...ef80af; STAGE0-GUARD OK (6 smoke programs incl. Xin chao the gioi).
No change under `bootstrap/axiom0`, so the axiom0 CMake build was not repeated.

### taskgate
`python tools/taskgate.py --task T428h --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428h-rebase.json`
(`_workspaces/T428h_qa_taskgate_rebase.log`, wall 2462 s, no cache hits):

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
| own | 6 | 18 | 18 | 0 | 0 | 0 | 0 |
| affected | 213 | 402 | 399 | 1 | 2 | 0 | 0 |
| smoke | 35 | 56 | 56 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 246 | 456 | 453 | 1 | 2 | 0 | 0 |

Affected-set derivation: `compiler/mir` map -> `tests/run/drop`, `tests/verify`, `tests/selfhost/{drop,mir}`; generator check
of every bundle embedding `compiler.mir.drop` (`selfhost/<g>/bundles_current.test`); all changed (regenerated) bundle
test files. UNMATCHED none. archcheck clean (252 files, 0 violations). WEAK-NATIVE 0 in the task's own/changed tests (3 in
the run, all outside task scope). Smoke seed 3600353217 (incl. `run/str/hello.ax`, `ui/typeck/type_unknown.ax`,
`diff/002-arithmetic.ax`).

taskgate exit 1: one new failure outside the baseline, `selfhost/driver/qa_driver_full_interp.ax` (regenerated bundle,
`timeout: 1800`, modes interp+native). The taskgate log does not record its failure kind.
- Re-run alone with `--timeout-scale 6 --no-cache` (`_workspaces/T428h_qa_rerun_rebase.log`): `TOTAL 3 PASS 3`, EXIT 0.
- Re-run alone at the normal timeout, `--no-cache` (`_workspaces/T428h_qa_rerun2_rebase.log`): `TOTAL 3 PASS 3`, EXIT 0,
  wall 334 s.
- The same id passed in the Round 0 gate (`TOTAL 456 PASS 454 FAIL 0 SKIP 2`).
The machine was shared with other agents' test runs during the 41-minute `-j 2` gate. The failure does not reproduce
alone, even at the normal timeout, and its output matches exactly (4 `stdout:` lines, both modes). Classified as a
load-related transient, not caused by the task. Not baselined.

### Follow-ups
- Tooling (QA/taskgate owner): the taskgate log and `--json-out` keep only failing ids, not the per-result kind
  (FAIL/TIMEOUT/CRASH) or its tail. A one-off failure cannot be classified after the fact. Record the result kind and the
  last stderr lines per failing id.
- Round 0 follow-ups (ADR-0050/SPEC-33 drop-flag layout note; interp negative-literal argument defect) still stand.

## Files changed
- tests/run/async/drop_flags_across_await/qa_multi_suspend_nested.ax

VERDICT: PASS round=0 (rebase)
