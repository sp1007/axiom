---
id: T066a
title: E16.9 — Public CI job linux-x86_64 on ubuntu-latest (cross-built ELF tests run natively)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T066, T499f]
priority: 94
status: todo
attempts: 0
paths: [tests/ci-hosted-linux.list]
locks: [.github/workflows/ci.yml, tools/ci_hosted.py]
spec: [spec/decisions/ADR-0054-external-review-remediation.md, spec/ROADMAP.md]
covers: []
---
# T066a — Linux x86-64 hosted CI job (ADR-0054 D1 item 8)

## Goal
Once T066 delivers static ELF64 for x86_64-linux, the public CI also proves the Linux target on a real Linux machine.

## Scope
1. A `linux-x86_64` job in `.github/workflows/ci.yml`: the Windows job builds axiomc and cross-compiles the
   x86_64-linux test programs of a fixed list `tests/ci-hosted-linux.list` (uploaded as an artifact); the `ubuntu-latest`
   job (`needs:` the Windows job) downloads and runs them, comparing stdout/exit code with the expectations of the
   same tests (the WSL runner of T066 is the local twin — reuse its expectation format).
2. `tools/ci_hosted.py` gains `--target x86_64-linux --emit-only` / `--run-prebuilt` modes as needed; same exclusion
   rules and `--check` as T499f.
3. Budget: the Linux job ≤ 20 min, `timeout-minutes: 45`.

## Acceptance
- `tools/ci_hosted.py --check` passes for both lists; a local dry run under WSL Ubuntu passes; first hosted run URL in Log.

## Out of scope
Building axiomc on Linux (self-host on Linux is a later P16 item); qemu jobs (T680a).

## Log
