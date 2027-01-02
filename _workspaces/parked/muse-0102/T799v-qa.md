# T799v QA round 0

Gate in snapshot `build-snap-T799v` (Linux, `-j 2`), WIP files byte-identical
to the main tree (`compiler/backend/session.ax`, `compiler/mir/builder.ax`,
`compiler/mir/drop.ax`):

- taskgate exit 0: axtest `TOTAL 1033 PASS 910 FAIL 0 SKIP 123`, BASELINE OK,
  WEAK-NATIVE 0 in the task's own tests (19 elsewhere), archcheck clean
  (534 files, 0 violations), memgate PASS 5 workloads (milestone M2).
- Targeted `perf/build_scaling --no-cache`: TOTAL 4 PASS 4 FAIL 0,
  WEAK-NATIVE 0.
- Smoke `--no-cache`: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only.
- `axiom0_parse_check --root build-snap-T799v`: OK.
- harness: 3 pre-existing problems (T559y/T559z acceptance, hooksPath).
- `taskctl changes T799v --allow-unlisted`: exit 0, exactly the 4 listed files.
- Fixed point: `build/axiomc2` == `build/axiomc3` sha256 `860a7809ca9d2a7c…`,
  matching the impl report.
- Baseline: no `build_scaling` line in `_workspaces/baseline-failures.txt`,
  nothing to remove.

Adversarial: generated program with 150 closures capturing a droppable `R`
(forces the closure-type index past two growths) and 150 const tables
(forces const-symbol dedup growth): total 22500 as computed by hand, each of
the 150 drops exactly once (`d149`..`d0`), interpreter and native `-O1`
agree on stdout.

Loaded-machine acceptance: 3 runs of `build_scaling.py --opt O0` beside a
CPU hog all `OK build scaling`, ratios 4.27 / 4.13 / 4.08 (limit 5.00).

Mutation: `stdout-contains` expectation in `build_scaling_o1.test` mutated
in the snapshot -> FAIL as required; restored byte-identical
(sha256 `4d47b344…`) -> PASS again.

Not verified: Windows leg / `axiom0 build` on the bundle (CI decides);
a64bc7c4 comparison (compiler not at hand; report table is HEAD seed vs WIP,
which shows no pass growing more than ~4.2x for 4x input and the two
quadratic scans removed).

VERDICT: PASS round=0
