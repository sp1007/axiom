# T651t report

Wide compiler affected set green on Linux. All 16 ids from the T799o QA gate are class (a)
windows-only in `tests/windows-only.list`; no (b) cross-targetable id and no (c) Linux defect
was found, and `_workspaces/baseline-failures.txt` is untouched. Windows behaviour is unchanged
by construction (the list is only read on non-Windows hosts); CI after push is the final proof.

## Classification

12 selfhost bundles, mode-scoped `[native]` + `[native-O1]` entries, reason: bundle links
kernel32 (`@link`), which x86_64-linux does not support yet, lifting task T659 — the same
class and wording as T651r/T651s:

- `selfhost/backend/qa_backend_native.ax` — native-only bundle; interp twin
  `qa_backend_interp` still runs.
- `selfhost/drop/qa_drop_all.ax` — native-only bundle; interp twin `qa_own_mir_diff_interp`
  still runs.
- `selfhost/hir/qa_hir_all.ax` — interp leg still runs.
- `selfhost/interp_opt/qa_interp_opt_native.ax` — native-only bundle; interp twin
  `qa_interp_opt_interp` still runs.
- `selfhost/lir/qa_lir_from_ax.ax` — interp leg still runs.
- `selfhost/lir/qa_lir_from_mir_and_seam.ax` — interp leg still runs.
- `selfhost/mir/qa_mir_builder_and_drop.ax` — interp leg still runs.
- `selfhost/mir/qa_mir_text_roundtrip.ax` — interp leg still runs.
- `selfhost/own_mir_verify/qa_own_mir_diff_native.ax` — native-only bundle; interp twin
  `qa_own_mir_diff_interp` still runs.
- `selfhost/typeck_traits/qa_typeck_traits_all.ax` — interp leg still runs.
- `selfhost/types/qa_types_exhaust.ax` — interp leg still runs.
- `selfhost/types/qa_types_layout.ax` — interp leg still runs.

4 `link/` gnu-ld ids, whole-id entries. Hard look taken: GNU ld exists on this Linux host
(binutils 2.42) and gcc too, so the `skip-unless: tool` guards pass — but the oracles are
MinGW-w64 oracles, not host-ld oracles. `gnu_ld_run_oracle.py` requires a MinGW import-library
directory containing `libkernel32.a` (`find_mingw_lib_dirs`), links COFF objects with
`ld -m i386pep --subsystem console ... -lkernel32 -lshell32 -lmsvcrt ...`, and executes the
resulting PE comparing exit code/stdout/stderr with the self-linked PE. The tls oracles link
with `gcc -nostdlib -Wl,-e,axiom_start ... -lkernel32` and run the `.exe`. The Linux host
gcc/ld are ELF-only, there are no MinGW import libraries, and a PE cannot execute here, so
these cannot run on this host; making them run needs a MinGW cross toolchain on the Linux
host (and even then the PE execution leg needs Wine or a Windows host) or a separate ELF
cross-link oracle — recorded as the proposed follow-up in each entry:

- `link/dll/gnu_ld_run.test`
- `link/dll/qa_t431_tls_and_std_reachability_bounds.test`
- `link/dll/rt_tls_and_std_reachability.test`
- `link/gnu_ld_t504/gnu_ld_t504.test`

## Verification (snapshot `build-snap-T651t`, Linux, python3, -j 2)

- The 16 ids directly (`--no-cache`, compiler `build/axiomc2`): TOTAL 42 PASS 8 FAIL 0
  SKIP 34 (filters also matched a few neighbours) — the 8 interp legs pass, the 24 native
  bundle legs and 4 gnu-ld ids skip as windows-only. Before the entries these were the 28
  failing legs of the T799o gate.
- Compiler rebuilt in the snapshot for a current-HEAD gate: stage-3 seeded build
  FIXED-POINT (O1) OK, sha256 `cf0804c5…` (same compiler the T799o QA gate used).
  A first simulated gate with the stale `build/axiomc2` (pre-T799b) had axtest FAIL 0 /
  BASELINE OK but memgate FAIL against the lowered T799b baselines, as expected.
- Simulated wide gate, change set `compiler/mir/builder.ax` + `compiler/types/typeck.ax`,
  compiler `build-T651t/axiomc2`: **exit 0** — planned 559 ids, axtest TOTAL 1001 PASS 901
  FAIL 0 SKIP 100, BASELINE OK, archcheck clean (511 files), smoke-check OK, memgate PASS
  (5 workloads). Some heavy selfhost bundles were deferred to the periodic full run by the
  gate's own rules; those ids are covered by the direct 16-id run above.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
  `harness_check.py` OK, `reqcov.py --strict` COVERAGE OK.

## Files changed
- _workspaces/reports/T651t-report.md
- tests/windows-only.list

STATUS: COMPLETE round=0
