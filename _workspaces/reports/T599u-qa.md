# T599u QA

## Round 0

Gate in snapshot `build-snap-T599u` (Linux, `python3 -j 2`):

- `taskctl.py changes T599u`: exit 0, exactly the 8 files listed in the
  report (4 compiler, 3 tests, report); no REFUSED lines.
- `axiom0_parse_check.py --root build-snap-T599u`: OK.
- `tools/archcheck.py`: 534 files scanned, 0 violations.
- `harness_check.py`: 3 pre-existing problems (T559y/T559z no Acceptance
  section, core.hooksPath `/dev/null`), none from this task.
- Targeted `obvious_flow --no-cache`: TOTAL 36 PASS 36 FAIL 0 SKIP 0,
  WEAK-NATIVE 0.
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5 windows-only (not PASS),
  WEAK-NATIVE 0.
- Taskgate (includes memgate): exit 0, axtest TOTAL 1042 PASS 942
  FAIL 0 SKIP 100, BASELINE OK, no failing ids, archcheck clean,
  smoke-check OK, WEAK-NATIVE 0 in the task's own/changed tests.
- Memgate (corpus small, milestone M2): PASS, 5 workloads
  (b1_hello_O0/O1, b2_json_fmt_O1, b3_intrinsic_ops_O1,
  b4_gen_large_O1), all within caps.

Acceptance checked concretely: `print_int_untyped.ax` covers
`let r = 1; print_int(r)`, `r + 1`, `-(-q)`, later uses fixing the type
to `u8`/`i64`/`usize`, a field and a loop counter, exact stdout in
interp + native; `print_int_wrong_type.ax` refuses `print_int("x")` and
`print_int(1.5)` with `AX_TYPE_MISMATCH` and help text;
`empty_pattern.ax` covers `let W { .. } = w` then use, move, field,
closure capture, view and `match`, exact stdout including drop order
(drops once with the owner).

Adversarial probing (own program, snapshot compiler, interp and native
-O1 identical): untyped `r` printed then fixed to `i16` by a later use;
empty pattern applied twice and in `match` on the same droppable `w` —
output `42 42 5 e 5 m ` then `d9` once at scope end, exit 0 both modes.
Negative: `print_int(r + 1.5)` refused `AX_TYPE_MISMATCH` with help
"print_int takes an integer; write print_int(x as i64), or
print(\"...\") for text".

Mutation: expected stdout of `print_int_untyped.ax` mutated `1` -> `9`
in the snapshot only: FAIL 3/3 (all modes); restored byte-identical,
PASS 3/3 again.

Not verified: Windows leg and `axiom0 build` on the bundle (CI decides);
native unwind is windows-only (SKIP is not PASS).

## Files changed
- _workspaces/reports/T599u-qa.md

VERDICT: PASS round=0
