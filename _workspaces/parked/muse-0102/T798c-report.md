# T798c report — one optimiser pipeline (ADR-0072)

Decision: the `-O2` pipeline is the MIR pipeline in `compiler/opt/mod.ax`
(`opt_run_o2_in_arena`; shipped: `mod.ax`+`const_fold`+`dce`+`cfg_simp` 8,234
lines plus `optir` 5,238, totalling 13,472 of 75,849 lines of `compiler/opt`). No
MIR → OptIR → LIR second path. The 18 unreachable modules (62,377 lines) are
connected group by group or removed by T798h–T798o (T798h already existed for
SROA/small structs; T798i remarks + inline cost model, T798j BCE, T798k
scalar/memopt/alias/escape, T798l loop transforms, T798m vectorize/SLP, T798n
devirt/IPA/effects, T798o LTO/PGO/passmgr/bisect/optir), each proving the pass
in a real `axiomc build -O2` by remark/counter, fuzzing interpreter against
`-O2`, and reporting all 19 bench pairs plus self-build time/memory. T315a now
depends on T798h–T798o, and the 18 `tools/reachcheck.allow` entries for
`compiler/opt/*` are reassigned from T798c to those tasks. T798b is done; its
remaining half T798h is changed to fit the decision (remark/counter proof,
self-build time/peak memory, `tools/reachcheck.allow` in paths, vectorisation
named as T798m).
ROADMAP change log records that T315 certified the modules, not `axiomc -O2`.

Measurements used: reachcheck 62,377/75,849 opt lines unreachable; blur 16.0x,
glass 8.5x clang `-O2` (T798b, 7 runs); ui-speed blur 6.2x, glass 10x.

Checks (Linux, python3, `-j 2`): round 1 fixes QA FAIL round 0 — the 18
`compiler/opt/*` reachcheck entries now name T798h–T798o, the ADR table rows
sum to 75,849 (shipped 8,234 + `optir` 5,238 = 13,472), and T798h fits the
decision. `tools/reachcheck.py` OK (120 allowlist entries);
`axtest.py tools/reachcheck --no-cache` 8/8 PASS, WEAK-NATIVE 0; smoke
TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only); `taskctl validate` OK
(1106 tasks), `lint` OK for T798h–T798o + T315a, `reqcov.py --strict`
COVERAGE OK gaps 0, `harness_check.py` 3 pre-existing problems (T559y,
T559z, hooksPath), no new problem. No compiler code changed, so no snapshot
build or `axiom0_parse_check` applies; gate group `selfhost/interp_opt` is
written into every new task's acceptance. Not verified: Windows leg (CI),
and the expected gains are estimates until each connecting task measures
them.

## Files changed
- spec/decisions/ADR-0072-one-optimiser-pipeline.md
- spec/ROADMAP.md
- _workspaces/tasks/todo/T315a-p15-gate-again-optimizer.md
- _workspaces/tasks/todo/T798h-e18-8-small-float-structs-in-registers.md
- tools/reachcheck.allow
- _workspaces/tasks/todo/T798i-e18-8-pass-remarks-and-inline-cost-model.md
- _workspaces/tasks/todo/T798j-e18-8-bounds-check-elimination-in-o2.md
- _workspaces/tasks/todo/T798k-e18-8-scalar-and-memory-optimisation-in-o2.md
- _workspaces/tasks/todo/T798l-e18-8-loop-transforms-in-o2.md
- _workspaces/tasks/todo/T798m-e18-8-auto-vectorisation-in-o2.md
- _workspaces/tasks/todo/T798n-e18-8-devirtualisation-and-ipa-in-o2.md
- _workspaces/tasks/todo/T798o-e18-8-lto-pgo-passmgr-decision.md
- _workspaces/reports/T798c-report.md

STATUS: COMPLETE round=1
