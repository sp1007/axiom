# T514j QA

## Round 0

### 1. Hygiene, Scope, and Freeze Checks
- Report check: `_workspaces/reports/T514j-report.md` ends with `STATUS: COMPLETE round=0` and lists all 9 changed files plus the 11 replaced raw-text scans.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514j`: exit 0, 0 `REFUSED` lines (stages `_workspaces/reports/T514j-qa.md`, `_workspaces/reports/T514j-report.md`, `compiler/driver/pipeline.ax`, 4 files under `tests/driver/std_loader_determinism/`, and 6 files under `tests/link/freestanding_reachability/`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0; `bootstrap/axiom0` untouched).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T514j`: `SNAP=0`, `bundles regenerated in build-snap-T514j: 47 generator(s), 163 file(s), 37.6s`.
- Stage-3 fixed-point verification in `build-snap-T514j/build/`: `axiomc2.exe`, `axiomc3.exe`, `axiomc2_O1.exe`, and `axiomc3_O1.exe` all have identical SHA-256 `8C6029D0B1365D97658F2960806739AF15F2CA6BA6153AC91F395E51048EE908` (all newer than `compiler/driver/pipeline.ax`).
- `archcheck.py`: `archcheck: 270 files scanned, 0 violations` (exit 0).

### 2. Code & Acceptance Audit (`compiler/driver/pipeline.ax` and tests)
- **Loader token-scan audit**:
  - `PipeTokCache` / `PipeCodeToks` lexes each source file once via `compiler.lex.scanner.ax_lex_into` (no second hand-written comment/string skipper; nested `/* ... */`, raw strings, byte strings, char literals, and escapes are handled by the real lexer per SPEC-01) and frees its arena via `pipe_tc_free` at the end of `pipeline_stage_source`.
  - Verified all raw-text loader scans (`sv_contains_host_str`, `pipe_sv_contains_ident`, `pipe_text_uses_atomic`, `pipe_scan_next_tok`, line-based `pipe_collect_module_headers` / `pipe_next_std_use` / `pipe_collect_host_defs` / `pipe_collect_host_uses`, prelude `poll` probe, and transitive std scans) are replaced with `PipeCodeToks` scans. Remaining calls to `pipe_sv_contains_bytes` in `pipeline.ax` are only on target triple (`dopts.target` vs `"windows"`), already-lexed dotted code paths (`pipe_ct_path_contains`), and already-lexed word/label tokens (`pipe_ct_mentions_host`).
- **Emission marker audit**:
  - `pipe_const_names_symbol(ti, c)` requires `c.kind == MIR_CONST_FN && !pipe_const_is_type_arg_builtin(ti, c)`.
  - `pipe_std_sym_mark_op` gates `pipe_std_sym_mark_val(..., op.constant.sym.v)` on `pipe_const_names_symbol`, ensuring no non-function `MirConst` carrying a `TypeId` in `sym` can be read as a `SymbolId`.
- **Tests audit**:
  - `tests/driver/std_loader_determinism/{determinism.test,determinism_oracle.py}`: covers 3 programs (`hosted_print`, `atomic_user`, `freestanding_start`) × 6 variants (`base`, `line`, `line0`, `block`, `block0`, `literal`), verifying identical `--dep-file` loaded/probed std sets across all variants and byte-identical `--emit obj` across comment vs blank-twin variants; pre-fix failure on all 3 programs is documented in the report.
  - `tests/link/freestanding_reachability/{alloc_box_vec_in_drop,foreign_box_layout_free_order,foreign_box_layout_two_owners}.ax`: tightened with `use std.future.trace_poll` and 200-type `needs_drop<T>` / `size_of<T>` sweeps; `marker_fn_const_only_sweep.ax` added (400-type sweep over `size_of<T>`, `needs_drop<T>`, and pointer `+`, registered in `reachability_oracle.py`); obsolete header warning removed from `foreign_box_drop_repro.ax`.

### 3. Native-Evidence Check & Spot-Proof (Step 4a)
- Every added/touched `.ax` run test (`alloc_box_vec_in_drop.ax`, `foreign_box_drop_repro.ax`, `foreign_box_layout_free_order.ax`, `foreign_box_layout_two_owners.ax`, `marker_fn_const_only_sweep.ax`, `qa_lexer_seam_boundaries.ax`, `qa_freestanding_literals_no_host.ax`) executes in `modes: interp native` with `exit: 42` (observable non-zero exit code). `taskgate` reported `WEAK-NATIVE: 0`.
- **Live mutation spot-proof** (inside `build-snap-T514j` only, restored immediately after):
  - Mutated `// exit: 42` → `// exit: 99` in `tests/link/freestanding_reachability/marker_fn_const_only_sweep.ax` and ran `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache --filter marker_fn_const_only_sweep`:
    - `FAIL link/freestanding_reachability/marker_fn_const_only_sweep.ax [interp]: exit code 42, expected 99`
    - `FAIL link/freestanding_reachability/marker_fn_const_only_sweep.ax [native]: exit code 42, expected 99`
    - `FAIL link/freestanding_reachability/marker_fn_const_only_sweep.ax [native-O1]: exit code 42, expected 99`
    - `TOTAL 3 PASS 0 FAIL 3 SKIP 0 XFAIL 0` (`MUTATED_RC= 1`); file restored cleanly.

### 4. Boundary Cross-Check — Adversarial Tests Added (Step 5)
Added two adversarial boundary tests under `tests/driver/std_loader_determinism/`:
1. `tests/driver/std_loader_determinism/qa_lexer_seam_boundaries.ax` (`modes: interp native`, `exit: 42`): exercises inner/outer doc comments (`//!`, `///`) containing `module std.sync.atomic`, `module std.core.cmp`, `use std.collections.hash_map`, and `host.print`; string literal `"/*"` (unclosed block comment opener), escaped-quote string, byte string `b"..."`, and raw string `r"..."`; plus non-contiguous `use` paths split by spaces and inline block comments (`use std /* c1 */ . core /* c2 */ . cmp . Ordering as CmpOrdering`, `use std . sync /* c3 */ . atomic . AtomicU32`) to exercise the non-contiguous reconstruction branch of `pipe_ct_path`.
2. `tests/driver/std_loader_determinism/qa_freestanding_literals_no_host.ax` (`modes: interp native`, `--profile freestanding`, `exit: 42`): places `host.print`, `fn __ax_host_print`, `use std.future.trace_poll`, `use std.collections.hash_map`, `AtomicU32`, and `fence(` inside `//!`, `///`, nested `/* ... */`, escaped strings, `"/*"`, `b"..."`, and `r"..."` in a freestanding `@entry _start` image; verified zero-import link, exit 42 in both modes, and `--dep-file` loads neither `std/core/host.ax` nor `std/sync/atomic.ax` nor `std/collections/hash_map.ax`.

### 5. Per-Task Gate (`taskgate.py`) in `build-snap-T514j`
Command:
`Set-Location "build-snap-T514j"; python -u tools/taskgate.py --task T514j --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T514j-qa.json`

Result (`TASKGATE T514j exit=0`, wall time `1359.4 s`, axtest `1290.5 s`):
- planned: 125 ids (own 14, affected 92, smoke 36; deduplicated), 6 under `selfhost/`

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 14 | 38 | 38 | 0 | 0 | 0 | 0 |
| affected | 92 | 179 | 179 | 0 | 0 | 0 | 15 |
| smoke | 36 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 125 | 233 | 233 | 0 | 0 | 0 | 15 |

- Counts per group: `abi` (1), `build_native` (1), `conformance` (1), `diff` (2), `driver` (37), `encode` (1), `examples` (1), `ffi` (1), `fuzz` (1), `hir` (1), `inspect` (1), `lex` (1), `link` (12), `link2` (1), `lir` (1), `mc` (1), `mir` (1), `modules` (38), `obj` (1), `opt` (1), `opt2` (1), `parse` (1), `perf` (1), `programs` (1), `resolve` (1), `run` (2), `selfhost` (6, including `selfhost/driver/qa_driver_full_native.ax`, `selfhost/driver/qa_driver_full_interp.ax`, `selfhost/driver/qa_driver_light.ax`, `selfhost/driver/bundles_current.test`, `selfhost/obj_link_driver/bundles_current.test`, `selfhost/intrinsics/qa_intrinsic_seams.ax`), `std` (1), `tools` (1), `typeck` (1), `ui` (2), `unit` (1), `verify` (1) — 0 failing in every group.
- Affected-set derivation: `compiler/driver/pipeline.ax` mapped to `tests/driver`, `tests/inspect`, `tests/modules`, `tests/selfhost/driver`, and `selfhost/obj_link_driver/bundles_current.test`; test changes selected `tests/driver/std_loader_determinism/*` and `tests/link/freestanding_reachability/*`; `unmatched changed files: none`; deferred to periodic full run: `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`.
- Smoke: `seed=2344165913`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`.
- Cache: `CACHED 15, miss 33, uncacheable 61, stored 24, dep_source exact, verification sample seed=1287175821 n=20 of 31 hits, mismatch none, rejected {}, producer snapshot`.
- `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`.
- `Baseline: BASELINE OK`, `Failing ids: none`, `archcheck: clean (exit 0) archcheck: 270 files scanned, 0 violations`, `smoke-check (tests/smoke.list): OK`, `axtest: TOTAL 233 PASS 233 FAIL 0 SKIP 0 XFAIL 0 (exit 0)`.

### 6. Additional Acceptance Groups & T134 Canaries in `build-snap-T514j`
Command:
`Set-Location "build-snap-T514j"; python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --filter run/global_allocator/ --filter std/freestanding_core/ --filter std/async/ --filter selfhost/bundles_current.test --filter run/intrinsics/assert_false.ax --filter run/intrinsics/panic_abort.ax --filter ui/intrinsics/unknown_intrinsic.ax`
Result: `TOTAL 232 PASS 232 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`, exit 0).

## Files changed
- tests/driver/std_loader_determinism/qa_lexer_seam_boundaries.ax
- tests/driver/std_loader_determinism/qa_freestanding_literals_no_host.ax

## Findings
none

## Follow-ups
- None beyond the pre-existing `tests/link/dll/gnu_ld_run_oracle.py` freestanding-test skip noted in `T514j-report.md`.

VERDICT: PASS round=0
