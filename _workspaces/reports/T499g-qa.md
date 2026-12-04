# T499g QA Report (round=0)

## Scope & Diff Audit

1. **Task & Implementation Report**:
   - Reviewed `_workspaces/tasks/doing/T499g-compiler-readme-module-map-session-layers.md` and `_workspaces/reports/T499g-report.md`.
2. **Root `README.md` & `.gitignore`**:
   - Verified `git diff -- README.md .gitignore`:
     - `README.md` links `compiler/README.md` under **Repository Layout**, adds the **Project status — what works today** paragraph under **Project Status & Roadmap**, and adds the **Light clone** (`git clone --filter=blob:none https://github.com/sp1007/axiom.git`) hint under **Building from Source**.
     - `.gitignore` adds `/*.bak` and `/_qa_*.log`.
3. **9 Session-Layer `mod.ax` Headers**:
   - Verified `git diff` across all 9 session-layer `mod.ax` files (`compiler/kernel_source_diag/mod.ax`, `compiler/lexer/mod.ax`, `compiler/parser/mod.ax`, `compiler/resolve_hir/mod.ax`, `compiler/typeck/mod.ax`, `compiler/typeck_traits/mod.ax`, `compiler/own_mir_verify/mod.ax`, `compiler/interp_opt/mod.ax`, `compiler/obj_link_driver/mod.ax`).
   - Each diff contains **only** the 1-line `// Session layer of compiler.<core>: ... The algorithm lives in compiler/<core>/ (see compiler/README.md).` header comment, with **zero code changes**.
4. **`compiler/README.md` Completeness & Accuracy**:
   - **Directory-vs-table completeness**: `DIRS: 44 ROWS: 44 UNIQUE: 44 MISSING: set() EXTRA: set()` — all 44 directories under `compiler/` match the module map table 1-to-1.
   - **9 Session-Layer Pairs**: All 9 `(session-layer, core)` pairs are documented in Section 2's table and match the 9 `mod.ax` headers.
   - **CLI `inspect` & `--emit=` views**: Verified against `build-snap-T499g/build/axiomc2.exe help inspect` (`build`, `check`, `--features`, `inspect`, `run`, `version`, `help`) and `axiomc2.exe inspect --help` (`ast`, `hir`, `lir`, `mc`, `mi`, `mir`, `obj`, `resolved`, `thir`, `tokens`), plus the 4 internal `--emit=` views (`mir-opt`, `optir`, `memssa`, `async-layout`) in `compiler/driver/{opts.ax,pipeline.ax}`.
   - **Markdown links**: All relative links in `README.md` (7/7) and `compiler/README.md` (12/12) resolve to existing files.
5. **Snapshot Parity & Fixed-Point Binary**:
   - Verified all 12 changed files are byte-identical (`MATCH`) between the main repo and `build-snap-T499g/`.
   - Verified `build-snap-T499g/build/axiomc2.exe` SHA256 is `F646E4754C93D6F5D0FB122A960F0254E86C15D6EC3B143F53E682004E7A9CF1` (unchanged Stage-2 fixed point).

## Verification

1. **Taskgate inside `build-snap-T499g/` (`-j 2`)**:
   - Command: `python tools/taskgate.py --task T499g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T499g-qa.json`
   - Result: `TASKGATE T499g exit=0`
   - `axtest`: `TOTAL 344 PASS 338 FAIL 0 SKIP 6 XFAIL 0` (`exit 0`)
   - `Baseline`: `BASELINE OK` (`Failing ids: none`)
   - `archcheck`: `clean (exit 0) archcheck: 252 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 25 s`
   - `WEAK-NATIVE`: `3 in the run; 0 in the task's own/changed tests`
2. **Hygiene Checks (Main Repo Root)**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499g`: 0 `REFUSED` (13 `stage` files including `_workspaces/reports/T499g-report.md`).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed

(none)

## Rebase Gate (round=rebase)

- Re-ran `taskgate.py` inside refreshed `build-snap-T499g/` on `HEAD 0f3d405` (after `T454b` merged and regenerating the 17 selfhost `qa_*.ax` bundles):
  - Command: `python -u tools/taskgate.py --task T499g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T499g-qa.json`
  - Result: `TASKGATE T499g exit=0` (wall time 5490.5 s, axtest 5454.7 s)
  - `axtest`: `TOTAL 342 PASS 336 FAIL 0 SKIP 6 XFAIL 0` (`exit 0`, `CACHED 141`, 17 regenerated `tests/selfhost/**/qa_*.ax` bundles included in change set)
  - `Baseline`: `BASELINE OK` (`Failing ids: none`)
  - `archcheck`: `clean (exit 0) archcheck: 252 files scanned, 0 violations`
  - `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 24 s`
  - `WEAK-NATIVE`: `3 in the run; 0 in the task's own/changed tests`

## Verdict

VERDICT: PASS round=rebase
