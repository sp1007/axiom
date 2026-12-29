# T651t QA

## Round 0

Gate run by T651t-qa (axiom-architect reviewer) in snapshot `build-snap-T651t` on Linux,
python3, -j 2, compiler `build-T651t/axiomc2` built in the snapshot. Evidence measured
independently, not taken from the report.

### Diff review

`tests/windows-only.list` +29 lines, nothing else; `_workspaces/baseline-failures.txt`
untouched. The 12 selfhost bundles get mode-scoped `[native]`/`[native-O1]` entries only —
no whole-id pattern, no pattern wider than the `@link("kernel32")` reason, lifting task T659
named, same wording as T651r/T651s. The 4 native-only bundles name their interp twins
(`qa_backend_interp`, `qa_own_mir_diff_interp`, `qa_interp_opt_interp`), which exist in the
tree. The 4 gnu-ld ids get whole-id entries with the MinGW reason and a proposed follow-up.

Gnu-ld reason verified against the oracles: `tests/link/dll/gnu_ld_run_oracle.py` has
`find_mingw_lib_dirs` requiring a directory containing `libkernel32.a` and links with
`-m i386pep`; `tests/link/gnu_ld_t504/gnu_ld_t504_oracle.py` likewise. Host has GNU ld 2.42
and gcc (ELF-only), no MinGW import libraries — class (a) is correct, not assumed.

### Direct 16-id run

`axtest.py --no-cache -j 2` over the 16 ids: TOTAL 42 PASS 8 FAIL 0 SKIP 34,
WINDOWS-ONLY skipped 34 — the 8 interp legs pass, the 24 native bundle legs and 4 gnu-ld
ids skip. These were the 28 failing legs of the T799o gate.

### Simulated wide gate

Change set `compiler/mir/builder.ax` + `compiler/types/typeck.ax`:
`taskgate.py --task T651t --changed @file -j 2 --compiler build-T651t/axiomc2` —
**exit 0**. axtest TOTAL 1001 PASS 901 FAIL 0 SKIP 100, BASELINE OK, failing ids none,
archcheck clean (511 files), smoke-check OK, memgate PASS (5 workloads, linux-x86_64;
b2 rss 23.2 ≤ 64, b4 47.3 ≤ 192).

### Mutation

Removed both `qa_hir_all` entries from the snapshot's `tests/windows-only.list` and re-ran
that id: TOTAL 3 PASS 1 FAIL 2 — native and native-O1 fail again with
`AX_TARGET_UNSUPPORTED_OP` on `@link("kernel32")`, interp still passes. List restored
byte-identical (`cmp` clean). The entries are load-bearing, not vacuous.

### Rest

Smoke TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck 511 files, 0 violations.
`harness_check.py` HARNESS OK. `reqcov.py --strict` COVERAGE OK.
`taskctl.py changes T651t` exit 0, no REFUSED.

Windows unchanged by construction (the list is read only on non-Windows hosts); the two CI
jobs after push are the final proof.

## Files changed
- (none in the main tree; QA mutation stayed in the snapshot and was restored)

VERDICT: PASS round=0
