# T499e — QA report

## Round 0

Gate type: spec/plan-only task (no compiler code changed; no build, no axtest run). Checked in the main tree and in
`build-snap-T499e/` (HEAD b22f7ef + the change set). The T501d changes visible in the main tree
(`compiler/interp/*.ax`, `tests/**/addr_native`) are not part of T499e: `taskctl.py changes T499e` lists only the
files below.

### Checks performed and evidence

1. **Change set** — `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499e`: 29 `stage` lines (ADR-0054,
   ROADMAP, plan + report, 12 new task files, 13 edited task files), no `REFUSED`. 21 `WARN ... outside the task's
   paths/locks` lines are for the new/edited board files (normal for an architect planning task; they are the
   deliverable). `git diff HEAD --name-only` ∩ `docs/ LICENSE .claude/settings.json .github/` = empty; `git status`
   shows nothing there either. PASS.
2. **ADR-0054** (`spec/decisions/ADR-0054-external-review-remediation.md`): has the Vietnamese `## Tóm tắt`; D1–D5 decide
   findings 1–5, D6 the licence. Owner constraints verified in the text: no history rewrite / force-push (D2),
   `LICENSE` untouched and no task (D6; plan report has the licence note), C/Rust benchmarks after core (D5), nothing under
   `docs/` or `.claude/settings.json` (Consequences). Snapshot copy identical to the main tree. PASS (see notes N1).
3. **New tasks** — 12 files present (T499f, T499g, T499h–T499m, T499n, T499o, T066a, T680a), all with goal / scope /
   acceptance / out of scope. Findings F1 and F2 below concern T499f and T499n; the rest is sound:
   - Priorities: `lower runs first` (axiom-tasks SKILL). Splits 183–188 vs every other todo P12/P13 task 149–182
     (checked by listing the board; only the gates T312/T313 are higher). T499f/g/n/o 145–148 sit just ahead of that
     band. T066a depends on T066+T499f, T680a on T066a+T664+T680 (all exist). Splits are chained
     T499h→i→j→k→l→m, T499h after T499g. They fill an idle slot only, so they cannot starve P12/P13 work; the only
     exposure is a split started in an idle moment holding the monolith lock for up to `timeout_min: 300` while a
     typeck-locking P12 task becomes eligible (bounded delay, accepted risk, see N3).
   - Split equivalence check is concrete: fixed point + `tools/refactor_equiv.py` (MIR dumps and native `.exe` bytes
     over `tests/run/**` and `tests/diff/**`; 1381 `.ax` inputs counted) plus the per-task gate; no diagnostic changes.
   - Lock rule: grep of every todo/doing task whose `paths:`/`locks:` name `typeck.ax`, `builder.ax`, `interp.ax` or
     `pipeline.ax`: all todo ones carry the matching new sub-directory (list below); only `doing/T501d` does not,
     which is expected (already running; the splits come much later).
   - T499n keeps the gate guarantee (bundles are regenerated from exactly the sources under test; stamp covers
     generators + inputs; `--clean` regeneration must reproduce the committed set byte-identically before untracking;
     generators must not read their own output) and avoids history rewrite (`git rm --cached` only). One gap, F2.
4. **13 edited task files** — `git diff HEAD -U0` of each: exactly one changed line per file, the `locks:` line, gaining
   only `compiler/types/check`, `compiler/mir/lower`, `compiler/interp/exec` and/or `compiler/driver/stages`
   (T454b, T454c, T464a, T478, T499d, T552 +check; T541 +lower; T1001, T534, T952, T963 +exec; T959 +stages; T513 all
   four). No other semantic change. PASS.
5. **ROADMAP** change-log row 2026-12-04 present, plus the E12.6 epic in P12 and the E16.9/E16.7 task lists. PASS.
   `_workspaces/reports/T499e-plan.md` has a Vietnamese `## Tóm tắt`; copy in snapshot identical. PASS.
6. **Validators in `build-snap-T499e/`**:
   - `taskctl.py validate` -> `OK (826 tasks)` (12 new files present in the snapshot board);
   - `harness_check.py` -> `HARNESS OK` (only the known optional guard-hook WARN);
   - `reqcov.py --strict` -> `gaps: 0`, `COVERAGE OK`;
   - `python tools/archcheck.py` -> `252 files scanned, 0 violations`.
7. **Cited sources spot-checked (>= 5)**: finding numbers vs repo — `typeck.ax` 23 999, `builder.ax` 17 592, `pipeline.ax`
   9 563, `interp.ax` 9 371 at HEAD (9 445 with T501d's uncommitted edits; ADR quotes the latter, immaterial);
   167 manifest entries in `tests/selfhost/generated-files.txt`; `tests/selfhost` 121 MB; `.git` 252 MB (ADR 251);
   `git ls-files _workspaces` 2 036; nine session-layer `mod.ax` files exist at the paths T499g locks; `tests/smoke.list`,
   `tools/build_axiomc.py`, `tools/bootstrap.py`, `tools/archcheck_rules.txt`, `tools/affected_map.txt` exist;
   `axtest.py` has `--list`, `--seed`, `--smoke --check`, `--timeout-scale`, `--no-cache`; `build_axiomc.py` has `--out`,
   `--force`, `--stage`; `tests/run/basic`, `run/str`, `ui/typeck`, `diff` exist.

### Findings

**F1 (T499f scope 1, ADR-0054 D1 step 2, plan report) — the bootstrap command does not check the fixed point it claims.**
`python tools/build_axiomc.py --out build-ci/build --force` builds only up to Stage-2: `build_axiomc.py` defaults to
`--stage 2` (line 232) and passes it to `bootstrap.py` (`max_stage = args.stage`, bootstrap.py:1598), which runs Stage-3
only when `max_stage >= 3` (bootstrap.py:1305/1328); with `--force` seeded mode (the other place `B == C` is checked,
bootstrap.py:1730) is off. Expected: the workflow command and T499f's "Local dry run of the same commands" acceptance
must verify Stage-2 == Stage-3; actual: as written no Stage-3 exists, so the "fails unless Stage-2 and Stage-3 are
byte-identical" step has nothing to compare. Fix: write the command as `... --force --stage 3` (bootstrap itself then
prints `FIXED-POINT (O1) OK: sha256(axiomc2) == sha256(axiomc3)` and fails on mismatch; the workflow just has to rely
on its exit code and upload that line) in ADR D1 step 2, T499f scope 1/Acceptance and the plan report. Repro:
`grep -n "default=2" tools/build_axiomc.py`; `sed -n 1300,1330p tools/bootstrap.py`.

**F2 (T499n scope 3/4) — no step says who removes the 167 bundles from the index.** Scope 3 says `taskctl accept` "no
longer stages bundles", scope 4 says "then `git rm --cached` of every manifest entry", but an engineer never commits;
accept stages only the change-set files plus the bundles/retired bundles that `bundles_for_commit` computes
(taskctl.py:1256-1346), and generated files are filtered out of the change set (taskctl.py:731-793). Nothing in the task
makes accept (or the engineer's own `git rm --cached` in the shared index) stage the 167 deletions in the T499n commit,
and the acceptance check "`git ls-files` contains no manifest entry" cannot be met by the harness as described.
Expected: an explicit mechanism, e.g. "accept of this task stages `git rm --cached` of every tracked manifest entry
(reusing the existing `retired` path of `bundles_for_commit`), and `selftest.py` gets a case for it", plus how
`taskctl changes`/`harness_check` treat the manifest entries afterwards (ignored, untracked). Fix is one paragraph in
the task file.

### Notes (not findings)

- N1. ADR Consequences says "Ten todo tasks gain a sub-directory lock" while D3, the ROADMAP row and the plan report
  list 13 (verified: 13). Fix the number when F1/F2 are corrected.
- N2. T499f/ADR name `golden` as a test group; there is no `tests/golden` directory (golden tests live in
  `tests/{lex,parse,hir,mir,...}`; hir/parse/resolve are wholly in the baseline and excluded by the rule). Engineer must
  interpret it as the golden-kind ids; `--check` will catch a bad group. Also `tests/ci-hosted.list` is said to use "the
  same line format as `smoke.list`" but uses `group:` lines that `smoke.list` does not have (only `always:`/`pool`).
- N3. Time budget: ADR/plan say "target < 90 min". The local Stage-1/2/3 chain alone took 216 + 451 + 481 s with
  ~4 GB peak (`_workspaces/artifacts/T311-build.log`), so the hosted bootstrap is probably 30-60 min before the 60 min
  test budget; the 150 min job timeout is safe, the <90 target is probably not. T499f records measured timings, so this
  is self-correcting; consider wording the target as "measured, then sized".
- N4. `tools/refactor_equiv.py` over 1381 inputs x 2 compilers x (`--emit=mir` + native build) may take hours on this
  machine; the task has `timeout_min: 300` but no `-j`/`--sample` knob and the sonnet gate has a 240 min cap. Suggest
  giving the tool `--jobs` and a `--sample N --seed` option (gate runs a sample, engineer runs all).
- N5. T499n at priority 147 is a medium-risk harness regime change running before the P12 band; ADR marks Revisit and
  the task requires a regeneration-from-empty proof, which is adequate.

### Follow-ups

None for the architect beyond F1/F2 (already within T499e's own deliverables).

### Files changed

(none: planning gate; the boundary cross-check was done by diffing the 13 edited task files and grepping all
todo/doing tasks for the four monolith files and their new sub-directory locks)

VERDICT: FAIL round=0

## Round 1

Re-gate after the architect's fixes (report "Round 1", `STATUS: COMPLETE round=1`). Snapshot `build-snap-T499e/` refreshed;
`cmp` of ADR-0054, ROADMAP, the plan report, T499f and T499n between main tree and snapshot: identical.

### Previous findings

- **F1 fixed.** ADR-0054 D1 step 2, T499f scope 1 / acceptance, the plan report and the ROADMAP row now use
  `python tools/build_axiomc.py --out build-ci/build --stage 3 --force` and require the output line
  `FIXED-POINT (...) OK`. Verified against the tools: `build_axiomc.py` forwards `--stage` to `bootstrap.py`;
  `bootstrap.py:1403` prints `FIXED-POINT (%s) OK: sha256(axiomc2_..) == sha256(axiomc3_..)` on the non-seeded
  Stage-2/3 path (the full chain used with `--force`), and `bootstrap.py:1385` prints `bootstrap: FAIL fixed-point
  mismatch` and returns failure (non-zero exit) otherwise. The string and failure path exist as the task claims.
- **F2 fixed.** T499n scope 4 now names the mechanism: its own `taskctl accept` stages an index-only removal
  (`git update-index --force-remove <p>`, the `retired` path's index operation but the working-tree file is kept) for every
  manifest entry tracked at HEAD and matched by the new ignore rule; this task's accept commits the 167 removals, later
  accepts find none; new `selftest.py` case (scratch repo: tracked generated files + ignore rule -> removal staged, files
  left on disk, second accept stages nothing). Acceptance now says the gate checks the accept dry run listing the 167
  removals, and the post-commit state (`git ls-files` free of manifest entries). Achievable: T499n locks `taskctl.py`,
  `bundles.py`, `selftest.py`, `harness_check.py` and `.gitignore`; no REFUSED path is involved because generated
  files are already filtered from the change set.

### Notes

- N1 fixed (ADR Consequences: "Thirteen todo tasks"). N2 fixed (`golden` replaced by existing groups `mir`, `lex`;
  `ls tests/mir tests/lex` exist). N3 fixed (target <= 120 min measured, `timeout-minutes: 240`; no remaining "< 90"
  in ADR/T499f/plan). N4 fixed (`--jobs N`, `--sample K --seed S` in T499h scope 1; acceptance uses the full corpus).
  N5 was informational.

### Checks re-run in the snapshot

- `taskctl.py validate` -> `OK (826 tasks)`; `harness_check.py` -> `HARNESS OK` (only the optional guard-hook WARN);
  `reqcov.py --strict` -> `gaps: 0`, `COVERAGE OK`.
- `taskctl.py changes T499e` -> 30 `stage` lines (ADR, ROADMAP, plan/report/QA, 12 new + 13 edited task files), 0
  `REFUSED`; `git status` shows nothing under `docs/`, `LICENSE`, `.claude/settings.json`, `.github/`.
- The 13 edited task files still differ from HEAD by exactly one line each, the `locks:` line (re-diffed); new task text edits are confined to T499f,
  T499h, T499n and the ADR/plan/ROADMAP/report, all consistent with each other.

### Files changed

(none: planning gate)

VERDICT: PASS round=1
