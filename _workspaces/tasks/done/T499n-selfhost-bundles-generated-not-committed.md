---
id: T499n
title: E12.6 — Selfhost bundles become build products (generated on demand, stamped, no longer committed)
phase: P12-numeric-floating-point-simd
owner: axiom-qa
reviewer: axiom-architect
model: opus
gate_model: opus
depends: [T499f]
priority: 147
status: done
attempts: 1
paths: [tools/gen_selfhost_bundles.py, tools/tests/test_gen_selfhost_bundles.py, tests/selfhost/goldens]
locks: [.gitignore, tools/axtest.py, tools/build_axiomc.py, tests/selfhost/generated-files.txt, .claude/skills/axiom-tasks/scripts/taskctl.py, .claude/skills/axiom-tasks/scripts/bundles.py, .claude/skills/axiom-tasks/scripts/selftest.py, .claude/skills/axiom-tasks/scripts/harness_check.py, .claude/skills/axiom-tasks/SKILL.md, .claude/skills/axiom-testing/SKILL.md, .claude/skills/axiom-compiler/SKILL.md, .claude/agents/axiom-qa.md, .github/workflows/ci.yml, .github/workflows/release.yml, CLAUDE.md, README.md, tests/selfhost/bundle_common.py, tests/selfhost/bundle_common_selftest.py, tests/selfhost/bundle_common_selftest_qa.py, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py, tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py, tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py]
spec: [spec/decisions/ADR-0054-external-review-remediation.md, spec/ROADMAP.md]
covers: []
timeout_min: 300
started: 2026-12-04 20:12:48
finished: 2026-12-04 21:56:57
---
# T499n — Stop committing generated selfhost bundles (ADR-0054 D2)

## Goal
The 167 generated selfhost bundles (`tests/selfhost/generated-files.txt`, ~121 MB working tree, largest 9.8 MB) are no
longer tracked. They are regenerated from the committed sources whenever stale, so every gate, full run and CI run tests
the bundles of exactly the sources it has — and a compiler change no longer commits thousands of generated lines.

## Scope
1. `tools/gen_selfhost_bundles.py` — the one entry point: runs every `tests/selfhost/**/gen_*.py` (parallel `-j 3`,
   as `bundles.py` does today), writes `tests/selfhost/.bundles.stamp` = sha256 over the generator scripts, their
   shared helpers and every input file they read (module closures of `compiler/**`, `std/**`); skips when the stamp
   matches; `--force`, `--check` (regenerate into a temp dir and compare), `--clean` (delete every generated file).
   Generators must never read their own previous output (2026-11-29 empty-bundle incident): run from a clean state and
   fail on an empty bundle.
2. `tools/axtest.py` calls it (stamp check is cheap) before selecting any `tests/selfhost` id; `tools/build_axiomc.py`
   calls it if it reads a bundle; `.github/workflows/ci.yml` and `release.yml` run it explicitly before tests.
3. Harness: `bundles.py` delegates to the tool; `taskctl snapshot` regenerates in the snapshot as today; `taskctl
   accept` no longer stages bundles or retired bundles and the bundle REGATE (exit 5) path is removed (nothing to
   mismatch); `harness_check.py` checks that no generated file is tracked (`git ls-files` ∩ manifest = ∅) and that the
   ignore rule exists; `selftest.py` updated (bundle cases rewritten, new case: accept with a compiler change stages no
   bundle). Docs: axiom-tasks, axiom-testing, axiom-compiler SKILL.md and `.claude/agents/axiom-qa.md` describe the new
   regime; CLAUDE.md history gets one row.
4. Untrack: `.gitignore` lists the generated files (generated block from the manifest, or per-directory patterns that
   match exactly the manifest — prove no hand-written test is ignored), then remove every manifest entry from the index (index-only; mechanism below).
   The manifest `generated-files.txt` stays tracked. No history rewrite, no force-push (owner decision 2026-12-03).
   **Mechanism** (engineers never commit, and `taskctl accept` filters generated files out of the change set, so the
   harness must do the removal): extend the accept bundle step in `taskctl.py`/`bundles.py` so that every manifest entry
   that is tracked at HEAD and now matched by the ignore rule is staged as an index-only removal
   (`git update-index --force-remove <p>`, the same index operation as today's `retired` path, but the working-tree file
   is kept). This task's own `taskctl accept` thus stages all 167 removals in its single commit; later accepts find
   none. New `selftest.py` case: a scratch repo with tracked generated files + the new ignore rule → accept stages their
   removal, leaves the files on disk, and a second accept stages nothing.
5. README "Building from Source"/"Testing": one line that the first test run generates the selfhost bundles (~70 s).

## Acceptance
- Pre-condition proof, recorded in the report: `--clean` then regeneration reproduces the currently committed set
  byte-identically (sha256 list before/after).
- After this task's accept commit, `git ls-files` contains no manifest entry and `git status` is clean after a full
  regeneration (the gate checks the dry run: `taskctl accept` on the change set lists the 167 index-only removals).
- A gate in a fresh snapshot runs `selfhost/*` smoke ids without a manual step; editing one `compiler/**` file makes the
  stamp stale and the next axtest run regenerates; an unchanged tree regenerates nothing (timing in report).
- `selftest.py`, `harness_check.py`, `taskctl.py validate` pass; `taskctl accept` dry-run on a scratch change set stages
  no bundle.
- Tier-1 full run (`fullrun.py`) passes with the same failing set as `_workspaces/baseline-failures.txt`.

## Out of scope
Shrinking or restructuring the bundles' contents; rewriting git history; `.claude/settings.json`.

## Notes
- Medium-risk harness change: the commit switches the regime atomically; tasks in `doing` at that moment keep working
  because snapshots always regenerate. Run it when no other task is in QA if possible (priority 147 puts it early).
- Revisit (ADR-0054): if regeneration slows gates noticeably, fall back to committed but shrunk bundles.

## Log
- 2026-12-04 20:12:48 started (attempt 1) t499n-impl
- 2026-12-04 20:18 coordinator: impl round 0 found 5 generators (backend, driver, interp_opt, obj_link_driver, own_mir_verify) read cached axiom0 goldens from their own previous bundle output (bundle_common.extract_blobs_from_member/extract_blobs_from_bundle). Scope widened: extract those goldens once into committed hand-written fixtures under tests/selfhost/goldens/ (tracked, NOT in generated-files.txt), and switch the 5 generators + bundle_common to read the fixtures; generators then never read their own output.
- 2026-12-04 21:56:57 accepted by QA -> done
