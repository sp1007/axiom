---
id: T680a
title: E16.7 — Public CI qemu-user jobs for aarch64-linux and riscv64-linux (REQ-OWNER-010)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T066a, T664, T680]
priority: 124
status: todo
attempts: 0
paths: [tests/ci-hosted-qemu.list]
locks: [.github/workflows/ci.yml, tools/ci_hosted.py]
spec: [spec/decisions/ADR-0054-external-review-remediation.md, spec/ROADMAP.md]
covers: [REQ-OWNER-010]
---
# T680a — qemu-user hosted CI jobs (ADR-0054 D1 item 8, REQ-OWNER-010)

## Goal
The aarch64-linux and riscv64-linux conformance programs (T664, T680) also run in public CI under qemu-user, the same
way they run locally (REQ-OWNER-010).

## Scope
1. Jobs `linux-aarch64-qemu` and `linux-riscv64-qemu` on `ubuntu-latest` (`apt-get install qemu-user-static`),
   `needs:` the Windows job, running the cross-built programs of `tests/ci-hosted-qemu.list` (per target sections).
2. `tools/ci_hosted.py` runner hook for `qemu-<arch>`; same exclusion rules, `--check`.
3. Budget: each job ≤ 25 min, `timeout-minutes: 45`.

## Acceptance
- `tools/ci_hosted.py --check` passes; local dry run under WSL with qemu-user passes; first hosted run URL in Log.

## Out of scope
Full-system QEMU, freestanding images, other architectures.

## Log
- 2026-12-08 17:02:27 covers += REQ-OWNER-010 (metadata only)
