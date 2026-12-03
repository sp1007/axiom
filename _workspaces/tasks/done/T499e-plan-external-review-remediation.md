---
id: T499e
title: Plan — remediation of the external review (public CI, repo weight, monolith files, module naming, showcase)
phase: P12-numeric-floating-point-simd
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: []
priority: 40
status: done
attempts: 1
paths: [spec/decisions, _workspaces/reports/T499e-plan.md]
locks: [spec/ROADMAP.md]
spec: [spec/ROADMAP.md]
covers: []
started: 2026-12-04 00:08:24
finished: 2026-12-04 01:10:42
---
# T499e — Plan the remediation of an external review

## Goal
On 2026-12-03 the owner forwarded an external review of the public repo (github.com/sp1007/axiom) and asked
for its weaknesses to be fixed. The orchestrator checked each claim against the repo; this task turns the
valid ones into concrete, executable board tasks (new task files in `_workspaces/tasks/todo/`, each with
owner, paths/locks, acceptance, depends) and records the decisions in an ADR. Planning only: no compiler code
changes here.

## Verified findings (orchestrator, 2026-12-03)
1. **No public CI.** There is no `.github/` directory. All evidence is local (`tools/ci.ps1`, `tools/ci.sh`,
   taskgate, full runs). Wanted: a GitHub Actions workflow on `windows-latest` that bootstraps axiom0 → axiomc
   (fixed point, Stage-2 byte-identical), runs a fast deterministic subset (smoke + archcheck + a few run
   groups; NOT the multi-hour full suite), uploads logs, and a README badge. Also a release workflow on tags that
   publishes the Windows x64 `axiomc.exe` + std as an archive. A Linux job can run the x86_64-linux tests once
   P16 ELF lands (natively on ubuntu runners), and qemu-user jobs for aarch64/riscv64 per REQ-OWNER-010.
   Decide which tests are reliable enough for a hosted runner (timeouts, the load-sensitive ids T493a/T548a).
2. **Repo weight.** `.git` is 233 MB. Done already: `docs/chats/` (74 MB) untracked and ignored (commit
   5b7e129b); history is NOT rewritten (no force-push without an explicit owner request). Remaining:
   - 167 generated selfhost bundles are committed (largest `tests/selfhost/backend/qa_backend_native.ax`
     9.8 MB; `tests/` 177 MB on disk). Evaluate generating them at test time (axtest / build step,
     cached) instead of committing them, keeping the gate guarantee that the tested bundle equals the
     committed sources (today enforced by `taskctl accept` + `bundles.py --check`). If kept, at least shrink the
     largest bundles.
   - `_workspaces/` is tracked (2033 files, reports 11 MB). Decide whether reports move to a separate branch
     / repo or stay (they are the audit trail of the harness). Document the README hint
     `git clone --filter=blob:none` for a light clone.
3. **Monolith files.** `compiler/types/typeck.ax` 23 999 lines, `compiler/mir/builder.ax` 17 592,
   `compiler/interp/interp.ax` 9 445, `compiler/driver/pipeline.ax` ~9.5k. Plan splits along existing seams
   (e.g. typeck: items/exprs/patterns/coercion/methods/numeric lattice; builder: places/rvalues/control flow/
   match lowering/drops) as sequential refactor tasks that keep the selfhost fixed point and bundles green;
   each split is behaviour-neutral (byte-identical MIR dumps / Stage-2 output) and lock-heavy, so schedule
   them where they block the fewest running tasks.
4. **Confusing module names.** `lex`/`lexer`, `parser`/`syntax`, `types`/`typeck`, `resolve`/`resolve_hir`,
   `traits`/`typeck_traits` are not duplicates: the second of each pair is a thin session/driver integration
   layer (100–500 lines, `session.ax` + re-exports). Decide: rename the session layers to a uniform scheme
   (e.g. `compiler/session/{lex,parse,typeck,resolve,traits}`) or keep names and add `compiler/README.md` with
   the module map and the "core vs session layer" rule. Cheapest acceptable outcome is the README + header
   comments; renames only if the bundle/import churn is justified.
5. **Showcase & benchmarks.** README lacks real sample programs and numbers. Owner decision (memory
   "cross-language perf later"): C/Rust benchmarks and backend optimisation come after the core tasks — keep
   that ordering, but plan a small set of real example programs (CLI tool, e.g. a grep/wc/json formatter;
   later an HTTP server once std.net exists) under `examples/` with run tests, and a README section that
   states honestly what exists today.
6. **License detection.** GitHub reports NOASSERTION because `LICENSE` is a modified Apache-2.0 (sections 3–4
   retitled "Mandatory Author Attribution …", appendix replaced by a copyright line with "All Rights
   Reserved"). This is the owner's legal choice: do NOT change `LICENSE`; only note in the report that an
   unmodified Apache-2.0 text (attribution kept in `NOTICE`, which Apache §4(d) already makes mandatory) would
   be detected as Apache-2.0, and leave the decision to the owner.
7. Not actionable by tasks: "how much does the author understand" — mitigate with per-module design notes and
   the existing debug tooling (MIR/LIR dumps, encoder cross-check with GNU as/objdump); mention in the plan.

## Acceptance
- [ ] ADR in `spec/decisions/` (`## Tóm tắt` in Vietnamese) with the decision for each finding 1–5.
- [ ] New task files on the board for every accepted item, with correct depends/locks/priorities;
  `taskctl.py validate`, `harness_check.py` and `reqcov.py --strict` pass.
- [ ] ROADMAP change log entry.
- [ ] `_workspaces/reports/T499e-plan.md` summarising findings → tasks (Vietnamese `## Tóm tắt`).
- [ ] Does not touch `docs/`, `LICENSE`, or `.claude/settings.json`; adding `.github/workflows/` itself is done by
  the CI task it creates, not here.

## Log
- 2026-12-04 00:08:24 started (attempt 1) 
- 2026-12-04 01:10:42 accepted by QA -> done
