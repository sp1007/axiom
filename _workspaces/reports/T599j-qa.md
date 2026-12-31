# T599j QA — round 0

Gate in snapshot `build-snap-T599j` (branch `muse`, Linux, python3, `-j 2`).
Main gate already green before this continuation: taskgate TOTAL 668,
PASS 573, FAIL 0 (per parent handoff).

## Continuation checks

- Smoke: TOTAL 60, PASS 55, FAIL 0, SKIP 5 (windows-only, not counted
  as PASS), WEAK-NATIVE 0.
- `taskctl changes T599j`: exit 0, exactly the 7 files in the report.
- `harness_check.py`: only pre-existing problems (T559y/T559z missing
  Acceptance, `core.hooksPath=/dev/null` environment).

## Adversarial (own programs, snapshot compiler)

- Growing +2 (`type Tail = Cons<Cons<Cons<T>>>`): `check` ends with
  `AX_TYPE_INSTANTIATION_DEPTH` at the recursive call, no hang.
- Growing through argument offset (`type Tail = T`,
  `count<Cons<Cons<L.Tail>>>()`): same diagnostic, exit 1.
- Shrinking 5 levels (`type Tail = T`, `Cons`×5): runs, prints 5.
- Same-size (`type Tail = Cons<T>`): `check` passes (no false refusal).
- Growing impl unreachable from root (`count<Nil>()` beside growing
  `Cons` impl): runs, prints 0 — no spurious edge.
- 200 nested generic arguments in one call: parses and runs, prints 42
  (acceptance asks 100; report's test covers 100).

## Mutation

- `nested_generic_100.ax` expectation `stdout: 42` → `43`: targeted run
  FAIL 3/3 modes. Restored byte-identical (`cmp` clean), targeted
  `nested_generic_100 assoc_growing_err assoc_type_recursion_ok` PASS
  7/7, WEAK-NATIVE 0.

## Not verified

- Windows leg of `out_of_memory` (job-object code; CI decides).
- Native Windows, STAGE0-GUARD.
- Projection on a non-parameter base (`Cons<L>.Tail`) growth relies on
  the monomorphisation depth backstop (stated in report).

VERDICT: PASS round=0
