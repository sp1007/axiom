# T796 Report — E18.8 Refresh Stage-1 Stub List

## Summary
Refreshed `tests/perf/memory/stage1_stubs.txt` on HEAD `a9737947` (containing T794, T528a, T558a, T558b) using `tools/bootstrap.py --record-stage1-stubs` inside `build-snap-T796/`, and fixed T794-qa N2 in `tools/bootstrap.py` so the reduced stage-1 build records its peak under a separate key (`stage1_axiom0_to_axiomc1-default-reduced`), leaving `stage1_axiom0_to_axiomc1-default` to hold the complete stage-1 peak for the free-memory check before a fallback.

## Stub list refresh
- Seed used: `_workspaces/artifacts/compiler-cache/axiomc2_O1_b8874cb776f8a750.exe` (newest cached `axiomc2_O1` seed compatible with HEAD).
- Command (inside `build-snap-T796/`):
  `python build-snap-T796/tools/bootstrap.py --record-stage1-stubs --seed _workspaces/artifacts/compiler-cache/axiomc2_O1_b8874cb776f8a750.exe --root build-snap-T796 --build-dir build-snap-T796/build --stage0 build-snap-T796/build/axiom0.exe`
- Result: `STAGE1-STUBS WRITTEN: tests/perf/memory/stage1_stubs.txt (2565 functions)`
- Delta vs previous list (2488 -> 2565 functions):
  - Removed (4 now-live functions): `compiler.link.linker pe_write_buf_to_path_bytes`, `compiler.mir.builder mb_parse_char_sv`, `compiler.mir.builder mb_parse_int_sv`, `compiler.mir.builder mb_parse_pat_int`.
  - Added (81 newly unused functions): mostly `compiler.driver.pipeline` overlay/pin helpers, `compiler.interp.oracle` host service helpers, and `compiler.link.linker` pinned-section helpers.

## T794-qa N2 (free-memory check before complete stage-1 fallback)
- Before T796: reduced and complete stage-1 builds shared the same `stage_key` (`stage1_axiom0_to_axiomc1-default`), so a fallback checked free RAM against the lower reduced peak instead of the complete peak.
- Fix in `tools/bootstrap.py` (+6 lines):
  - Added optional `stage_key_suffix=""` to `run_stage_build()` and appended it to `stage_key`.
  - When `args.stage1_bundle == "reduced"` and `stubbed` is non-empty, pass `stage_key_suffix="-reduced"`.
- Verified live:
  - Mocked `run_stage_build` + `run_with_stage1_fallback` (simulating `rc=97` with `stage-1 stub reached #00001`):
    - `stage keys: ['stage1_axiom0_to_axiomc1-default-reduced', 'stage1_axiom0_to_axiomc1-default']`
    - `fallback calls: ['reduced', 'full'] rc: 0`
    - `WARNING: build_axiomc: the reduced stage-1 bundle failed; rebuilding stage 1 from the complete bundle. ...`
  - `_workspaces/artifacts/stage-peaks.json` now records:
    - `stage1_axiom0_to_axiomc1-default-reduced`: `3447717888` bytes (`3288.0 MB`)
    - `stage1_axiom0_to_axiomc1-default`: `4825882624` bytes (`4602.3 MB`)

## Baseline note (`b5_axiom0_stage1`)
- `tests/perf/memory/baseline.json` currently has `b5_axiom0_stage1.rss_mb = 3160.0` (recorded 2026-12-22).
- Measured reduced stage-1 peak on HEAD `a9737947`: `peak_ws=2767.5MB`, `peak_commit=3288.0MB` (within the 3400 MB task target and well below the 4608 MB cap / 4400 MB warn level in `caps.json`).
- `baseline.json` was left unchanged (not lowered, and not raised without `--allow-raise ADR-NNNN`).

## Acceptance verification
- `build_axiomc.py --out build-snap-T796/build --stage 3 --force`:
  - `STAGE1-BUNDLE: reduced (2565 functions stubbed, 10300222 -> 7560565 bytes)`
  - No fallback WARNING.
  - `STAGE1 OK: ... wall=410.83s, peak_ws=2767.5MB, peak_commit=3288.0MB` (≤ 3400 MB)
  - `STAGE2 (O1) OK: ... sha256=41fa91349bf5279b, wall=482.81s, peak_ws=983.6MB, peak_commit=965.8MB`
  - `STAGE3 (O1) OK: ... sha256=41fa91349bf5279b, wall=118.67s, peak_ws=941.1MB, peak_commit=933.7MB`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 41fa91349bf5279b46d47862adae5288a4c8a8cf656f87ec22caa696f1de40d9`
- `bootstrap.run_stage0_smoke_guard` on snapshot `axiomc1.exe` vs `axiomc2.exe` (`O1`):
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
- `axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --no-cache -j 1` (inside `build-snap-T796/`):
  - Fast set (`build/stage1_bundle/stub_mechanism.test`, `build/stage1_bundle/qa_scanner_edges.test`, `selfhost/stage1/qa_stage1_oracle_diff_diag.test`, `selfhost/stage1/qa_t547_post_freeze_edges.test`): `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`
  - `selfhost/stage1/stage1_bootstrap.test`: `PASS` (93.1s)
  - `build/stage1_bundle/reduced_compiler.test`: `PASS` (350.3s, peak 425 MB)
  - `build/stage1_bundle/full_stage1_parity.test`: `PASS` (615.8s, peak 33 MB)
- `memgate.py --corpus small --compiler build/axiomc2.exe` (inside `build-snap-T796/`):
  - `b1_hello_O0`: arenas 0.13 MiB (+1.6%), heap_peak 0.85 MiB (+0.1%), rss 10.7 MB (-7.0%) — PASS
  - `b1_hello_O1`: arenas 0.13 MiB (+1.6%), heap_peak 0.85 MiB (+0.1%), rss 10.9 MB (-6.8%) — PASS
  - `b2_json_fmt_O1`: arenas 13.28 MiB (-0.4%), heap_peak 24.69 MiB (+0.5%), rss 37.4 MB (-3.1%) — PASS
  - `b3_intrinsic_ops_O1`: arenas 17.63 MiB (+0.2%), heap_peak 45.85 MiB (+0.2%), rss 57.8 MB (-2.0%) — PASS
  - `b4_gen_large_O1`: arenas 8.34 MiB (+1.5%), heap_peak 27.40 MiB (+1.7%), rss 51.9 MB (-13.9%) — PASS
  - `MEMGATE PASS (5 workload(s))`
- `archcheck.py` (inside `build-snap-T796/`): `archcheck: 292 files scanned, 0 violations`
- `harness_check.py`: timed out / did not finish within 120s under parallel load; not caused by T796 (`tests/perf/memory/stage1_stubs.txt` and `tools/bootstrap.py` only).
- Per `AGENTS.md`, full `taskgate.py` is left for QA/reviewer.

## Follow-ups
- `_workspaces/baseline-failures.txt` is outside T796's `paths:` (currently owned by T651i), so it was not edited. Remove the `build/stage1_bundle/reduced_compiler.test` line from `_workspaces/baseline-failures.txt` once T651i lands (the test now passes in 350.3s).
- `tests/perf/memory/baseline.json` `b5_axiom0_stage1` (3160.0 MB) was left unchanged because the new measured reduced peak is 3288.0 MB (+4.1%, still ≤ 3400 MB target).

## Round 1 (fix QA Round 0 finding F1)
Re-recorded `tests/perf/memory/stage1_stubs.txt` on HEAD `0ed6219a` (which includes T528e) inside `build-snap-T796/`, leaving `tools/bootstrap.py` (N2 fix, already passed QA) unchanged.

### Re-recording
- Command (inside `build-snap-T796/` on `0ed6219a`):
  `python tools/bootstrap.py --record-stage1-stubs --seed build/axiomc2.exe`
- Result (exit 0, 16m39s): `STAGE1-STUBS WRITTEN: tests/perf/memory/stage1_stubs.txt (2614 functions)` (341 modules; previous Round 0 list was 2565 functions / 335 modules).
- Un-stubbed the previously failing T528e helpers (`lnk_align_up_u64`, `lnk_first_section_rva`, `lnk_loader_accepts`, etc.).
- Copied `build-snap-T796/tests/perf/memory/stage1_stubs.txt` to main tree `tests/perf/memory/stage1_stubs.txt`.

### Round 1 verification
Note: `HEAD` advanced to `2e413504` (T558i) right before `taskctl.py snapshot T796` ran, so the snapshot verification below ran on `2e413504` + T796's files:
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T796`: exit 0 (`HEAD 2e41350 + 4 changed, 0 deleted file(s) of T796`; bundles regenerated: 47 generator(s), 163 file(s), 48.2s).
- `python tools/build_axiomc.py --stage 3 --force --out build` (inside `build-snap-T796/`, exit 0, 13m35s):
  - `STAGE1-BUNDLE: reduced (2614 functions stubbed, 10433054 -> 7654159 bytes)`
  - No fallback WARNING.
  - `STAGE1 OK: ...\build\axiomc1.exe (33488896 bytes, sha256=1bb7a447a79964fa, wall=262.34s, peak_ws=2831.6MB, peak_commit=3339.4MB)` (≤ 3400 MB)
  - `STAGE2 (O1) OK: ...\build\dir_stage2_O1\axiomc2.exe (11175936 bytes, sha256=32e13923ce10032e, wall=418.76s, peak_ws=993.7MB, peak_commit=976.0MB)`
  - `STAGE3 (O1) OK: ...\build\dir_stage3_O1\axiomc3.exe (11175936 bytes, sha256=32e13923ce10032e, wall=128.26s, peak_ws=952.2MB, peak_commit=944.9MB)`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 32e13923ce10032e8cca688fd872c4724e3f171c49c96af636a36716017a7147`
- `bootstrap.run_stage0_smoke_guard(Path('build/axiomc1.exe'), Path('build/axiomc2.exe'), Path('.').resolve(), Path('std').resolve(), 'O1', os.environ.copy())` (inside `build-snap-T796/`):
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)` (`RC: True`)
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --no-cache -j 1 build/stage1_bundle/reduced_compiler.test` (inside `build-snap-T796/`, 5m50s):
  - `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T796`: exit 0, no `REFUSED` lines.

## Round 2 (fix QA Round 1 finding F2)
Fixed QA Round 1 finding F2 in `tools/bootstrap.py` without modifying `tests/perf/memory/stage1_stubs.txt` (already passed QA) or rebuilding `axiomc1`/`axiomc2`.

### Root cause & fix (`tools/bootstrap.py`)
- Previously, Round 0 added a `stage_key_suffix=""` keyword parameter to `run_stage_build()` and unconditionally passed `stage_key_suffix=s1_key_suffix` at the stage-1 call site, breaking existing 10-arg positional mocks in `tools/tests/build_axiomc` (31 failures) and `tests/tools/build_axiomc_fallback/driver.py` (9 failures).
- Fix:
  - Restored `run_stage_build()`'s exact original parameter list and call site (10 positional arguments, zero extra kwargs).
  - Derived the `"-reduced"` peak-key suffix inside `run_stage_build()` itself whenever `stage_label == "stage1_axiom0_to_axiomc1"` and `os.path.basename(bundle_path) == "axiomc_stage1_bundle.ax"`.
  - In `main()`, only write and switch `s1_bundle_path` to `axiomc_stage1_bundle.ax` when `stubbed` is non-empty (when `stubbed` is empty, `s1_bundle_path` stays `axiomc_bundle.ax`, so the complete stage-1 peak key is used).

### Round 2 verification (inside `build-snap-T796/`, refreshed at HEAD `71b1252`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T796`: exit 0 (`HEAD 71b1252 + 4 changed, 0 deleted file(s) of T796`; bundles regenerated: 47 generator(s), 163 file(s), 35.6s).
- `python -m unittest discover -s tools/tests/build_axiomc -p "test_*.py"`: `Ran 106 tests in 18.595s — OK (skipped=5)`, **0 failures**.
- `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 tools/build_axiomc_fallback`: `TOTAL 9 PASS 9 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- T794-qa N2 stage-key verification (`heavy_stage` mock on `run_stage_build` with `axiomc_stage1_bundle.ax` vs `axiomc_bundle.ax`):
  - `STAGE_KEYS: ['stage1_axiom0_to_axiomc1-default-reduced', 'stage1_axiom0_to_axiomc1-default']` — `N2_OK`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T796`: exit 0, 0 `REFUSED` lines.

## Files changed
- tests/perf/memory/stage1_stubs.txt
- tools/bootstrap.py

STATUS: COMPLETE round=2
