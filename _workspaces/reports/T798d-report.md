# T798d — Every compiler module is in `axiomc` or on a list with a task

## What was done
- `tools/reachcheck.py`: from `compiler/obj_link_driver/main.ax` follows top-level `use compiler...` / `pub use` to the longest declared module prefix (path alias for the four `compiler.<name>.mod` facades), compares with every `compiler/**/*.ax`, and fails closed on: a module not reached and not listed, a stale/duplicate/malformed allowlist entry, an entry naming an unknown or `done` task, a duplicate module declaration, a missing module declaration, and an unresolved compiler import in any compiler file. It prints reached/unreached files and lines, and the count of public entry points in reached modules that nothing else names (information only; `--entrypoints` lists them, `--list-unreached` lists the modules with their task).
- `tools/reachcheck.allow`: all 120 unreached modules, each with one open task. New connect-or-remove tasks, in the owner's order: T821 `fmt`, T822 `test`, T823 `explain`, T824 `lsp`, T825 `doc`, T826 `refactor`/`query` (gate T319a), T798e query/incremental/parallel/artifact, T798f ABI/link-GC/vector-lowering/proof, T798g facades + peephole, T699l AArch64/RISC-V/WebAssembly back ends (gate T318a), T882 pkg/workspace/SDK/trust/registry (gate T320). The 18 `compiler/opt` modules (62,377 lines) stay with the existing T798c. Each new task requires proof through the shipped `axiomc` itself (a second `axiom-tools` executable only with the measured memory reason), removal of its allowlist lines in the connecting commit, and `reachcheck` exit 0. The new ids were added to `depends` of T318a, T319a and T320. No phase gate was closed.
- CI: `tools/reachcheck.py` runs fail-fast in both the Windows and Linux jobs (`.github/workflows/ci.yml`, a lock of this task). Task gate: `tests/tools/reachcheck/tree_is_owned.test` runs the checker on the real tree with `cache-inputs: tools/reachcheck.py tools/reachcheck.allow compiler _workspaces/tasks`, so axtest/taskgate rerun it when compiler modules or the board change; the scenario tests cover the negative cases. `tools/taskgate.py` itself is outside this task's paths/locks, so no direct taskgate hook was added.
- ROADMAP change log correction (lock): P15 exit criteria are not met by `axiomc -O2`, P18 criteria are not met for the listed module groups, P19 commands are not in the shipped program, P20 commands are T882; gates depend on the connect tasks.

## Proposed rule text (for the orchestrator to put into `.claude/agents/axiom-qa.md` and the `axiom-tasks` template)
> A task that adds a module under `compiler/` is accepted only when the module is shown working through the shipped `axiomc` itself (the real command/build path, tested through that program), or the module stands in `tools/reachcheck.allow` with the open task that connects it. A test that only builds the module as its own program is not evidence. `python3 tools/reachcheck.py` must end with 0; removing an allowlist line belongs in the commit that connects or deletes the module.

## Measured (snapshot `build-snap-T798d`, HEAD c09a7bc)
- `reachcheck: 115/235 compiler files reached by use (295555/452649 lines); 120 unreached (157094 lines), 120 allowlist entries`; 604 public entry points in reached modules are named nowhere else (information only); `reachcheck: OK`, exit 0. (The main tree has other tasks' uncommitted compiler edits, so its reached-line total differs slightly; the unreached set and lines are the same.)
- By owner task: T798c optimiser 18 files / 62,377 lines; T798e 9 / 25,595; T882 18 / 19,679; T798f 11 / 12,469; T699l 11 / 7,339; T821 4 / 7,318; T826 9 / 6,761; T824 4 / 5,996; T798g 29 / 2,691; T825 2 / 2,699; T823 3 / 2,469; T822 2 / 1,701.
- Targeted `tools/reachcheck` in the snapshot (`-j 2 --no-cache`): TOTAL 8 PASS 8 FAIL 0 SKIP 0, WEAK-NATIVE 0. Scenarios: healthy (incl. dead-entrypoint listing), unused module, finished task, unknown task, stale entry, duplicate + malformed entry, unresolved import, and the real tree.
- Smoke in the snapshot with the main tree's `build/axiomc2` as `--compiler` (the snapshot has no built compiler of its own): TOTAL 59 PASS 54 FAIL 0 SKIP 5 windows-only, WEAK-NATIVE 1. The 5 skips are windows-only, not PASS.
- `tools/archcheck.py` in the snapshot: 534 files scanned, 0 violations. `python3 tools/axiom0_parse_check.py --root build-snap-T798d`: AXIOM0-PARSE OK. No `compiler/` or `std/` file was edited by this task.
- New tasks: `taskctl.py lint` OK for all 11; `taskctl.py validate` OK (1093 tasks). `harness_check.py`: 3 pre-existing problems (T559y/T559z no Acceptance section, core.hooksPath `/dev/null` in this VM).

## Not verified
- Windows leg and the real CI jobs (the reachcheck step was added to both, but CI decides); `axiom0 build` on the bundle (no compiler code changed; parse check only).
- Whether connecting the command modules fits the self-build memory budget — that is measured by T821–T826/T882, which allow `axiom-tools` only with the recorded reason.
- The 604 dead public entry points are counted, not triaged; connecting tasks must not treat "reached by use" as "called".

## Old tests / goldens / baselines changed
- None. New tests only under `tests/tools/reachcheck/`; no windows-only additions, no golden/baseline/threshold changes.

## All modules not reached by `use`, and the decision for each
Decision for every row: connect through the shipped `axiomc`, or remove with the decision recorded — owned by the task in the Task column, which also removes the allowlist line. Promised commands (fmt/test/explain/lsp/doc/refactor/query/pkg) are connected, not dropped.

| File | Module | Lines | Task | Decision |
|---|---|---:|---|---|
| `compiler/abi/aapcs64/mod.ax` | `compiler.abi.aapcs64` | 325 | T699l | connect or remove (see task) |
| `compiler/abi/compat_diff/mod.ax` | `compiler.abi.compat_diff` | 1153 | T798f | connect or remove (see task) |
| `compiler/abi/fingerprint/mod.ax` | `compiler.abi.fingerprint` | 387 | T798f | connect or remove (see task) |
| `compiler/abi/mod.ax` | `compiler.abi` | 124 | T798g | connect or remove (see task) |
| `compiler/abi/riscv64/mod.ax` | `compiler.abi.riscv64` | 524 | T699l | connect or remove (see task) |
| `compiler/abi/stability/mod.ax` | `compiler.abi.stability` | 628 | T798f | connect or remove (see task) |
| `compiler/abi/table/mod.ax` | `compiler.abi.table` | 759 | T798f | connect or remove (see task) |
| `compiler/abi/wasm32/mod.ax` | `compiler.abi.wasm32` | 302 | T699l | connect or remove (see task) |
| `compiler/ai_query/mod.ax` | `compiler.ai_query` | 1409 | T826 | connect or remove (see task) |
| `compiler/artifact/axmi/mod.ax` | `compiler.artifact.axmi` | 3782 | T798e | connect or remove (see task) |
| `compiler/artifact/container/mod.ax` | `compiler.artifact.container` | 3795 | T798e | connect or remove (see task) |
| `compiler/backend/mod.ax` | `compiler.backend` | 76 | T798g | connect or remove (see task) |
| `compiler/backend/peephole/mod.ax` | `compiler.backend.peephole` | 13 | T798g | connect or remove (see task) |
| `compiler/backend/peephole/peephole.ax` | `compiler.backend.peephole.peephole` | 19 | T798g | connect or remove (see task) |
| `compiler/build/cache/mod.ax` | `compiler.build.cache` | 783 | T882 | connect or remove (see task) |
| `compiler/build/graph/mod.ax` | `compiler.build.graph` | 1390 | T882 | connect or remove (see task) |
| `compiler/build/manifest/mod.ax` | `compiler.build.manifest` | 2547 | T882 | connect or remove (see task) |
| `compiler/build/repro/mod.ax` | `compiler.build.repro` | 630 | T882 | connect or remove (see task) |
| `compiler/build/sandbox/mod.ax` | `compiler.build.sandbox` | 740 | T882 | connect or remove (see task) |
| `compiler/build/workspace/mod.ax` | `compiler.build.workspace` | 1753 | T882 | connect or remove (see task) |
| `compiler/component/interface/mod.ax` | `compiler.component.interface` | 599 | T882 | connect or remove (see task) |
| `compiler/component/verify/mod.ax` | `compiler.component.verify` | 514 | T882 | connect or remove (see task) |
| `compiler/diag/explain/mod.ax` | `compiler.diag.explain` | 864 | T823 | connect or remove (see task) |
| `compiler/diag/mod.ax` | `compiler.diag` | 45 | T798g | connect or remove (see task) |
| `compiler/diag/ux2/mod.ax` | `compiler.diag.ux2` | 1354 | T823 | connect or remove (see task) |
| `compiler/docgen/mod.ax` | `compiler.docgen` | 2422 | T825 | connect or remove (see task) |
| `compiler/driver/abi_cmd/mod.ax` | `compiler.driver.abi_cmd` | 433 | T798f | connect or remove (see task) |
| `compiler/driver/doc_cmd/mod.ax` | `compiler.driver.doc_cmd` | 277 | T825 | connect or remove (see task) |
| `compiler/driver/explain_cmd/mod.ax` | `compiler.driver.explain_cmd` | 251 | T823 | connect or remove (see task) |
| `compiler/driver/fmt_cmd/mod.ax` | `compiler.driver.fmt_cmd` | 987 | T821 | connect or remove (see task) |
| `compiler/driver/lsp_cmd/mod.ax` | `compiler.driver.lsp_cmd` | 409 | T824 | connect or remove (see task) |
| `compiler/driver/mod.ax` | `compiler.driver` | 164 | T798g | connect or remove (see task) |
| `compiler/driver/perf_telemetry/mod.ax` | `compiler.driver.perf_telemetry` | 1814 | T798e | connect or remove (see task) |
| `compiler/driver/pkg_cmd/mod.ax` | `compiler.driver.pkg_cmd` | 780 | T882 | connect or remove (see task) |
| `compiler/driver/query_cmd/mod.ax` | `compiler.driver.query_cmd` | 342 | T826 | connect or remove (see task) |
| `compiler/driver/refactor_cmd/mod.ax` | `compiler.driver.refactor_cmd` | 378 | T826 | connect or remove (see task) |
| `compiler/driver/registry_cmd/mod.ax` | `compiler.driver.registry_cmd` | 672 | T882 | connect or remove (see task) |
| `compiler/driver/sdk_cmd/mod.ax` | `compiler.driver.sdk_cmd` | 835 | T882 | connect or remove (see task) |
| `compiler/driver/test_cmd/mod.ax` | `compiler.driver.test_cmd` | 413 | T822 | connect or remove (see task) |
| `compiler/driver/trust_cmd/mod.ax` | `compiler.driver.trust_cmd` | 787 | T882 | connect or remove (see task) |
| `compiler/driver/workspace_cmd/mod.ax` | `compiler.driver.workspace_cmd` | 920 | T882 | connect or remove (see task) |
| `compiler/elf/mod.ax` | `compiler.elf` | 11 | T798g | connect or remove (see task) |
| `compiler/fmt/cst/mod.ax` | `compiler.fmt.cst` | 1110 | T821 | connect or remove (see task) |
| `compiler/fmt/printer/mod.ax` | `compiler.fmt.printer` | 3426 | T821 | connect or remove (see task) |
| `compiler/fmt/verify/mod.ax` | `compiler.fmt.verify` | 1795 | T821 | connect or remove (see task) |
| `compiler/hir/mod.ax` | `compiler.hir` | 56 | T798g | connect or remove (see task) |
| `compiler/incremental/cache/mod.ax` | `compiler.incremental.cache` | 2719 | T798e | connect or remove (see task) |
| `compiler/incremental/fingerprint/mod.ax` | `compiler.incremental.fingerprint` | 2971 | T798e | connect or remove (see task) |
| `compiler/interp_opt/mod.ax` | `compiler.interp_opt` | 20 | T798g | connect or remove (see task) |
| `compiler/kernel/dynarray.ax` | `compiler.kernel.dynarray` | 193 | T798g | connect or remove (see task) |
| `compiler/kernel/mod.ax` | `compiler.kernel.mod` | 113 | T798g | connect or remove (see task) |
| `compiler/kernel_source_diag/mod.ax` | `compiler.kernel_source_diag.mod` | 70 | T798g | connect or remove (see task) |
| `compiler/lex/mod.ax` | `compiler.lex` | 47 | T798g | connect or remove (see task) |
| `compiler/lexer/mod.ax` | `compiler.lexer.mod` | 30 | T798g | connect or remove (see task) |
| `compiler/link/elf_aarch64/mod.ax` | `compiler.link.elf_aarch64` | 126 | T699l | connect or remove (see task) |
| `compiler/link/gc/mod.ax` | `compiler.link.gc` | 1798 | T798f | connect or remove (see task) |
| `compiler/link/gc_icf/mod.ax` | `compiler.link.gc_icf` | 1630 | T798f | connect or remove (see task) |
| `compiler/link/mod.ax` | `compiler.link` | 281 | T798g | connect or remove (see task) |
| `compiler/lir/mod.ax` | `compiler.lir` | 286 | T798g | connect or remove (see task) |
| `compiler/lir/vec_lower/mod.ax` | `compiler.lir.vec_lower` | 1282 | T798f | connect or remove (see task) |
| `compiler/lsp/handlers/mod.ax` | `compiler.lsp.handlers` | 3123 | T824 | connect or remove (see task) |
| `compiler/lsp/protocol/mod.ax` | `compiler.lsp.protocol` | 1127 | T824 | connect or remove (see task) |
| `compiler/lsp/vfs/mod.ax` | `compiler.lsp.vfs` | 1337 | T824 | connect or remove (see task) |
| `compiler/mir/mod.ax` | `compiler.mir` | 191 | T798g | connect or remove (see task) |
| `compiler/obj/elf_aarch64/mod.ax` | `compiler.obj.elf_aarch64` | 209 | T699l | connect or remove (see task) |
| `compiler/obj/mod.ax` | `compiler.obj` | 225 | T798g | connect or remove (see task) |
| `compiler/opt/alias/mod.ax` | `compiler.opt.alias` | 3674 | T798c | connect or remove (see task) |
| `compiler/opt/bce/mod.ax` | `compiler.opt.bce` | 4447 | T798c | connect or remove (see task) |
| `compiler/opt/bisect/mod.ax` | `compiler.opt.bisect` | 876 | T798c | connect or remove (see task) |
| `compiler/opt/devirt/mod.ax` | `compiler.opt.devirt` | 1304 | T798c | connect or remove (see task) |
| `compiler/opt/effects/mod.ax` | `compiler.opt.effects` | 1208 | T798c | connect or remove (see task) |
| `compiler/opt/escape/mod.ax` | `compiler.opt.escape` | 7792 | T798c | connect or remove (see task) |
| `compiler/opt/inline/mod.ax` | `compiler.opt.inline` | 3725 | T798c | connect or remove (see task) |
| `compiler/opt/ipa/mod.ax` | `compiler.opt.ipa` | 2656 | T798c | connect or remove (see task) |
| `compiler/opt/loop_xform/mod.ax` | `compiler.opt.loop_xform` | 5122 | T798c | connect or remove (see task) |
| `compiler/opt/loops/mod.ax` | `compiler.opt.loops` | 4954 | T798c | connect or remove (see task) |
| `compiler/opt/lto/mod.ax` | `compiler.opt.lto` | 2555 | T798c | connect or remove (see task) |
| `compiler/opt/memopt/mod.ax` | `compiler.opt.memopt` | 2911 | T798c | connect or remove (see task) |
| `compiler/opt/passmgr/mod.ax` | `compiler.opt.passmgr` | 2500 | T798c | connect or remove (see task) |
| `compiler/opt/pgo/mod.ax` | `compiler.opt.pgo` | 1870 | T798c | connect or remove (see task) |
| `compiler/opt/scalar/mod.ax` | `compiler.opt.scalar` | 5996 | T798c | connect or remove (see task) |
| `compiler/opt/slp/mod.ax` | `compiler.opt.slp` | 2903 | T798c | connect or remove (see task) |
| `compiler/opt/sroa/mod.ax` | `compiler.opt.sroa` | 4202 | T798c | connect or remove (see task) |
| `compiler/opt/vectorize/mod.ax` | `compiler.opt.vectorize` | 3682 | T798c | connect or remove (see task) |
| `compiler/own/mod.ax` | `compiler.own` | 60 | T798g | connect or remove (see task) |
| `compiler/own_mir_verify/mod.ax` | `compiler.own_mir_verify` | 55 | T798g | connect or remove (see task) |
| `compiler/parallel/codegen/mod.ax` | `compiler.parallel.codegen` | 2208 | T798e | connect or remove (see task) |
| `compiler/parallel/scheduler/mod.ax` | `compiler.parallel.scheduler` | 2449 | T798e | connect or remove (see task) |
| `compiler/parser/mod.ax` | `compiler.parser.mod` | 137 | T798g | connect or remove (see task) |
| `compiler/pkg/distribution/mod.ax` | `compiler.pkg.distribution` | 778 | T882 | connect or remove (see task) |
| `compiler/pkg/resolver/mod.ax` | `compiler.pkg.resolver` | 3130 | T882 | connect or remove (see task) |
| `compiler/pkg/semver/mod.ax` | `compiler.pkg.semver` | 1351 | T882 | connect or remove (see task) |
| `compiler/query/db/mod.ax` | `compiler.query.db` | 3508 | T798e | connect or remove (see task) |
| `compiler/query/engine/mod.ax` | `compiler.query.engine` | 2349 | T798e | connect or remove (see task) |
| `compiler/refactor/code_actions/mod.ax` | `compiler.refactor.code_actions` | 614 | T826 | connect or remove (see task) |
| `compiler/refactor/transforms/mod.ax` | `compiler.refactor.transforms` | 1870 | T826 | connect or remove (see task) |
| `compiler/refactor/vcs/diff.ax` | `compiler.refactor.vcs.diff` | 693 | T826 | connect or remove (see task) |
| `compiler/refactor/vcs/merge.ax` | `compiler.refactor.vcs.merge` | 653 | T826 | connect or remove (see task) |
| `compiler/refactor/vcs/mod.ax` | `compiler.refactor.vcs` | 35 | T826 | connect or remove (see task) |
| `compiler/refactor/vcs/patch.ax` | `compiler.refactor.vcs.patch` | 767 | T826 | connect or remove (see task) |
| `compiler/resolve/mod.ax` | `compiler.resolve` | 31 | T798g | connect or remove (see task) |
| `compiler/resolve_hir/mod.ax` | `compiler.resolve_hir` | 16 | T798g | connect or remove (see task) |
| `compiler/sdk/sysroot/mod.ax` | `compiler.sdk.sysroot` | 886 | T882 | connect or remove (see task) |
| `compiler/sdk/toolchain/mod.ax` | `compiler.sdk.toolchain` | 584 | T882 | connect or remove (see task) |
| `compiler/source/mod.ax` | `compiler.source` | 21 | T798g | connect or remove (see task) |
| `compiler/target/aarch64/encode/mod.ax` | `compiler.target.aarch64.encode` | 1022 | T699l | connect or remove (see task) |
| `compiler/target/aarch64/isel/mod.ax` | `compiler.target.aarch64.isel` | 1201 | T699l | connect or remove (see task) |
| `compiler/target/riscv64/isel/mod.ax` | `compiler.target.riscv64.isel` | 1303 | T699l | connect or remove (see task) |
| `compiler/target/wasm32/isel/mod.ax` | `compiler.target.wasm32.isel` | 1241 | T699l | connect or remove (see task) |
| `compiler/target/x64/mod.ax` | `compiler.target.x64` | 889 | T699l | connect or remove (see task) |
| `compiler/target/x64/pic/mod.ax` | `compiler.target.x64.pic` | 197 | T699l | connect or remove (see task) |
| `compiler/test_runner/mod.ax` | `compiler.test_runner` | 1288 | T822 | connect or remove (see task) |
| `compiler/traits/mod.ax` | `compiler.traits` | 53 | T798g | connect or remove (see task) |
| `compiler/typeck/mod.ax` | `compiler.typeck` | 9 | T798g | connect or remove (see task) |
| `compiler/typeck_traits/mod.ax` | `compiler.typeck_traits` | 8 | T798g | connect or remove (see task) |
| `compiler/types/mod.ax` | `compiler.types` | 317 | T798g | connect or remove (see task) |
| `compiler/types/specialize.ax` | `compiler.types.specialize` | 281 | T798f | connect or remove (see task) |
| `compiler/verify/mod.ax` | `compiler.verify` | 20 | T798g | connect or remove (see task) |
| `compiler/verify/pass_contracts/mod.ax` | `compiler.verify.pass_contracts` | 2509 | T798f | connect or remove (see task) |
| `compiler/verify/translation_val/mod.ax` | `compiler.verify.translation_val` | 1609 | T798f | connect or remove (see task) |

## Accept note
`taskctl.py changes T798d` stages exactly the files below; it refuses only the two deleted `_workspaces/tasks/todo/T798{a,d}-*.md` board moves (T798d is this task moving to doing/done, T798a is another running task). Accept with `--allow-unlisted` so T798a's board move is not swept into this commit. The snapshot does not copy lock-only files (`.github/workflows/ci.yml`, `spec/ROADMAP.md`); they are listed below and must be staged by accept.

## Files changed
- tools/reachcheck.py
- tools/reachcheck.allow
- tests/tools/reachcheck/driver.py
- tests/tools/reachcheck/duplicate_and_malformed.test
- tests/tools/reachcheck/finished_task.test
- tests/tools/reachcheck/healthy.test
- tests/tools/reachcheck/stale_entry.test
- tests/tools/reachcheck/tree_is_owned.test
- tests/tools/reachcheck/unknown_task.test
- tests/tools/reachcheck/unresolved_import.test
- tests/tools/reachcheck/unused_module.test
- _workspaces/tasks/todo/T699l-connect-aarch64-riscv-wasm-backends.md
- _workspaces/tasks/todo/T798e-connect-query-incremental-parallel.md
- _workspaces/tasks/todo/T798f-connect-abi-link-verify-modules.md
- _workspaces/tasks/todo/T798g-wire-or-remove-facade-modules.md
- _workspaces/tasks/todo/T821-connect-fmt-command.md
- _workspaces/tasks/todo/T822-connect-test-command.md
- _workspaces/tasks/todo/T823-connect-explain-command.md
- _workspaces/tasks/todo/T824-connect-lsp-command.md
- _workspaces/tasks/todo/T825-connect-doc-command.md
- _workspaces/tasks/todo/T826-connect-refactor-query-commands.md
- _workspaces/tasks/todo/T882-connect-pkg-workspace-sdk-commands.md
- _workspaces/tasks/todo/T318a-p18-gate-again-compiler-architecture.md
- _workspaces/tasks/todo/T319a-p19-gate-again-developer-tooling.md
- _workspaces/tasks/todo/T320-phase-p20-gate-build-system-package-ecosystem.md
- .github/workflows/ci.yml
- spec/ROADMAP.md
- _workspaces/reports/T798d-report.md

STATUS: COMPLETE round=0
