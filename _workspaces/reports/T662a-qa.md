# T662a QA round 1

Gate in snapshot `build-snap-T662a` (Linux, `-j 2`, main-tree
`build/axiomc2` as compiler binary, as in the impl report):

- Targeted `mc/aarch64_isel` + `mc/isa_table`: PASS 2/2
  `--no-cache`, WEAK-NATIVE 0. The probe covers every RMW kind
  (add/sub/and/or/xor/swap/smax/umax/smin/umin) and CAS × all five
  orderings × with/without `+lse` against the AXS-A64-034/035 table,
  including operand transforms (negate/invert) and "no non-add query
  returns LDADD".
- Smoke: TOTAL 59, PASS 54, FAIL 0, SKIP 5 windows-only.
- Memgate (inside taskgate): PASS, 5 workloads, milestone M2.
- Archcheck: 525 files, 0 violations. `axiom0_parse_check
  --root build-snap-T662a`: OK. Harness: only the 3 pre-existing
  problems (T559y/T559z no Acceptance, hooksPath environment).
- `taskctl changes T662a`: exit 0, exactly the 5 files + report.
- Taskgate: TOTAL 234, PASS 196, FAIL 2, SKIP 36 — the 2 fails
  (`run/linux_c_abi/weak_common`, `ui/linux_c_abi/output_names`)
  are the stale-compiler artifact already seen in T658 QA: the
  compiler binary predates the snapshot and the T662a modules are
  not wired into the driver, so this change set cannot cause them.
  Gate not green in this environment; recorded, not hidden.

Adversarial (temporary probe additions in the snapshot, restored
byte-identical, sha256 `1c0fcc1e…`): RMW with kind NONE without
`+lse`, kind 11 with `+lse`, ordering 5 with `+lse`, ordering 255
without, and CAS carrying a kind with `+lse` all reject
(`A64_SEL_REJECT`) — no undecidable query passes silently or
guesses LDADD. PASS.

Mutation: expected SWP opcode changed to LDADD in the snapshot
probe → `mc/aarch64_isel` FAIL (rc=106, the kind/opcode check);
restored byte-identical → targeted 2/2 PASS again.

Not verified: Windows leg; A/L suffix encoding (T663); full
taskgate green (stale compiler binary, above).

VERDICT: PASS round=1
