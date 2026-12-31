# T655w QA round 3

Snapshot `build-snap-T655w`, branch `muse`, Linux, `-j 2`.

- Full taskgate exit 0: TOTAL 548, PASS 434, FAIL 0, SKIP 114
  (windows-only/axiom0-internal, not PASS), BASELINE OK,
  WEAK-NATIVE 0; memgate PASS 5 workloads; archcheck 519 files
  clean; smoke-check OK.
- Targeted `--no-cache` `verify_mc`, `session_verify_mc`,
  `qa_encode_instructions_and_edges`, `qa_isel_all`: TOTAL 8,
  PASS 4, FAIL 0, SKIP 4 windows-only, WEAK-NATIVE 0.
- Smoke: TOTAL 59, PASS 54, FAIL 0, SKIP 5 windows-only.
- `axiom0_parse_check` OK. `taskctl changes T655w` exit 0.
  Harness: only the 3 pre-existing problems (T559y/T559z no
  Acceptance, hooksPath environment).
- Frame 4096 adversarial: golden checks 52-byte prologue with
  probe loop (`mov rax, 4096`) at exactly 4096 and 4097, 22 bytes
  without probe below threshold; session probe refuses naked
  large frame (`VERIFY_ERR_STACK_PROBE`) and XMM6 without save
  (`VERIFY_ERR_CALLEE_SAVED`) through the real session path.
- Mutation: frame-4096 golden 52 -> 51 in the snapshot bundle
  FAILs `qa_encode_instructions_and_edges`; restored
  byte-identical and green again.
- Not verified: Windows leg; `mverify <= 0.5s` on a quiet
  machine (impl report states unproven under VM load; ratio
  improved 0.207 -> 0.138). Self-build output differs from
  pre-task only by the SPEC-81 `>= 4096` probe loop, fixed point
  per impl report.

VERDICT: PASS round=3
