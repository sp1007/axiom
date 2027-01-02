# T798c QA Report

## Round 0

- **Scope & build note:** `T798c` is a spec/ADR/task-board-only task (`0` changes in `compiler/`, `std/`, `tests/`, `docs/`, or `bootstrap/axiom0/`). Per `.claude/agents/axiom-qa.md` Step 2 (spec/doc-only tasks), no `axiomc2` build was run in `build-snap-T798c/`; all verification, reachability, `archcheck`, `reqcov`, `axtest` affected/reachcheck/smoke-check, and adversarial mutation checks were executed inside `build-snap-T798c/` (with `taskctl.py validate`/`lint`/`harness_check.py`/`changes` also verified in the main tree where `_workspaces/tasks/doing/` holds active tasks `T461d`, `T798c`, `T799v`).

### Checks performed & evidence

1. **Change-set & report hygiene (`taskctl.py changes`):**
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T798c --allow-unlisted` → exit `0`.
   - Stages all 15 files listed in `_workspaces/reports/T798c-report.md` + `_workspaces/reports/T798c-report.md` (which ends with `STATUS: COMPLETE round=0`).
   - `WARN tools/reachcheck.allow is outside the task's paths/locks` — verified via `git -C build-snap-T798c diff -- tools/reachcheck.allow` that the edit exclusively reassigns all 18 `compiler/opt/*` `T798c` entries to `T798h`–`T798p` so `tools/reachcheck.py` stays green when `T798c` moves to `done/`; listed in `_workspaces/reports/T798c-report.md`.
   - The 3 unlisted changed files under `_workspaces/tasks/todo/` are the 3 currently `doing` tasks (`T461d`, `T798c`, `T799v`).

2. **`ADR-0072` completeness, line-count verification, and source spot-checks:**
   - Unique ADR number (`ADR-0072`, following `ADR-0071`). Contains Vietnamese `## Tóm tắt`, unified `-O2` pipeline decision (`D1`: `Verified MIR -> MIR-native IPA/SROA -> single-entry OptIR -> Verified MIR -> LIR`, zero duplication, `MIR_RVALUE_SIMD` lowering for `vectorize`/`slp` in `D5`), complete pass-by-pass table of all 23 files in `compiler/opt/**` (`D2`), execution order/task graph (`D3`), mandatory 5-part verification contract (`D4`), and `T315` vs `T315a` correction (`D6`).
   - Verified `build-snap-T798c/compiler/opt/**/*.ax`: `23` files, `75,849` lines (`splitlines()`). All 23 files are present in `ADR-0072` D2 and all 18 unreached modules sum to `62,377` lines matching `_workspaces/reports/unreachable-modules/2027-01-01.txt` (note: individual file counts in `ADR-0072` are consistently `+1` vs `splitlines()` due to newline-count convention — non-blocking note).
   - Spot-checked 6+ cited sources/codebase claims in `build-snap-T798c/`:
     - `compiler/lir/builder.ax`: `10,067L`, `0` `OptBody` refs, `13` `MirBody` refs, `190` `SIMD` refs.
     - `compiler/opt/vectorize/mod.ax` (`0` `MIR_RVALUE_SIMD`, `14` `LoopVecRecord`) & `compiler/opt/slp/mod.ax` (`0` `MIR_RVALUE_SIMD`, `15` `SlpTree`).
     - `compiler/lir/vec_lower/mod.ax` (`1,282L`, `16` `LirVecBody` refs) vs `compiler/target/x64/isel.ax` (`0` `LirVecBody` refs).
     - `_workspaces/reports/unreachable-modules/2027-01-01.txt`: `295,636` reached lines, `62,377` lines across 18 optimiser files.
     - `_workspaces/reports/T799w-report.md`: Linux `heap_peak` `870.1 MB`, projected Win commit `~837 MB`, stage-2 wall `74.10 s`.
     - `_workspaces/reports/T798b-report.md` & `T799t-report.md`: `blur` `16.0x` (`1,026,673 ns` vs `64,026 ns`), `glass` `8.5x` (`156,674 ns` vs `18,441 ns`), `vs_c` geomean `3.09x` / `4.17x`.

3. **Task board, `T798b`/`T798h`, `T315a`, and spec consistency:**
   - Verified `T798b` is already in `_workspaces/tasks/done/T798b-e18-8-small-float-structs-and-one-line-functions.md`; its open struct-splitting half (`T798h`) was updated to own `compiler/opt/sroa/mod.ax` under `ADR-0072` Wave 1a.
   - `T315a` `depends` updated to `[T315, T461d, T798a, T798b, T798c, T798h, T798i, T798j, T798k, T798l, T798m, T798n, T798o, T798p]`.
   - `spec/ROADMAP.md` §5 Change log records what `T315` certified vs what remains open for `T315a`, the unified pipeline, and `T798h` + `T798i`–`T798p`.
   - `spec/INDEX.md` §3 registers `ADR-0072`; `spec/SPEC-70-optir-ssa-memoryssa.md` §1 (`AXS-OPT-002` + pipeline mermaid diagram) amended consistently with `ADR-0072`.
   - Main tree checks:
     - `taskctl.py lint` on `T798e`–`T798p` + `T315a`: `13/13 OK` (exit `0`).
     - `taskctl.py validate`: `OK (1108 tasks)` (exit `0`).
     - `harness_check.py`: `2` pre-existing problems (`T559y`, `T559z`), `0` new problems.
   - Snapshot `build-snap-T798c/` checks:
     - `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: `requirements: 32316`, `gaps: 0`, `COVERAGE OK` (exit `0`).
     - `python tools/archcheck.py`: `534 files scanned, 0 violations` (exit `0`).
     - `python tools/axtest.py --smoke --check`: `SMOKE-CHECK OK` (exit `0`).

4. **Reachability & affected tests in `build-snap-T798c/`:**
   - `python tools/reachcheck.py`: `115/235 compiler files reached by use (297179/454275 lines); 120 unreached (157096 lines), 120 allowlist entries` → `reachcheck: OK` (exit `0`). Verified `0` `T798c` entries remain in `tools/reachcheck.allow` and all `18` `compiler/opt/*` entries map to `T798h`–`T798p`.
   - `python tools/axtest.py --affected <T798c changed files> --list`: `AFFECTED TOTAL 1 test id(s), 0 tool self-test dir(s), 0 unmatched, 0 deferred` (`tools/reachcheck/tree_is_owned.test`).
   - `python tools/axtest.py tools/reachcheck --no-cache`: `TOTAL 8 PASS 8 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (exit `0`).

5. **Adversarial & mutation checks in `build-snap-T798c/` (both restored byte-identical, `sha256` verified):**
   - **Mutation 1:** Temporarily removed `compiler/opt/sroa/mod.ax` from `tools/reachcheck.allow` → `python tools/reachcheck.py` exited `1` (`ERROR compiler/opt/sroa/mod.ax (compiler.opt.sroa): not reached by use from compiler/obj_link_driver/main.ax and not in tools/reachcheck.allow`). Restored byte-identical (`sha_match=True`), `reachcheck.py` exited `0`.
   - **Mutation 2:** Temporarily added unknown dependency `T9999` to `T798j` → `taskctl.py lint` exited `1` (`ERROR ...: unknown dependency T9999`). Restored byte-identical (`sha_match=True`), `taskctl.py lint` exited `0`.

### Findings
- None (blocking).
- *Note (non-blocking):* Individual file line counts in `ADR-0072` D2 are `+1` relative to `splitlines()` (23/23 files); the 18-module unreached total (`62,377`) matches `_workspaces/reports/unreachable-modules/2027-01-01.txt` verbatim.

### Files changed
(none)

VERDICT: PASS round=0
