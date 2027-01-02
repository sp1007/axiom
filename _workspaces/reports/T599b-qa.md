# T599b QA (round 1)

Gate in snapshot `build-snap-T599b` (Linux, `-j 2`): `taskgate.py --task
T599b` exit 0 (planned 1730 ids; axtest TOTAL 3891 PASS 2933 FAIL 1 SKIP 957,
the one failure `encode/naked_body/naked_body.test` within baseline,
BASELINE OK, WEAK-NATIVE 0 in the task's own tests, cache mismatch none);
memgate PASS 5 workloads (inside taskgate); targeted
`ui/str_index run/str_bytes std/text_chars --no-cache` 8/8 PASS,
WEAK-NATIVE 0; smoke 55 PASS / 0 FAIL / 5 skip windows-only; archcheck 534
files, 0 violations; `axiom0_parse_check --root build-snap-T599b` OK;
`taskctl changes T599b` exit 0, exactly the listed files.

Adversarial: own program coercing empty literal, field, `if` expression and
return-from-`view<Str>` to `view<[u8]>` prints 328 in both interp and native;
indexing a `Str` returned by a call is refused `AX_TYPE_CANNOT_INDEX` with
the `view<[u8]>` help. Mutation: expected stdout `1004` -> `1005` in
`run/str_bytes` FAILs 3/3 modes; restored byte-identical (sha256
`7b6d709e...`) and passes 3/3 again.

Not verified: Windows leg, `axiom0 build` on the bundle (CI decides);
FIXED-POINT taken from impl report.

VERDICT: PASS round=1
