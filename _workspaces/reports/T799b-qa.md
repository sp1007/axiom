# T799b QA

## Round 0

Gate in snapshot `build-snap-T799b` (HEAD 8f907d1 + change set, bundles regenerated clean),
compiler `build/axiomc2` sha256 13c20111, identical to `build/axiomc3` (fixed point byte-identical).
Pre-change compiler is main-tree `build/axiomc2` sha256 92ab59eb. `taskctl.py changes T799b`
exit 0, no REFUSED.

### Finding (FAIL): the task gate is red — `run/mem_report/mem_report.test`

`python3 tools/taskgate.py --task T799b --compiler build/axiomc2 --exclude-requires
axiom0-internal -j 2` in the snapshot: **exit 1**, axtest TOTAL 248 PASS 221 FAIL 1 SKIP 26,
archcheck clean, smoke-check OK, memgate PASS. The one failure is new, outside the baseline:

```
FAILED run/mem_report/mem_report.test
    FAIL: arenas decreased at lex: 7858 < 13029
```

Reproduced directly: the test passes with the pre-change compiler (TOTAL 1 PASS 1) and fails
with the new one (TOTAL 1 FAIL 1). `tests/run/mem_report/check_mem_report.py:93` (`check_monotone`)
asserts stage arena totals never decrease; releasing `ctx.proj.arena` at the first boundary past
the source stage makes the `lex` sample smaller than the `source` sample, so the invariant the
test encodes is now false by design. Acceptance requires "the task gate passes", so this is a
FAIL until the invariant is updated to admit the documented release drop (e.g. monotone except
the proj release between `source` and `lex`, with `proj == 0` afterwards) — or the release is
moved so the samples stay monotone. `tests/run/mem_report` is outside this task's `paths:`;
the architect needs to extend paths (or file the test update) for the fix round. Everything
below passes; this is the only finding.

### Acceptance evidence (self-measured)

- b2 before/after, same snapshot tree, `build -O1 --mem-report examples/json_fmt/main.ax`:
  arenas 13742604 -> **11459935** (proj 2283704 -> 0 from stage `lex` on), heap_peak
  25731916 -> **19247614**, ws_peak 25.8 -> 23.3 MB. Output byte-identical
  (sha256 1db13f46... both). 11459935 is 16.0 % under the pre-raise 13644037 and 18.0 % under
  the temporary 13979856 (acceptance: at most 13644037, at least 3 % headroom).
- Baseline diff: Linux section only lowered (b1 140439->134790, b2 13742688->11460025 /
  heap 25731916->19247614, b3/b4 lowered); shared b2 arenas 13979856 -> **13644037**, the
  pre-raise number in the task and ADR-0064; `caps.json` untouched, no number raised anywhere.
- Seams still needing proj strings: `--dep-file` lists and hashes `std/fs/fs.ax`, output
  byte-identical; `--low-memory` byte-identical; `AXIOM_DEBUG_POISON_ARENA=1` byte-identical;
  `inspect --emit=hir` exit 0. Late diagnostic probe (`use std.fs` + type error in user code):
  stderr identical old vs new compiler, exit 1 both, std warning location intact.
- New impl test `perf/memory/std_index_release` PASS (unused ~400 KB module bound, root-path
  independence, dep file, poison). Mutation: `UNUSED_BOUND 8192 -> -1` in the snapshot makes
  it FAIL; restored byte-identical.
- QA-added test `perf/memory/std_index_release_qa` PASS: `--low-memory` + `--dep-file` +
  poison combined byte-identical to plain build, every dep hash verified against sha256 on
  disk, late diagnostic intact under poison.
- Smoke TOTAL 61 PASS 56 FAIL 0 SKIP 5; archcheck 296 files 0 violations; harness_check OK;
  memgate PASS inside the gate (b2 10.93 MiB arenas, +0.0 % vs lowered baseline).

VERDICT: FAIL round=0

## Round 1

Fix round updated only `tests/run/mem_report/check_mem_report.py` (paths extended by architect
unblock); no compiler code changed. Gate re-run in snapshot `build-snap-T799b`, compiler
`build/axiomc2` sha256 13c20111:

- Full taskgate `python3 tools/taskgate.py --task T799b --compiler build/axiomc2
  --exclude-requires axiom0-internal -j 2`: **exit 0**, axtest TOTAL 249 PASS 223 FAIL 0
  SKIP 26, BASELINE OK, archcheck clean (296 files, 0 violations), smoke-check OK,
  **memgate PASS** (b2_json_fmt_O1 arenas 10.93 MiB +0.0 % vs lowered baseline, rss 23.3 MB).
  `run/mem_report/mem_report.test` PASS in the gate and again uncached
  (`axtest.py --no-cache run/mem_report`: TOTAL 4 PASS 3 FAIL 0 SKIP 1).
- New invariant has teeth, synthetic rows fed to `check_monotone` directly: legitimate release
  (source 13492 proj=5992 → lex 7768 proj=0 → parse 9000) accepted; proj surviving past source
  rejected ("proj=5992, the project arena must be released after the source stage"); decrease at
  a later stage rejected ("non-proj arenas decreased at parse: 7000 < 7768"); source→lex drop
  beyond proj bytes rejected ("non-proj arenas decreased at lex: 7000 < 7500"); proj=0 already
  at source rejected.
- Smoke TOTAL 60 PASS 55 FAIL 0 SKIP 5; harness_check OK; `taskctl.py changes T799b` exit 0,
  no REFUSED, stages exactly the 10 files of the change set.
- Round-0 acceptance evidence stands unchanged (b2 arenas 11459935, baseline only lowered,
  output byte-identical, seams intact); the sole round-0 finding is closed.

## Files changed
- tests/perf/memory/std_index_release_qa/check_std_index_release_qa.py
- tests/perf/memory/std_index_release_qa/std_index_release_qa.test

VERDICT: PASS round=1
