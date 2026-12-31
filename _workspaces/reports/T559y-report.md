# T559y — CI still red at T559z (Windows hosted subset)

## Root cause (owner log, run 52909570325)

13 FAIL in the Windows hosted subset, all the same link error:
`AX_LINK_UNDEFINED_SYMBOL: undefined symbol '__ax_host_exit' referenced
by '*_bundle.obj' in section '.text' (in function 'ax_oom_abort')`
(opt/inline_target_features, opt/optir_verify_bounds x2,
run/opt_{alias,escape,loop_vec,passmgr,scalar,slp_vec}_engine,
run/pass_contracts, run/perf_contract, run/specialize,
run/translation_val).

Since T599f, `compiler/kernel/arena.ax` `ax_oom_abort` calls the
`stdio`/`write`/`exit` host intrinsics (`std.core.host`), which lower
to `__ax_host_stdio`/`__ax_host_write`/`__ax_host_exit`. Those are
defined only by `std/sys/windows/io.ax` (on `fs.ax`) and
`std/sys/windows/process.ax`. The failing probes are assembled by
`tests/selfhost/bundle_common.py:build_prelude_text(include_std_sys=False)`,
whose minimal Windows prelude contained only the heap provider stub —
enough before T599f, when the arena called no host intrinsic beyond
heap alloc/free. The driver did not add the missing providers either:
its provider scan (`pipe_collect_host_uses`) looks for `host.<name>`
references, and bundles rewrite the import to `host_intrinsics.<name>`.
Linux never saw it: these tests are in `tests/windows-only.list`
(the bundle prelude `@link`s kernel32), so the Linux leg skips them.

Reproduced exactly on Linux before the fix: assembled
`opt_inline_tf_probe_bundle.ax` via its oracle and cross-compiled
`axiomc build --target x86_64-windows -O0` → exit 1,
`undefined symbol '__ax_host_exit' ... (in function 'ax_oom_abort')`.
Adding only `process.ax` moved the error to `__ax_host_stdio`
(in `oom_write_usize`), confirming io/fs are also required.

## Fix

`tests/selfhost/bundle_common.py`: the minimal Windows prelude
(`include_std_sys=False`) now includes `std/sys/windows/fs.ax`,
`io.ax` and `process.ax` next to the heap stub, with a comment
recording why. No test dropped, no CI list/expectation weakened, no
compiler/std change. Generated bundles are git-ignored build
products; snapshot regeneration picks the new prelude up
(`qa_drop_all.ax`/`qa_opt_unit.ax` now contain `fn __ax_host_exit`).

Round-1 latent fix kept: `tests/build/out_of_memory/check_out_of_memory.py`
no longer imports Unix-only `resource` before its Windows skip and
prints the expected line on Windows (not in the hosted selection;
guard fix only, verified round 1).

## Verification (snapshot build-snap-T559y, Linux, python3, -j 2)

- PE cross-compile of the assembled `opt_inline_tf_probe` bundle
  (`--target x86_64-windows -O0`): exit 0, 20 MB PE, imports
  `ExitProcess`. Before the fix: exit 1, undefined `__ax_host_exit`.
- PE cross-compile of regenerated `tests/selfhost/drop/qa_drop_all.ax`
  (minimal-prelude bundle): exit 0.
- Targeted axtest: `selfhost/{drop,opt,verify}/bundles_current.test`
  PASS, `opt/inline_target_features` + `run/opt_alias/opt_alias_engine`
  windows-only SKIP on Linux (not PASS): TOTAL 5 PASS 3 FAIL 0 SKIP 2,
  WEAK-NATIVE 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only.
- `tools/archcheck.py`: 519 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T559y`: OK.
- `taskctl changes T559y`: exit 0 (after this report lists both files).

Not verified locally: running the 13 probes natively on Windows and
the full hosted subset — CI decides. The PE link step that failed is
reproduced and now passes for two representative minimal bundles.

## Files changed

- tests/selfhost/bundle_common.py
- tests/build/out_of_memory/check_out_of_memory.py
- _workspaces/reports/T559y-report.md

STATUS: COMPLETE round=2
