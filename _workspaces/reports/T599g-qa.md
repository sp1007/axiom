# T599g QA round 1

Gate in snapshot `build-snap-T599g` (Linux, `-j 2`):
- taskgate exit 0: TOTAL 1225 PASS 1121 FAIL 0 SKIP 104; memgate PASS 5 workloads; archcheck 534 files clean.
- Targeted `obvious_flow mir/intrinsics --no-cache`: TOTAL 27 PASS 27 FAIL 0 SKIP 0, WEAK-NATIVE 0. Golden `assert_panic.mir` re-bless verified (never-pruning unreachable edge).
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only.
- `axiom0_parse_check`: OK. Harness 3 pre-existing problems.
- `taskctl changes` refuses only `compiler/own/unsafe.ax` (other task WIP; accept `--allow-unlisted`, do not sweep).

Adversarial: deferred let via match + nested if/panic, partial move `let H { k, .. } = h` printed `7 9 d9 d10` exit 0 (rest drops once at scope end).

Mutation: expected stdout `1`->`99` in let_arms gave FAIL 3/3; restored byte-identical, PASS 3/3.

Not verified: Windows leg / `axiom0 build` bundle (CI decides).

VERDICT: PASS round=1
