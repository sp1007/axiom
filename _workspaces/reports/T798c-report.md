# T798c report

## Summary
Authored **ADR-0072** ([ADR-0072-o2-optimizer-pipeline-and-p15-connection.md](file:///d:/projects/compiler/axiom/spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md)) resolving the `-O2` optimizer pipeline architecture and ordered connection of all 18 unreached Phase 15 optimizer modules (`62,377` lines in `compiler/opt/`):

1. **Single unified `-O2` pipeline, zero duplication (`ADR-0072` D1):**
   - `Verified MIR` remains the sole boundary into `compiler/lir/builder.ax` (`0` `OptBody` references in `builder.ax`; no parallel `OptIR -> LIR` builder).
   - `-O1` keeps the fast `MirBody` pipeline (`const_fold`, `dce`, `cfg_simp`) preserving `FIXED-POINT (O1)` and `T799v`/`T799w` budgets.
   - `-O2` runs one unified pipeline: `MirBody`-native IPA/SROA (`devirt`, `inline`, `sroa`, `ipa`), followed by a **single-entry `OptIR` SSA/`MemorySSA` pass** (`optir_build_from_verified_mir` once per function in a per-function scratch arena -> `PassManager`/`effects`/`alias`/`bisect`/`scalar`/`memopt`/`loops`/`bce`/`loop_xform`/`escape`/`vectorize`/`slp` -> `optir_reconstruct_mir` once).
   - Every ad-hoc `-O2` duplicate in `compiler/opt/mod.ax` and `compiler/driver/stages/objemit.ax` is deleted in the exact commit its canonical P15 pass connects.
2. **Code-inspection findings on `vectorize`, `slp`, `pgo`, and memory headroom (`ADR-0072` Context, D2, D5):**
   - `vectorize` (`3,683L`) and `slp` (`2,904L`) currently record `LoopVecRecord`/`SlpTree` metadata without rewriting `orig_stmt`; `compiler/lir/vec_lower` (`1,283L`) emits an unconnected `LirVecBody`. Under `ADR-0072` D5, `T798n` lowers vectorized loops and SLP packs directly to `MIR_RVALUE_SIMD` (already lowered to SSE2/AVX2 by `compiler/lir/builder.ax` and `compiler/target/x64/isel.ax`).
   - `pgo_instrument_body` does not yet emit counter-increment instructions into `MirBody`; `T798p` adds real counter emission.
   - Monolithic self-build peak memory is `~837 MB` projected Windows commit (`870.1 MB` Linux `heap_peak`) against the `900 MB` `T799w` cap (`~2.94 MB/kLOC`), so connecting all `62.4 kLOC` at once (`+~183 MB`) would violate `REQ-OWNER-012`. Waves 1–6 decouple optional transitive imports (e.g., `sroa` from `escape`), trim standalone test-only boilerplate, and enforce the `<= 900 MB` (`T799w`) and `<= 5.00` (`T799v`) ratchets at every step.
3. **Board, spec, and reachability updates (`ADR-0072` D3–D6):**
   - Amended `spec/SPEC-70-optir-ssa-memoryssa.md` §1 (`AXS-OPT-002` + pipeline diagram) to reflect `ADR-0072`.
   - Registered `ADR-0072` in `spec/INDEX.md` §3.
   - Recorded what `T315` certified (standalone specs/modules/tests + shipped `E15.8`) vs what remains open for `T315a` in `spec/ROADMAP.md` §5 Change log.
   - Updated `T798h` (as `T798b` is already `done` and its struct-splitting half moved to `T798h`) to own `compiler/opt/sroa/mod.ax` under `ADR-0072` Wave 1a, and created 8 ordered tasks `T798i`–`T798p`.
   - Added `T798h` and `T798i`–`T798p` to `depends` of `T315a`, and reassigned all 18 `T798c` entries in `tools/reachcheck.allow` to `T798h`–`T798p` so `tools/reachcheck.py` stays green when `T798c` moves to `done/`.

## Files changed
- spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md
- spec/SPEC-70-optir-ssa-memoryssa.md
- spec/ROADMAP.md
- spec/INDEX.md
- tools/reachcheck.allow
- _workspaces/tasks/todo/T315a-p15-gate-again-optimizer.md
- _workspaces/tasks/todo/T798h-e18-8-small-float-structs-in-registers.md
- _workspaces/tasks/todo/T798i-e18-8-connect-optir-passmgr-effects-alias-bisect.md
- _workspaces/tasks/todo/T798j-e18-8-connect-inline-and-devirt-retire-duplicates.md
- _workspaces/tasks/todo/T798k-e18-8-connect-loops-scev-and-bce.md
- _workspaces/tasks/todo/T798l-e18-8-connect-scalar-and-memopt.md
- _workspaces/tasks/todo/T798m-e18-8-connect-loop-xform-retire-o2-licm.md
- _workspaces/tasks/todo/T798n-e18-8-connect-loop-and-slp-autovec-mir-simd.md
- _workspaces/tasks/todo/T798o-e18-8-connect-escape-and-ipa.md
- _workspaces/tasks/todo/T798p-e18-8-connect-lto-and-pgo.md

## Tests
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T798{h..p}-*.md _workspaces/tasks/todo/T315a-*.md`: `10/10 OK` (exit `0`).
- Snapshot `build-snap-T798c` (`python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T798c`, HEAD `32f1f33` + 16 changed):
  - `python tools/reachcheck.py`: `115/235 compiler files reached by use (297179/454275 lines); 120 unreached (157096 lines), 120 allowlist entries` → `reachcheck: OK` (exit `0`).
  - `python tools/axtest.py tools/reachcheck --no-cache`: `TOTAL 8 PASS 8 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (exit `0`).
  - `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: `requirements: 32316`, `gaps: 0`, `COVERAGE OK` (exit `0`).
- Main working tree (where `_workspaces/tasks/doing/` holds active tasks `T461d`, `T798c`, `T799v`):
  - `python tools/reachcheck.py`: `reachcheck: OK` (exit `0`).
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py validate`: `OK (1108 tasks)` (exit `0`).
  - `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: `gaps: 0`, `COVERAGE OK` (exit `0`).
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T798c`: stages all 15 listed files + `_workspaces/reports/T798c-report.md`; only `WARN` is `tools/reachcheck.allow` (reassigned all 18 `T798c` entries to `T798h`–`T798p` so `reachcheck.py` remains green when `T798c` moves to `done/`); the 3 unlisted files are the `todo/` deletions of active `doing` tasks (`T461d`, `T798c`, `T799v`, handled by `accept --allow-unlisted`).
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `0` new problems (only 2 pre-existing unrelated problems on `T559y` and `T559z`).

## Spec deviations
none (`SPEC-70` §1 amended by `ADR-0072`).

## Follow-ups
- `T798h` (updated): Wave 1a — `sroa` + `<= 16B` float structs in XMM registers
- `T798i`: Wave 1b — Single-entry `-O2` `OptIR` runner, `passmgr`, `effects`, `alias`, `bisect`, `--opt-remarks`
- `T798j`: Wave 1c — Canonical `inline` & `devirt`, retire `mod.ax`/`objemit.ax` duplicates
- `T798k`: Wave 2 — Canonical `loops`/`SCEV` & `bce`, retire `o2_prop_lt_guards`/`o2_prop_unsigned_bounds`
- `T798l`: Wave 3a — Global `scalar` (`SCCP`/`GVN`/`CSE`/`DCE`) & `MemorySSA` `memopt`, retire `o2_local_cse_and_copy_prop`/`o2_fold_const_*`/`o2_thread_enum_switch`
- `T798m`: Wave 3b — `loop_xform` (`LICM`/IVSR/peel/unroll/fusion), retire `o2_licm_mir`
- `T798n`: Wave 4 — Loop & `SLP` auto-vectorization lowered to `MIR_RVALUE_SIMD`
- `T798o`: Wave 5 — `escape` allocation promotion & `ipa` specialization / `@tailcall`
- `T798p`: Wave 6 — Opt-in `--lto=thin|full` & `--pgo-gen`/`--pgo-use` with real counter emission

STATUS: COMPLETE round=0
