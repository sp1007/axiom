# T528d QA Report

## Round 0

### Checks performed
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T528d` (from repo root): exit 0, no `REFUSED` lines, 9 staged files matching `_workspaces/reports/T528d-report.md` (`## Files changed`).
- Snapshot check: `build-snap-T528d/` at HEAD `e9166ed156f1` with exactly T528d's 9 changed files (`M` × 6, `??` × 3).
- Full `taskgate.py` in `build-snap-T528d/`:
  `python tools/taskgate.py --task T528d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "d:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T528d.json"`
  - Planned: 227 ids (own 17, affected 196, smoke 37; deduplicated), 12 under `selfhost/`
  - Wall time: 496.9 s (axtest 480.6 s)
  - Counts: `TOTAL 381 PASS 372 FAIL 5 SKIP 4 XFAIL 0` (exit 1)
  - Skipped (4, `requires axiom0-internal`): `link/link.test`, `link/local_symbols/local_symbols.test`, `link/local_symbols/qa_static_not_global.test`, `obj/cdriver_coff.test`
  - `own`: 17 ids, 21 results, 21 PASS, 0 FAIL
  - `smoke`: 37 ids, 58 results, 58 PASS, 0 FAIL
  - `affected`: 196 ids, 333 results, 324 PASS, 5 FAIL, 4 SKIP
  - `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`
  - `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
  - `smoke-check (tests/smoke.list): OK; est. worst-case draw 49 s`
  - `memgate: PASS (exit 0, 7.0 s, milestone M2)`
  - Cache: `CACHED 0, miss 101, uncacheable 126, stored 73, dep_source exact, mismatch none`
  - `NEW FAILURES: link/dll/gnu_ld_run.test link/freestanding/freestanding_image.test selfhost/driver/qa_driver_full_interp.ax selfhost/driver/qa_driver_full_native.ax`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in `build-snap-T528d/`): exit 0, `HARNESS OK` (1 pre-existing WARN about optional `guard.py` hook).
- `memgate` table (from taskgate output):

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.5 (-8.7 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.1 (-3.9 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.6 (-2.4 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.1 (-15.3 %) | rss_mb<=192 | PASS |

### Acceptance criteria verification
1. **W^X check (ADR-0065 D6)** — PASS
   - `link/fixed_addr_image/link_hygiene.test` PASS (`0.6s`).
   - Same-page pinned `fn` + `static mut` fails in PE with `AX_LINK_AT_UNPLACEABLE` and help mentioning different pages and `--format bin`; succeeds with `--format bin` with expected bytes.
   - Independently ran `objdump -h` on split-page PE (`0x1_4100_0000` `fn` + `0x1_4100_1000` `static mut`):
     - `.text` (`0000000140001000`): `CONTENTS, ALLOC, LOAD, READONLY, CODE`
     - `.rdata` (`0000000140002000`): `CONTENTS, ALLOC, LOAD, READONLY, DATA`
     - `.at.text` (`0000000141000000`): `CONTENTS, ALLOC, LOAD, READONLY, CODE`
     - `.at.data` (`0000000141001000`): `CONTENTS, ALLOC, LOAD, DATA`
     - No section has both `CODE`/`EXECUTE` and write permission.
2. **Structured `AX_LINK_AT_OVERLAP`** — PASS
   - `link_hygiene.test` PASS: `--json` output carries `data.symbol_a`, `data.symbol_b`, `data.address` (`"0x8001001"`), and text output prints `AX_LINK_AT_OVERLAP` exactly once.
3. **COFF relocation `VirtualAddress` for pinned sections** — PASS
   - `link_hygiene.test` PASS: relinked `.obj` matches direct build section bytes from `helper` onward; unpinned sections keep `VirtualAddress == 0`.
   - Independently ran `objdump -dr` on `--emit obj` with pinned `caller` calling `helper`:
     ```
     800101b: e8 00 00 00 00  call   8001020 <caller+0x20>
              800101c: IMAGE_REL_AMD64_REL32 helper+0x8001000
     ```
4. **`--format` in usage text without breaking `axiom0 help` parity** — **FAIL** (Finding 1 below).
5. **Unfixed HEAD comparison** — PASS
   - `python build-snap-T528d/tests/link/fixed_addr_image/link_hygiene_oracle.py _workspaces/artifacts/compiler-cache/axiomc2_O1_fe1d8dec7985d244.exe` -> exit 1 (`LINK-HYGIENE failed: 10`: W+X same-page PE passed with `rc=0`, `AX_LINK_AT_OVERLAP` had empty `data {}` and printed the code twice, COFF reloc `VirtualAddress` was `0x1c` instead of `0x800101c`, and `--format` was absent from `help`).

### Findings

1. **FAIL — `compiler/driver/pipeline.ax:2030,2039,2049` breaks `selfhost/driver/qa_driver_full_interp.ax` and `selfhost/driver/qa_driver_full_native.ax` (`qa_driver_commands_a`)**
   - **Expected**: `taskgate.py` passes with no new failures outside `_workspaces/baseline-failures.txt`; `--format` appears in usage text without breaking `axiom0 help` parity tests.
   - **Actual**:
     - `selfhost/driver/qa_driver_full_interp.ax [interp] FAIL (78.2s)`: `FAIL qa_driver_commands_a`
     - `selfhost/driver/qa_driver_full_native.ax [native] FAIL (139.0s)`: `FAIL qa_driver_commands_a`
     - `selfhost/driver/qa_driver_full_native.ax [native-O1] FAIL (131.2s)`: `FAIL qa_driver_commands_a`
   - **Root cause**: `driver_run_args` in `compiler/driver/pipeline.ax` calls `driver_append_format_usage` on `cmd == CMD_HELP`, `argc < 2 || cmd == CMD_NONE`, and `cmd != CMD_BUILD && format_kind != FORMAT_DEFAULT`. Although `driver_format_usage` itself was left byte-identical, the regenerated selfhost bundles (`tests/selfhost/driver/qa_driver_full_interp.ax`, `qa_driver_full_native.ax`) call `driver_run_args` directly and compare the output byte-for-byte against the frozen 458-byte `axiom0` help blob (`BLOB_OFFS[17]`, `BLOB_LENS[17] == 458` at line 257539 of `qa_driver_full_native.ax`).
   - **Repro**: Inside `build-snap-T528d/`:
     `python tools/taskgate.py --task T528d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache"`
     (Note: running `qa_driver_full_native.ax` from `build-snap-T528d/` with the unfixed HEAD cached compiler `axiomc2_O1_fe1d8dec7985d244.exe` also fails because the snapshot's regenerated bundle itself embeds T528d's `driver_append_format_usage` calls at lines 235502, 240862, 242774, 242783, 242792.)
   - **Fix direction**: Either keep `driver_run_args` matching the frozen `axiom0` output and append the `--format` help line only at the outer `axiomc` CLI entrypoint, or have the architect widen `paths:`/`locks:` to update the `qa_driver_commands_a` parity oracle if `driver_run_args` is intentionally diverging from `axiom0`.

### Pre-existing failures (not caused by T528d)
- `link/freestanding/freestanding_image.test`: Verified identical failure on unfixed HEAD cached compiler (`axiomc2_O1_fe1d8dec7985d244.exe`) via `tests/link/freestanding/freestanding_image_oracle.py`: `FREESTANDING-IMAGE-ORACLE FAIL: function halt_forever not found in objdump -d output`.
- `link/dll/gnu_ld_run.test` (208.5s): Failed on `closure_capture/*.ax` with `AX_MOVE_USE_AFTER_MOVE`, unrelated to T528d's linker/COFF/driver changes.

### Files changed
(None — no adversarial tests added in round 0; existing `link_hygiene.test` + `taskgate.py` already caught Finding 1.)

VERDICT: FAIL round=0


## Round 1

### Checks performed
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T528d` (from repo root): exit 0, 0 `REFUSED` lines, 10 staged entries matching `_workspaces/reports/T528d-report.md` + `T528d-qa.md`.
- Snapshot check (`build-snap-T528d/`): HEAD `e9166ed1` + T528d's Round 1 changes (`M` × 6, `??` × 4 incl. reports).
- Round 1 diff check (`git -C build-snap-T528d diff compiler/driver/pipeline.ax`): `driver_run_args_impl(..., show_format_help: bool)` cleanly separates `driver_run_args` (`false`, preserving frozen `axiom0` help parity) from `driver_main` (`true`, appending `--format` usage text).
- CLI usage check (`build-snap-T528d/build/axiomc2.exe`):
  - `axiomc2.exe help`: exit 0, contains `--format <fmt>  output image format (pe, bin)`.
  - `axiomc2.exe --help`: exit 0, contains `--format <fmt>  output image format (pe, bin)`.
- Full `taskgate.py` in `build-snap-T528d/`:
  `python tools/taskgate.py --task T528d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "d:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T528d-r1.json"`
  - Planned: 228 ids (own 17, affected 196, smoke 38; deduplicated), 12 under `selfhost/`
  - Wall time: 569.9 s
  - Counts: `TOTAL 384 PASS 378 FAIL 2 SKIP 4 XFAIL 0`
  - Skipped (4, `requires axiom0-internal`): `link/link.test`, `link/local_symbols/local_symbols.test`, `link/local_symbols/qa_static_not_global.test`, `obj/cdriver_coff.test`
  - `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`
  - `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
  - `smoke-check (tests/smoke.list): OK; est. worst-case draw 56 s`
  - `memgate: PASS (exit 0, 7.4 s, milestone M2)`
  - Cache: `CACHED 0, miss 102, uncacheable 126, stored 77, dep_source exact, mismatch none`
  - `NEW FAILURES: link/dll/gnu_ld_run.test link/freestanding/freestanding_image.test` (both verified pre-existing on unfixed HEAD below)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in `build-snap-T528d/`): exit 0, `HARNESS OK` (1 pre-existing WARN about optional `guard.py` hook).
- `memgate` table (from taskgate output):

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.5 (-8.7 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.0 (-4.1 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.7 (-2.2 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.1 (-15.3 %) | rss_mb<=192 | PASS |

### Round 0 Finding 1 verification
- **FIXED**:
  - `selfhost/driver/qa_driver_full_interp.ax`: **PASS** (103.7s)
  - `selfhost/driver/qa_driver_full_native.ax` (`[native]`, `[native-O1]`): **PASS** (310.4s)
  - `link/fixed_addr_image/link_hygiene.test`: **PASS** (0.6s)
  - `axiomc2.exe help` and `axiomc2.exe --help`: both print `--format <fmt>  output image format (pe, bin)`.
- `FIXED-POINT (O1) OK` recorded in `_workspaces/reports/T528d-report.md`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 53cbb8dec822dcb6c218534876041d167e5561c3b2966e7ac8606eb8cf366ab2 (9814528 bytes)`.

### Pre-existing failures (not caused by T528d)
- `link/freestanding/freestanding_image.test` (1.0s): Verified identical failure on unfixed HEAD cached compiler (`axiomc2_O1_fe1d8dec7985d244.exe`) in Round 0.
- `link/dll/gnu_ld_run.test` (234.8s): 1/1726 test failed (`array_move/async_valid_moves.ax:79:13`: `error[AX_ASYNC_VIEW_ACROSS_AWAIT]: view cannot be held across an .await suspension point`). Verified identical failure on unfixed HEAD cached compiler:
  `axiomc2_O1_fe1d8dec7985d244.exe build -o $env:TEMP\t528d_async_check.exe build-snap-T528d\tests\run\array_move\async_valid_moves.ax` -> `HEAD_EXIT=1`, exact same diagnostic.

### Findings
None.

### Files changed
(None)

VERDICT: PASS round=1