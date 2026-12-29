# T799i QA (round 0)

Snapshot `build-snap-T799i`, Linux, python3, `-j 2`. Diff reviewed: only
`compiler/lir/builder.ax` (+33) and `compiler/mir/drop.ax` (+66/-14), both in paths.
No impl code edited by QA; no commit/push; `docs/` untouched.

## Gate evidence (self-measured)

- Full taskgate in snapshot: `TASKGATE T799i exit=0`; axtest
  `TOTAL 1081 PASS 956 FAIL 0 SKIP 125 XFAIL 0`; `BASELINE OK`, failing ids none
  (17 selfhost ids deferred to periodic full run by the gate itself).
- memgate PASS (5 workloads, linux-x86_64, arenas +0.0–0.8 % vs baseline).
- archcheck clean (511 files, 0 violations); smoke-check OK; harness_check
  `HARNESS OK` (one pre-existing WARN about optional guard hook).
- `taskctl changes T799i` exit 0, stages report + the two compiler files.

## Adversarial checks

- Drop epoch: program with three Drop types, a nested Wrap{inner: Drop}, a
  `@derive(Copy)` type interleaved, loop churn over scopes, a closure, and an
  `@target_feature("sse2")` function. Before/after compilers
  (`2057612a…` / `ce86ee7d…`) produce byte-identical binaries at `-O0` and `-O1`
  (`cmp` clean); run output identical and drop order correct
  (d2,d1,d0 per iteration, total-ok, d0, end, d2). No stale epoch state revived.
- LIR target-features lookup: same program's sse2 kernel compiles identically
  before/after; bundle output byte-identical (below), so cache probe vs old walk
  agree on the self-build. Name-only/no-cache path keeps the old walk (code read).
- Pointer bindings (axiom0 lesson): every new pointer binding is pinned —
  `keys: *mut u32`, `vals: *mut usize`, `epochs: *mut u32` annotated;
  `c` from typed `lb_get_sym_cache`, `it_ptr`/`new_epochs` from explicit casts.
  No unpinned `let x = unsafe { (*e).field }` shape. STAGE0-GUARD itself not run
  on Linux; Windows CI remains the proof, as the report states.
- Mutation: swapped expected drop order in
  `tests/run/drop/qa_drop_nested_blocks.ax` in the snapshot →
  axtest `--no-cache` TOTAL 3 FAIL 3, exit 1; restored byte-identical
  (sha256 `2be83f78…`, `cmp` vs main tree clean).

## Performance re-measure (alternating, bundle `-O1`, 2 pairs)

| compiler | wall s | cpu s |
|---|---|---|
| before | 48.82 / 47.45 | 48.78 / 47.37 |
| after  | 44.10 / 43.90 | 43.95 / 43.83 |

Min wall 47.45 → 43.90 s (**−7.5 %**), min cpu −7.5 %; direction and rough
magnitude confirm the impl report (−8.5 % min / −9.1 % median over 3 pairs).
Bundle output byte-identical before/after (`cmp` clean).

## Finding (blocking)

Acceptance line "CPU time of a self-build at least 10 % lower than before the
task" is **not met** by either measurement set (impl −8.5/−9.1 %, QA −7.5 % min),
as the impl report itself states honestly. The `verify_mir_own` ≥3× line is
also not directly proven on this machine (cross-machine comparison only).
Everything functional is green; this FAIL is on the acceptance numbers, not on
correctness. Architect options: (a) extend paths to the report's draft 1
(`mb_ga_lookup`, `compiler/mir/lower/calls.ax`, 6.0 % self, est. +2.5–3 s,
which should clear 10 %) for a fix round, or (b) formally waive/amend the
acceptance line with rationale recorded, since the ~7 s items were sized on the
old 111 s profile and T799f shrank the denominator.

## Files changed

- _workspaces/reports/T799i-qa.md

VERDICT: FAIL round=0

# T799i QA (round 1)

Snapshot `build-snap-T799i` refreshed at HEAD `f1e20be0` + 3 changed files
(`compiler/lir/builder.ax`, `compiler/mir/drop.ax`, `compiler/mir/lower/calls.ax`),
all in the architect-extended paths. No impl code edited by QA (one snapshot test
expectation mutated and restored byte-identical, below); no commit/push; `docs/` untouched.

## Gate evidence (self-measured)

- Full taskgate in snapshot: `TASKGATE T799i exit=0`; axtest
  `TOTAL 1082 PASS 957 FAIL 0 SKIP 125 XFAIL 0`; `BASELINE OK`, failing ids none
  (17 selfhost ids deferred to the periodic full run by the gate itself).
- memgate PASS (5 workloads, linux-x86_64, arenas +0.0–0.8 % vs baseline).
- archcheck clean (511 files, 0 violations); smoke-check OK; explicit smoke run
  `TOTAL 56 PASS 51 FAIL 0 SKIP 5`; harness_check `HARNESS OK` (one pre-existing
  WARN about the optional guard hook).
- `taskctl changes T799i` exit 0, stages report + QA file + the three compiler files.
- Targeted `global_allocator --no-cache`: `TOTAL 14 PASS 14 FAIL 0` — the
  `mb_ga_lookup` cache key does not disturb the mono engine or other cache families.

## Cache key audit

Key 4 in the per-file `mb_item_cache` collides with nothing: the other families are
0 (list head), 7 (mono engine), member|1/2/3/7 and (symbol<<3)|5/6 and
(1<<62)|(symbol<<4)|7 — member pointers are aligned so `member|k` can never be 4,
and the shifted-symbol families end in 5/6/7. The cache is rebuilt when the item
list head changes, dropping the entry; items appended during MIR building are
mono/async instances, never a `@global_allocator` registration, so a cached answer
stays valid. Without an item cache the old scan runs. New pointer bindings are
annotated (`ic: *mut PtrItemMap`, `slot: *mut *const HirItem`,
`cached: *mut MbGlobalAlloc`) — no unpinned deref shape (axiom0 lesson);
STAGE0-GUARD itself still needs Windows CI, as the report states.

## Adversarial checks

- Program with a registered counting `@global_allocator`, a second unregistered
  `GlobalAlloc` impl (decoy that must never be called), and six generic heap-kind
  instantiations (Box+Vec per type, String growth) repeated 5 rounds, so mono
  appends items after the first cached lookup. Before/after compilers produce
  byte-identical binaries at `-O0` and `-O1` (`cmp` clean); both run
  `total=160 a=75 d=75 decoy=0`, exit 0. Cached lookup routes every heap call to
  the registered allocator and never to the decoy.
- Mutation: expected stdout `box: a=1` → `a=99` in
  `tests/run/global_allocator/counting_box_vec_string.ax` in the snapshot →
  axtest `--no-cache` TOTAL 3 FAIL 3, exit 1; restored byte-identical
  (sha256 `16454c7c…`, `cmp` vs main tree clean).

## Performance re-measure (alternating, HEAD bundle `-O1`, 2 pairs)

Before compiler reconstructed by compiling the HEAD bundle
(sha256 `945257f2…`, as in the report) with the after compiler; its output sha
`2057612a…` matches the report's before compiler.

| compiler | wall s | cpu s |
|---|---|---|
| before | 50.50 / 48.65 | 50.22 / 48.34 |
| after  | 43.28 / 42.22 | 42.79 / 42.01 |

Min cpu 48.34 → 42.01 s (**−13.1 %**), min wall −13.2 % — clears the ≥10 %
acceptance line that failed round 0, consistent with the impl report
(−14.7 % min / −14.9 % median over 3 pairs). Bundle output byte-identical
before/after in every run (sha256 `2057612a…`).
`--time-passes` single pair: `verify_own` 1.2121 → 0.9953 s, `mir_drop`
0.4100 → 0.1642 s, outputs `cmp` clean. The ≥3× `verify_mir_own` line vs
`b002fc69` remains a cross-machine comparison not directly provable here; the
clearing term this task owned is now O(1) epoch increment, and `mir_drop`
dropped ~60 % on this machine.

## Files changed

- _workspaces/reports/T799i-qa.md

VERDICT: PASS round=1
