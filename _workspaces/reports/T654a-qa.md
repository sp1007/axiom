# T654a QA round 0 — FAIL

Gate in snapshot `build-snap-T654a` (branch `muse`, Linux, python3, `-j 2`):
`taskgate.py --task T654a --compiler build/axiomc2 --build-dir build
--exclude-requires axiom0-internal` exit 0 — axtest TOTAL 146 PASS 124
FAIL 0 SKIP 22 (windows-only, not counted as PASS), BASELINE OK,
WEAK-NATIVE 0 in the task's own/changed tests, archcheck 519 files
clean, smoke draw included, memgate PASS (5 workloads, milestone M2).
Fixed-point: `axiomc2 == axiomc3 == axiomc2_O1 == axiomc3_O1` sha256
`bcad73c0…`, matching the report. `axiom0_parse_check.py --root
build-snap-T654a` OK. `taskctl changes T654a` exit 0, exactly the
report's Files changed. `harness_check` only the pre-existing
environment problem `core.hooksPath=/dev/null`.

Clang oracle re-derived independently (clang 23.1.8, the five stored
commands): spot-checked c1/c2/c3/c3o/c5/c5s on aarch64, riscv64 and
windows-msvc — the stored values match clang output (S8 in x7, S16
stacked with the next long at stack 16, RISC-V split a7 + stack 0,
Win64 vector by reference in rcx / pointer at stack 32).

## Finding (row 3 incomplete): RISC-V mixed float/int struct <= 8 bytes

Clang `-target riscv64-linux-gnu` for `struct { float f; int i; }` and
`struct { int i; float f; }` followed by a `long`: float in fa0, int
in a0, next long in a1 (both orders). Under the impl's own encoding
(class0/class1 = first/second member), `call_conv_classify` gives:

- `{float,int}` = aggregate(8, SSE, INTEGER): LOC_REG in fa0 only —
  the int member has no location, and the next long takes a0.
- `{int,float}` = aggregate(8, INTEGER, SSE): LOC_REG in a0 only —
  the float member has no location.

QA checks added to `tests/run/target_desc/target_desc_probe.ax.in`
(`qa-riscv-fi-pair`, `qa-riscv-fi-next`, `qa-riscv-if-pair`,
`qa-riscv-if-next`); run in the snapshot they FAIL
(`FAIL qa-riscv-fi-pair`, `FAIL qa-riscv-fi-next`,
`FAIL qa-riscv-if-pair`; oracle exit 1). The fix should give a
LOC_PAIR (FPR+GPR in member order) when both registers are free, with
the integer-bits fallback when they are not, mirroring the 16-byte
mixed case. Row 3 of the task ("Structs with float members use
FPRs") covers this class; the report's claim is incomplete without it.

Mutation check: flipping the `aapcs-agg-x7` expectation to
`gpr_args[6]` in the snapshot probe makes the oracle FAIL
(`FAIL aapcs-agg-x7`, exit 1); restored byte-identical
(sha256 `6501a57f…`).

Not verified: native Windows/macOS/RISC-V execution (clang output
only, as in the report); CI. The QA checks above are the only change
QA made, inside the task paths.

VERDICT: FAIL round=0

## Round 1

Gate in snapshot `build-snap-T654a` (branch `muse`, Linux, `-j 2`):
`taskgate.py --task T654a` exit 0 — axtest TOTAL 146 PASS 124 FAIL 0
SKIP 22 (windows-only, not PASS), BASELINE OK, failing ids none,
archcheck 519 files 0 violations, memgate PASS (5 workloads),
WEAK-NATIVE 0 in the task's own/changed tests (1 elsewhere in the
smoke draw). `axiom0_parse_check.py` OK. `taskctl changes T654a`
exit 0, exactly the report's Files changed plus this QA file.
`harness_check.py`: only the pre-existing environment problem
`core.hooksPath=/dev/null`.

Round-0 finding rechecked: RISC-V `{float,int}` classifies LOC_PAIR
FPR+GPR and `{int,float}` LOC_PAIR GPR+FPR in member order
(`qa-riscv-fi/if-pair`, next argument in the following GPR), and with
no FPR free falls back to integer bits in a GPR
(`riscv-fi-no-fpr-gpr/next`) — all green inside
`run/target_desc/target_desc.test`.

Mutation: flipping the `qa-riscv-fi-pair` expectation
(`gpr_args[0]` → `gpr_args[1]`) in the snapshot probe made
`run/target_desc` FAIL (`FAIL qa-riscv-fi-pair`, exit 1); restored
byte-identical (`cmp` clean) and the test passed again
(TOTAL 1 PASS 1 FAIL 0, WEAK-NATIVE 0).

Not verified: native Windows/macOS/RISC-V execution (stored clang
output only, as in the report); CI.

VERDICT: PASS round=1
