# T499l QA report

## Round 0

Independent QA gate for task `T499l` (split `compiler/interp/interp.ax` into `compiler/interp/exec/{intrinsics,simd,stmt,sched}.ax`, ADR-0054 D3).

All builds, equivalence checks, and `taskgate.py` runs were executed strictly inside the isolated snapshot `build-snap-T499l/` (HEAD `17554060` + T499l's 9 files, bundles regenerated); the main working tree was never built or tested.

### Summary of Checks

| Check | Command / Scope | Result |
|---|---|---|
| `taskctl.py changes T499l` | From repo root | PASS (exit 0; 9 files, 0 `REFUSED`) |
| Verbatim move check | `HEAD:compiler/interp/interp.ax` vs `interp.ax` + `exec/{intrinsics,simd,stmt,sched}.ax` | PASS (0 logic/body diffs; only 38 `pub` promotions + 13 unused `use` lines removed; `exec/reflect.ax` diff len 0) |
| Docs & maps | `compiler/README.md`, `tools/archcheck_rules.txt`, `tools/affected_map.txt` | PASS (all updated cleanly) |
| `tools/archcheck.py` | From repo root & inside `taskgate.py` | PASS (`archcheck: 293 files scanned, 0 violations`) |
| `tools/axtest_affected.py --check-map` | From repo root | PASS (`MAP-CHECK OK`) |
| `harness_check.py` | `.claude/skills/axiom-tasks/scripts/harness_check.py` | PASS (`HARNESS OK`; 1 non-blocking WARN on optional `guard.py` hook) |
| Fixed point (O1) | SHA-256 of `build-snap-T499l/build/axiomc{,2,2_O1,3,3_O1}.exe` | PASS (`11,347,456` bytes, `sha256=8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`, byte-identical) |
| `tools/refactor_equiv.py` | `--before _workspaces/artifacts/compiler-cache/axiomc2_O1_bf2a543762e37906.exe --after build/axiomc2.exe --jobs 2` inside `build-snap-T499l/` | PASS (`REFACTOR-EQUIV OK: 1814 files checked (1814 MIR, 1720 exe, 6 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 399.1s`) |
| `tools/taskgate.py` | Inside `build-snap-T499l/` (`-j 2`, `--cache-dir _workspaces/artifacts/compiler-cache`) | 1127/1128 PASS, `memgate PASS`, `archcheck` clean, `smoke-check OK`, all 3 tool self-test suites PASS; 1 non-task flake investigated below |

### Detailed Evidence

#### 1. `taskctl.py changes T499l`
Exit 0, no `REFUSED` lines. Exactly 9 staged files:
- `_workspaces/reports/T499l-report.md`
- `compiler/README.md`
- `compiler/interp/exec/intrinsics.ax`
- `compiler/interp/exec/sched.ax`
- `compiler/interp/exec/simd.ax`
- `compiler/interp/exec/stmt.ax`
- `compiler/interp/interp.ax`
- `tools/affected_map.txt`
- `tools/archcheck_rules.txt`

#### 2. Verbatim Move Verification
Line counts in `build-snap-T499l/`:
- `HEAD:compiler/interp/interp.ax`: `11,392` lines
- After `compiler/interp/interp.ax`: `4,056` lines (`git diff --stat`: `1 file changed, 681 insertions(+), 8017 deletions(-)`)
- `compiler/interp/exec/intrinsics.ax`: `990` lines
- `compiler/interp/exec/simd.ax`: `1,192` lines
- `compiler/interp/exec/stmt.ax`: `2,723` lines
- `compiler/interp/exec/sched.ax`: `2,828` lines
- Total new lines under `exec/`: `7,733` lines
- `compiler/interp/exec/reflect.ax`: `git diff HEAD` length `0` (untouched)

Exact multiset comparison of every non-empty line from `HEAD:compiler/interp/interp.ax` against the union of `interp.ax` + `exec/{intrinsics,simd,stmt,sched}.ax`:
- `missing_exact`: 51 unique lines (38 declarations promoted with leading `pub ` + 13 unused `use` lines).
- `missing_after_pub_norm` (normalizing only leading `pub `): 13 unique lines — all 13 are unused `use` imports:
  - `compiler.diag.format.diag_buf_push_byte`
  - `compiler.types.types.{ConstEvaluator, ConstValue, SIMD_ROP_MASK_BITMASK}`
  - `compiler.mir.mir.{MIR_ATOMIC_ADD, MIR_ATOMIC_AND, MIR_ATOMIC_SUB, mir_const_set_int_hi, MIR_RVALUE_VECTOR_OP, MirRvalue}`
  - `compiler.mir.drop.mir_find_drop_impl_fn`
  - `compiler.interp.value.{INTERP_MSG_UB_USIZE_AS_PTR, interp_comptime_fail}`
- Zero body/logic lines altered, dropped, or renamed.

#### 3. Fixed Point (Stage-2 == Stage-3)
Verified SHA-256 directly on `build-snap-T499l/build/`:
- `axiomc.exe`: `11347456` bytes, `sha256=8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`
- `axiomc2.exe`: `11347456` bytes, `sha256=8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`
- `axiomc2_O1.exe`: `11347456` bytes, `sha256=8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`
- `axiomc3.exe`: `11347456` bytes, `sha256=8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`
- `axiomc3_O1.exe`: `11347456` bytes, `sha256=8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`
- `axiomc1.exe`: `51336704` bytes, `sha256=aebe0dd167f64790442215ca40ecfcd50053e1db3fd791b816edae1814b067ef`
- Cached HEAD `17554060` baseline (`_workspaces/artifacts/compiler-cache/axiomc2_O1_bf2a543762e37906.exe`): `11347456` bytes, `sha256=e9a6fe9a8d4e0a0205db82d6580073121930ebfeac706fbd5c3f1968504c624d`
- Cached T499l (`_workspaces/artifacts/compiler-cache/axiomc2_O1_11a52d3c1a968d6b.exe`): `11347456` bytes, `sha256=8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`

#### 4. Full-Corpus Equivalence (`tools/refactor_equiv.py`)
```
Set-Location "build-snap-T499l"
python tools/refactor_equiv.py --before "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache\axiomc2_O1_bf2a543762e37906.exe" --after "build/axiomc2.exe" --jobs 2
```
Output:
```
REFACTOR-EQUIV OK: 1814 files checked (1814 MIR, 1720 exe, 6 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 399.1s
```

#### 5. `taskgate.py` Result
Command (run once inside `build-snap-T499l/`):
```
python tools/taskgate.py --task T499l --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T499l.json"
```
- Planned: `503 ids (own 0, affected 465, smoke 38; deduplicated), 6 under selfhost/` (6 deferred to periodic full run)
- Cache: `CACHED 0, miss 154, uncacheable 349, stored 119, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
- `WEAK-NATIVE: 11 in the run; 0 in the task's own/changed tests`
- Tool self-tests:
  - `tools/tests/archcheck` PASS (`SELFTEST 55 tests, 0 failures, 0 errors, 5.7 s`)
  - `tools/tests/axtest` PASS (`SELFTEST 177 tests, 0 failures, 0 errors, 247.8 s`)
  - `tools/tests/taskgate` PASS (`SELFTEST 57 tests, 0 failures, 0 errors, 121.0 s`)
- `archcheck`: clean (exit 0) `archcheck: 293 files scanned, 0 violations`
- `smoke-check (tests/smoke.list)`: OK; est. worst-case draw 70 s
- `memgate`: **PASS** (exit 0, 8.9 s, milestone M2):

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.9 (-1.9 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

- `axtest`: `TOTAL 1128 PASS 1127 FAIL 1 SKIP 0 XFAIL 0` (exit 1, duration 14m11s)
- Smoke seed: `840572074`

#### 6. Investigation of Single `taskgate.py` Failure
`FAILED run/async/oracle_aio_wait/timeout_zero_and_positive.ax [native-O1]`:
- Expected stdout: `OK timeout_zero_and_positive t0=0 t0_fast=1 woken=0 after_wake=0 tpos=0 tpos_waited=1\n`
- Actual stdout: `OK timeout_zero_and_positive t0=0 t0_fast=1 woken=0 after_wake=0 tpos=0 tpos_waited=0\n`
- Root cause: Not caused by T499l. The failure is in the `[native-O1]` executable timing assertion `monotonic_ns() - s1 >= 1_000_000u64` after a 5 ms `aio_wait` call (Windows timer/IOCP granularity flake under load). Furthermore, `refactor_equiv.py` verified **0 diffs across all 1,720 native executables and 1,814 MIR dumps** (including this test) between HEAD `17554060` and T499l.
- Isolated re-run in `build-snap-T499l/` (`--no-cache`):
  - After (T499l `build/axiomc2.exe`): `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`
  - Before (HEAD `17554060` `axiomc2_O1_bf2a543762e37906.exe`): `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`

### Findings

None against T499l.

### Follow-ups

- `tests/run/async/oracle_aio_wait/timeout_zero_and_positive.ax`: `[native-O1]` checks `monotonic_ns() - s1 >= 1_000_000u64` after a 5 ms `aio_wait`; under load on Windows this can flake to `tpos_waited=0` (unrelated to T499l, which produces a byte-identical `.exe` to HEAD `17554060`). Recommend `axiom-architect` consider loosening the lower bound or adding margin for Windows timer resolution.
- Reduced stage-1 stub list refresh (noted in engineer report): `python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`.

## Files changed

None added by QA.

VERDICT: PASS round=0
