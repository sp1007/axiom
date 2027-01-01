# T558o QA round 1

Snapshot `build-snap-T558o`, Linux, `python3 -j 2`. Snapshot includes T564 WIP in
`compiler/traits/{solver,mono}.ax` and `compiler/mir/lower/mono.ax` (plus T564 hunks in
`compiler/mir/lower/control.ax`); those are not T558o work and accept must split hunks —
noted, not counted against this task. No impl files modified; no commit/push.

## Gate

- taskgate (`tools/taskgate.py --task T558o --changed @<report file list> -j 2`):
  exit 0. axtest `TOTAL 1545 PASS 1409 FAIL 0 SKIP 136`, baseline OK, WEAK-NATIVE 0 in
  own/changed tests (30 elsewhere in run), archcheck clean, smoke-check OK.
- memgate (inside taskgate): PASS, 5/5 workloads, milestone M2.
- Targeted `closure_refill closure_capture --no-cache`: `TOTAL 440 PASS 400 FAIL 0
  SKIP 40`, WEAK-NATIVE 0. The 40 skips are windows-only native unwind legs — skipped
  on Linux, not PASS; Windows CI decides those.
- `conformance/p15`: `TOTAL 194 PASS 178 FAIL 0 SKIP 16`.
- `--smoke`: `TOTAL 58 PASS 53 FAIL 0 SKIP 5`.
- archcheck: 525 files, 0 violations. `axiom0_parse_check --root .`: `AXIOM0-PARSE OK`.
- harness_check: 3 pre-existing problems (T559y/T559z no Acceptance section,
  core.hooksPath `/dev/null`), none from T558o.

## Adversarial probes (interp, `--panic unwind`, snapshot compiler)

- Several captures + `FnMut` generic bound, panic on the second capture's `step` in the
  second call: stdout `d1 d19 d2 d20 d3 `, exit 101 — refilled `a=3` dropped once by
  owner, moved `b=20` dropped once, no double drop. Under `--panic abort` same program:
  `d1 d19 d2 `, exit 101 (no cleanup, as expected).
- Owner refill/re-read after the closure moved into `scope`/`spawn` is refused
  statically (`AX_MOVE_USE_AFTER_MOVE`), so no stale-flag path there.
- Existing suite covers panic first/second call, caught scoped, member, several,
  nested, gen, async, struct/FnMut, let-old, overflow, drop-refill, and the
  no-refill-on-some-path refusal (`unwind_no_refill_err.ax`).

## Mutation

Expected stdout of `unwind_panic_first.ax` mutated `d2 ` -> `d2 d2 `: axtest FAIL
(exit 1). Restored byte-identical (sha256
`86819c9ad3799062d09d0e7da9dc2f3762e04bc86e5b345e218bc1906472d0ec` before/after) and
green again (PASS 1, SKIP 2 windows-only).

## Not verified

- Windows native/native-O1 unwind legs (40 skips) — no Windows host here.
- Accept-time hunk split vs T564 WIP in shared files (architect).

VERDICT: PASS round=1
