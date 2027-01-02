# T599v QA round 1

Gate in snapshot `build-snap-T599v` (Linux, `python3`, `-j 2`): taskgate
`--task T599v` exit 0 (axtest TOTAL 567 PASS 449 FAIL 0 SKIP 118, BASELINE OK,
WEAK-NATIVE 0, archcheck clean inside taskgate, memgate PASS 5 workloads);
targeted `encode/naked_body run/never_call encode/encode_tables_current
--no-cache` 3/3 PASS, WEAK-NATIVE 0; smoke TOTAL 61 PASS 56 FAIL 0 SKIP 5
windows-only; archcheck 534 files, 0 violations;
`axiom0_parse_check --root build-snap-T599v` OK; harness 3 pre-existing
problems; `taskctl changes T599v` exit 0, exactly the listed files.

Adversarial: own program with a `-> never`-declared `abs` call inside the
taken branch of an `if` (normal branch returns 7 first): prints `7` then dies
with SIGILL (rc 132) at -O0, -O1 and -O2, never reaching the code after the
call. Mutation: expected stdout `NEVER-CALL ok` -> `NEVER-CALL mutated` in
`run/never_call` FAILs; restored byte-identical (sha256 `532f3664...`) and
passes again.

Not verified: Windows leg, `axiom0 build` on the bundle, STAGE0-GUARD (CI
decides); FIXED-POINT and axiomc size taken from impl report.

VERDICT: PASS round=1
