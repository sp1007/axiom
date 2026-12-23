# T558f report — derive field rule: `SectionId`, `MirLocalId`, `Fingerprint128` are `Copy`

## Cause per type
Since T558 (ADR-0066 D1) `@derive(Copy)` requires every member to be `Copy`. A plain struct is not `Copy` without the derive (the only exception is the
`dc_is_bootstrap_copy_pod` name list, which T558c retires). Three `Drop`-free integer wrappers were stored in derived structs without it. Fix: `@derive(Copy)` on each.

| Type | Declared in | Stored by (`@derive(Copy)` structs, in the modules that failed) |
|---|---|---|
| `SectionId` (`u32`) | `compiler/obj/coff.ax` | `link/gc_icf`: `SectionRelocEdge`, `SectionNode`, `IcfRecord` |
| `MirLocalId` (`u32`) | `compiler/mir/mir.ax` | `opt/slp`: `SlpMemAccess`, `SlpNode`; `opt/vectorize`: `LoopVecReduction` |
| `Fingerprint128` (two `u64`) | `compiler/verify/pass_contracts/mod.ax` | `verify/translation_val`: `TranslationWitness` |

Decision: derive on the type, not an addition to the bootstrap name list (that file is outside `paths` and the list is being removed). The change only relaxes
ownership: values of these types are now copied, none has a `Drop`. No file outside `paths` needed an edit and no new error appears outside them.

## Modules checked
All 94 modules under `compiler/` that are not in the axiomc bundle (`FULL_MODULES + T085_MODULES`), each assembled with its dependency closure by
`bundle_common.assemble_compiler_modules` and run through `check` on an export of HEAD (compiler of HEAD plus T528b's `mir/builder.ax`).
- Before the fix 6 failed, all with only `AX_DERIVE_FIELD_BOUND`: `driver.perf_telemetry` (7), `link.gc_icf` (7), `lir.vec_lower` (5), `opt.slp` (5),
  `opt.vectorize` (1), `verify.translation_val` (2). The other 88 passed.
- After the fix all 6 pass `check` with no error.

Checked: abi.compat_diff, abi.fingerprint, abi.stability, ai_query, artifact.axmi, artifact.container, build.cache, build.graph, build.manifest, build.repro, build.sandbox, build.workspace, component.interface, component.verify, diag, diag.explain, diag.ux2, docgen, driver.abi_cmd, driver.ctm_cache, driver.doc_cmd, driver.explain_cmd, driver.fmt_cmd, driver.lsp_cmd, driver.perf_telemetry, driver.pkg_cmd, driver.query_cmd, driver.refactor_cmd, driver.registry_cmd, driver.sdk_cmd, driver.test_cmd, driver.trust_cmd, driver.workspace_cmd, elf, elf.image, elf.start, fmt.cst, fmt.printer, fmt.verify, hir, incremental.cache, incremental.fingerprint, kernel, kernel.dynarray, kernel_source_diag, lex, lexer, link.gc, link.gc_icf, lir.vec_lower, lsp.handlers, lsp.protocol, lsp.vfs, opt.alias, opt.bce, opt.bisect, opt.devirt, opt.effects, opt.escape, opt.inline, opt.ipa, opt.loop_xform, opt.loops, opt.lto, opt.memopt, opt.passmgr, opt.pgo, opt.scalar, opt.slp, opt.sroa, opt.vectorize, parallel.codegen, parallel.scheduler, parser, pkg.distribution, pkg.resolver, pkg.semver, query.db, query.engine, refactor.code_actions, refactor.transforms, refactor.vcs, refactor.vcs.diff, refactor.vcs.merge, refactor.vcs.patch, resolve, resolve_hir, sdk.sysroot, sdk.toolchain, source, test_runner, types.specialize, verify.pass_contracts, verify.translation_val.

## Results
- Snapshot `build-snap-T558f` (HEAD d37afba + the 4 files below). `python tools/build_axiomc.py`: `FIXED-POINT (O1) OK`,
  sha256 `9f4de2b00254d763e78f0a619824868a1c581b5f4876fa892862857db38ac7bc`.
- The eleven ids, `-j 2`, new `axiomc2.exe`, expectations unchanged: `TOTAL 11 PASS 11 FAIL 0 SKIP 0 XFAIL 0`:
  - `run/opt_pgo_gc/opt_pgo_gc_engine.test` PASS
  - `conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.test` PASS
  - `run/translation_val/translation_val_engine.test` PASS
  - `run/opt_alias/qa_t545_strict_interp.test` PASS
  - `run/perf_contract/perf_contract_engine.test` PASS
  - `run/opt_slp_vec/opt_slp_vec_engine.test` PASS
  - `run/opt_loop_vec/opt_loop_vec_engine.test` PASS
  - `opt/optir_verify_bounds/strict_probe_pgo_gc.test` PASS
  - `conformance/p18/e18_5_pass_contracts/e18_5_conformance.test` PASS
  - `conformance/p15/e15_7_perf_contract/e15_7_conformance.test` PASS
  - `conformance/p15/e15_5_autovec/e15_5_conformance.test` PASS
- Their eleven lines are removed from `_workspaces/baseline-failures.txt`; the comment lines and all other ids are kept.

## Task gate
`python tools/taskgate.py --task T558f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` in `build-snap-T558f`: exit 0.
- 612 ids (own 15, affected 563, smoke 38; 27 under selfhost/): `TOTAL 1135 PASS 1128 FAIL 0 SKIP 6 XFAIL 1`, wall 2149.7 s. The 6 skips are `axiom0-internal`.
- Failing ids: none; `BASELINE OK`. archcheck clean (286 files, 0 violations); smoke-check OK; `MEMGATE PASS` (5 workloads, milestone M2).
- WEAK-NATIVE: 18 in the run, 0 in the task's own or changed tests. Cache: 0 hits, no mismatch. Unmatched changed files: none.
- 23 selfhost ids are deferred by `taskgate` to the periodic full run.
- Log and JSON: `build-snap-T558f/_workspaces/artifacts/taskgate-T558f.json`.

## Files changed
- compiler/obj/coff.ax
- compiler/mir/mir.ax
- compiler/verify/pass_contracts/mod.ax
- _workspaces/baseline-failures.txt
- _workspaces/reports/T558f-report.md

STATUS: COMPLETE round=0
