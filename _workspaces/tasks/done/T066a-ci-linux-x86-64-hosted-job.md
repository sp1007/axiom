---
id: T066a
title: E16.9 — Public CI on ubuntu-latest builds axiomc from the seed; Linux release archive
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T651i, T499f]
priority: 60
status: done
attempts: 1
paths: [tests/ci-hosted-linux.list, .github/workflows/ci.yml, .github/workflows/release.yml, tools/ci_hosted.py]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/decisions/ADR-0068-linux-host-first.md, spec/decisions/ADR-0054-external-review-remediation.md]
covers: [REQ-OWNER-015]
started: 2026-12-26 19:56:28
finished: 2026-12-26 20:27:04
---
# T066a — E16.9 — Public CI on ubuntu-latest builds axiomc from the seed; Linux release archive

## Goal
The public CI proves on a real Linux machine that a clone builds and passes its tests.

## Scope
1. A `linux-x86_64` job in `.github/workflows/ci.yml` on `ubuntu-latest`: checkout, `python3 tools/build_axiomc.py --stage 3` from the seed, fixed point, tests of `tests/ci-hosted-linux.list`. It does not need the Windows job.
2. A comparison job: the Linux compiler built on both hosts has the same hash.
3. `release.yml`: add `axiom-<tag>-linux-x64.tar.gz` (compiler, `std/`, LICENSE, NOTICE, README) with its checksum and a smoke test of the archive.
4. `tools/ci_hosted.py` handles both lists; same exclusion rules and `--check` as T499f. Budget: Linux job at most 60 minutes, `timeout-minutes: 90`.

## Acceptance
- [ ] `tools/ci_hosted.py --check` passes for both lists; the same steps pass in WSL; first hosted run URL in the Log (after the orchestrator pushes).
- [ ] Task gate passes; build warning-free; archcheck clean; report `_workspaces/reports/T066a-report.md` with exact `## Files changed`.

## Out of scope
- qemu jobs (T680a). Creating a tag or a release: owner or orchestrator.
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-23 rescoped (native build from the seed instead of cross-built programs; T066 dependency replaced by T651i) by architect (plan-linux-host-1223, ADR-0068)
- 2026-12-26 19:56:28 started (attempt 1) T066a-impl
- 2026-12-26 20:27:04 accepted by QA -> done
