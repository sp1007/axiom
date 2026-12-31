# T559y QA — round 2

Gate in snapshot `build-snap-T559y` (branch `muse`, Linux, python3, `-j 2`):

- `tools/taskgate.py --task T559y -j 2`: exit 0 — axtest TOTAL 311,
  PASS 208, FAIL 0, SKIP 103 (windows-only/axiom0-internal, not PASS),
  BASELINE OK, WEAK-NATIVE 0, archcheck clean (519 files), smoke-check OK.
  Taskgate did not run memgate (change set touches neither `compiler/`
  nor `std/`), so it was run separately.
- `tools/memgate.py --corpus small`: MEMGATE PASS, 5 workloads.
- Smoke (`tools/axtest.py --smoke -j 2`): TOTAL 59, PASS 54, FAIL 0,
  SKIP 5 windows-only, WEAK-NATIVE 0.
- `tools/archcheck.py`: 519 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T559y`: OK.
- `taskctl changes T559y`: exit 0, exactly the 2 files + report.
- `harness_check.py`: 3 pre-existing problems, none from this change
  set (`core.hooksPath=/dev/null` environment; T559y/T559z ci_fix tasks
  have no Acceptance section).

PE cross-compile (the CI failure class): assembled
`opt_inline_tf_probe_bundle.ax` with the oracle's `assemble_probe`
(minimal prelude, `include_std_sys=False`) in the snapshot and built
`axiomc2 build --target x86_64-windows -O0`: exit 0, 20 MB PE importing
`ExitProcess`; the bundle contains exactly one `fn __ax_host_exit`
definition. Regenerated minimal bundles `qa_drop_all.ax` and
`qa_opt_unit.ax` also contain the provider. All
`include_std_sys=False` callers (opt/pass conformance oracles) go
through the same `build_prelude_text`, so the fix covers the whole
class, not one probe.

Mutation: renaming the `__ax_host_exit` definition in a copy of the
assembled bundle makes the PE build fail with exactly the CI error
(`AX_LINK_UNDEFINED_SYMBOL: undefined symbol '__ax_host_exit' ...
(in function 'ax_oom_abort')`, exit 1); the unmutated bundle builds
clean (above), byte-identical original untouched.

Not verified locally: running the 13 probes natively on Windows and
the full hosted subset — CI decides. The link step that failed in CI
run 52909570325 is reproduced and now passes.

## Files changed

- _workspaces/reports/T559y-qa.md

VERDICT: PASS round=2
