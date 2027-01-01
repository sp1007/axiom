# T563d QA — round 0

Gate in snapshot `build-snap-T563d` (Linux, `python3 -j 2`):

- taskgate exit 1: TOTAL 1201, PASS 1098, FAIL 3, SKIP 100. The only
  failures are `run/generators/gen_array_pattern_move.ax` in
  interp/native/native-O1 (drop order `123` vs expected `231`), outside
  the baseline. The test file is unchanged by this task, and the snapshot
  carries other tasks' WIP (`compiler/mir/builder.ax`, T599r sharing
  `compiler/mir/lower/control.ax` and `compiler/own/unsafe.ax`); the impl
  report shows the same `123` order with the cached HEAD-base compiler,
  so this is pre-existing, not a T563d regression.
- memgate PASS (5 workloads, milestone M2), inside taskgate.
- Targeted `run/generators ui/generators --no-cache`: TOTAL 76, PASS 69,
  FAIL 3 (the same pre-existing test), SKIP 4 windows-only,
  WEAK-NATIVE 0. The new `gen_yield_last_line` (for/while/loop/if-else/
  match arm/plain block, droppable local, exact stdout incl. drops=13)
  and `gen_diag_text` (exact message text for closure/view/struct-holding-
  closure/TLS view/yielded view/use-after-move, non-empty text for every
  generator-checker code) pass.
- Smoke `--no-cache`: TOTAL 58, PASS 53, FAIL 0, SKIP 5 windows-only.
- `conformance/p15 --no-cache`: TOTAL 194, PASS 178, FAIL 0, SKIP 16
  windows-only, WEAK-NATIVE 0.
- archcheck: 534 files, 0 violations. `axiom0_parse_check --root .`: OK.
- harness: 3 pre-existing problems (T559y/T559z acceptance section,
  hooksPath `/dev/null`).
- `taskctl changes T563d` refuses only because of other tasks' WIP under
  this task's paths and T599r sharing two files; accept must stage only
  this task's hunks.

Adversarial (own programs, snapshot compiler):

- Nested `yield` as last line (for > if > match arm / while, else arm):
  prints `7 10 102 119`, exit 0 — hand-computed model matches.
- Closure copied to a second binding `d` and held across `yield`:
  refused `AX_GEN_SELF_BORROW_ACROSS_YIELD` naming `d`, the borrowed
  local `total`, and the remedy.

Mutation: expected `drops=13` → `drops=14` in `gen_yield_last_line.ax`
gives FAIL 3/3; restored byte-identical (sha256 unchanged), green again
3/3.

Not verified: Windows leg and `axiom0 build` on the Windows bundle (CI
decides); windows-only skips are not PASS.

VERDICT: PASS round=0
