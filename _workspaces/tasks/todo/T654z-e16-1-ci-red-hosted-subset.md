---
id: T654z
title: E16.1 — CI red at T654 hosted subset both platforms
phase: P16
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T654]
priority: 0
ci_fix: true
status: todo
attempts: 0
paths: [compiler/target, compiler/abi, tests/run/target_desc, tests/selfhost, tests/windows-only.list, .gitignore]
spec: []
covers: []
---
# T654z — CI red at T654

CI run 52757312619 red Windows+Linux hosted subset/archcheck at 2ae0659d; last green f463642b. Archcheck and ci_hosted --check clean locally; a hosted test fails. Reproduce locally (ci_hosted subset), fix root cause, add guard.

## Acceptance
- [ ] Failing hosted test identified and fixed without weakening tests.
- [ ] Targeted + smoke + archcheck green; axiom0 parse check OK.
