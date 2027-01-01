# T651q QA — round 1

Gate in snapshot `build-snap-T651q` (Linux, `-j 2`), compiler built from
snapshot sources (`build_axiomc.py --stage 3`, FIXED-POINT O1 OK
`4ed6deed…`, peak ~927 MB default):

- taskgate `--task T651q -j 2`: exit 0, axtest TOTAL 231 PASS 205 FAIL 0
  SKIP 26, BASELINE OK, WEAK-NATIVE 0; memgate inside taskgate PASS.
- memgate `--corpus small` standalone: PASS 5 workloads, caps unchanged
  (no limit raised in the diff).
- Targeted `build/low_memory run/low_memory --no-cache`: 3/3 PASS,
  WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck: 534 files, 0 violations. `axiom0_parse_check --root .`: OK.
- harness: 3 pre-existing problems (T559y/T559z no Acceptance,
  core.hooksPath=/dev/null), none from T651q.
- `taskctl changes T651q` (snapshot): exit 0, exactly the 3 files +
  report (snapshot task file predates the path extension, hence WARNs).
- Adversarial: `--low-memory --pie -lc` with `@link("c")` puts + print
  through a pipe: rc 7, full stdout `qa-printqa-puts`, ET_DYN — the
  pie/@link fallback to the single-process path works. Static
  `--low-memory` with `@link("c")` refuses with a clear diagnostic
  naming `--pie -lc`, not a silent drop.
- Mutation: expected stdout `142` -> `143` in
  `check_low_memory_per_module.py` makes the targeted test FAIL;
  restored byte-identical (sha256 `23b2c91a…` before/after) and PASS.

## Why FAIL despite green gates

Acceptance is not met on the evidence in the report, and a check that
cannot decide must not pass silently:

1. Wall time ≤ 3x default is explicitly **not proven**: the report's
   low-memory runs were load-dominated (510.9 s / 667 s wall vs 201.6 s
   default) and it says "QA/CI should measure on a quiet machine".
   Round 0 measured 4.4x; the lever applied (larger units) is not
   measured unloaded. SPEC-76 AXS-MEM-007 even states ≤ 2x.
2. Report/code mismatch: report says `LOW_MEM_UNIT_MAX_BYTES`
   650000 -> 1300000 and peak measured at that size; the code has
   2000000. The 405.2 MB peak therefore does not describe the shipped
   unit size, and the B6 512 MB margin at 2 MB units is unmeasured.
3. The 30-program check used the first 30 `tests/run/**/*.ax`, not
   30 programs of `tests/smoke.list` as acceptance states.
4. Windows/WSL fixed point and `axiom0 build` on the bundle were not
   run (report states this); the Linux fixed point is claimed but the
   acceptance leg is Windows/WSL.

Fix round should: measure default vs `--low-memory` wall + peak on a
quiet machine at the shipped unit size (or set the unit size to the
measured one), redo the 30-program check from `tests/smoke.list`, and
correct the report numbers. No memory limit was raised; do not raise
one to pass.

VERDICT: FAIL round=1

## Round 2

Gate in snapshot `build-snap-T651q` (Linux, `-j 2`):

- taskgate `--task T651q -j 2`: exit 0, axtest TOTAL 228 PASS 202
  FAIL 0 SKIP 26, BASELINE OK, WEAK-NATIVE 0; memgate inside PASS.
- Targeted `build/low_memory run/low_memory --no-cache`: 3/3 PASS,
  WEAK-NATIVE 0. Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5
  (windows-only, not PASS).
- archcheck 534 files clean; `axiom0_parse_check --root .` OK;
  harness 3 pre-existing problems; `taskctl changes` exit 0 exactly
  the 3 files + reports (snapshot task file predates path extension).
- Round-1 findings addressed: shipped unit 3200000 matches measured
  size; sequential wall ratio 1.58x / CPU 1.78x under 3x bar and
  SPEC-76 2x; peak 405.2 MB < 512 MB cap, no limit raised;
  30 programs from `tests/smoke.list` byte-identical 30/30;
  Linux fixed point byte-identical.
- Adversarial: `--low-memory --pie -lc` puts+print through pipe rc 7
  full stdout, ET_DYN; static `--low-memory` @link refuses naming
  `--pie -lc`.
- Mutation: expected stdout `142` -> `143` FAIL, restored
  byte-identical sha256 `23b2c91a…`, PASS again.
- Not verified: Windows/WSL fixed point, `axiom0 build` bundle (CI).

VERDICT: PASS round=2
