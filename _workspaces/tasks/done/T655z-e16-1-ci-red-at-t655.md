---
id: T655z
title: E16.1 — CI red at T655 (ISA table / legalizer / Machine IR verifier) on muse
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T655]
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [compiler/backend/session.ax, compiler/backend/verify_mc, compiler/target/isa, compiler/target/desc, tests/mc/isa_table, tests/selfhost/backend, tests/selfhost/isel, tests/run/derive_bodies]
spec: [spec/SPEC-81-target-desc-isa-conformance.md]
covers: []
started: 2026-12-30 21:10:55
finished: 2026-12-30 22:00:25
---
# T655z — CI red at T655

CI on branch `muse`: last green 9ebd0ff2 (T699a, run 52835412010), first red
f8bd9288 (T655, run 52835770832). Failed steps (via `ci_status.py` in
`taskctl accept` output, 2026-12-31): Linux x86-64 "Hosted test subset and
architecture check", and Windows x64 "Bootstrap axiom0 -> Stage-1 -> Stage-2
-> Stage-3 (+ Linux cross compiler) and check the fixed point". Actions logs
are not readable from here (401/403).

Local evidence pointing at the cause: the T559d QA gate reproduced, with the
HEAD f8bd9288 compiler (no T559d change), `run/derive_bodies/member_kinds.ax`
[native, native-O1] failing with `AX_ICE_INTERNAL` mverify register class in
`lanes` — the pre-encoding Machine IR verifier T655 added
(`compiler/backend/verify_mc`, wired in `compiler/backend/session.ax`)
rejects (or crashes on) machine code the encoder used to accept, e.g. vector
lane instructions. That test is not in `_workspaces/baseline-failures.txt`.
The Windows bootstrap failure may be the same verifier firing while compiling
the compiler itself, or a second cause (stage-1 stub list, axiom0 inference);
reproduce before assuming.

Reproduce locally first: build HEAD in a clean snapshot, run
`run/derive_bodies/member_kinds.ax` native + native-O1, then the hosted
subset the way CI runs it (`.github/workflows/ci.yml`, `tools/ci_hosted*` if
present) to find every failing id. Fix the root cause in the verifier /
legalizer / ISA table — never weaken the verifier into accepting malformed
Machine IR, never remove tests, baselines or CI steps to get green. Add a
guard test so this class (valid code the verifier must accept, incl. lane /
vector ops) fails locally next time.

## Acceptance
- [ ] Failing CI steps reproduced locally (or root cause proven) and fixed without weakening tests or the verifier.
- [ ] `run/derive_bodies/member_kinds.ax` passes native and native-O1.
- [ ] Targeted + smoke + archcheck green; `axiom0_parse_check.py` OK on the snapshot.
- [ ] Guard test added for the failure class.
- [ ] Report `_workspaces/reports/T655z-report.md` with exact `## Files changed`.

## Log
- 2026-12-31 architect: opened from CI red at f8bd9288 (T655); T599f accept is blocked until this lands.
- 2026-12-30 21:10:55 started (attempt 1) T655z-impl
- 2026-12-30 22:00:25 accepted by QA -> done
