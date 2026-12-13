# T514k QA

## Round 0

### Checks performed & evidence

1. **Report & change-set audit**
   - `_workspaces/reports/T514k-report.md` ends with `STATUS: COMPLETE round=0`.
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514k`: clean (14 staged entries, 0 `REFUSED` lines).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
   - Diff review of `std/alloc/box.ax`: all `Box` signatures and constructor literals (`impl<T> Drop for Box<T>`, `box_new<T>`, `box_into_raw<T>`, `box_from_raw<T>`, `box_as_ptr<T>`, `box_as_mut_ptr<T>`) are parameterized with `<T>`. Independent grep of `std/` and `compiler/` confirmed no callers relied on bare `Box`.
   - Locked `tests/std/alloc/qa_box.ax` and `tests/std/alloc/qa_vec_box.ax` were left untouched (self-contained local `Box<T>`) and pass as-is.
   - T514b tests in `tests/run/global_allocator/` (`box_drop_before_dealloc.ax`, `counting_box_vec_string.ax`) and `tests/std/global_alloc_dispatch/` (`freestanding_box_vec.ax`, `ui_box_without_global_allocator.ax`) were switched to `box_new<T>(...)` per the T514b QA note.

2. **Snapshot compiler build (`build-snap-T514k`, HEAD `7793ff34` + T514k + QA test)**
   - Note: `build-snap-T514k/build/axiomc2.exe` was initially stale (built before HEAD `7793ff34`, causing `driver/std_loader_determinism/determinism.test` to fail before rebuild). Rebuilt inside the snapshot via:
     `python tools/build_axiomc.py --out build --stage 2`
   - Result: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8c6029d0b1365d97658f2960806739af15f2ca6ba6153ac91f395e51048ee908`, `STAGE0-GUARD OK`.

3. **Per-task gate (`tools/taskgate.py`)**
   - Command (inside `build-snap-T514k`):
     `python tools/taskgate.py --task T514k --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out _workspaces/artifacts/taskgate-T514k.json`
   - Result: `TASKGATE T514k exit=0`

### taskgate T514k (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T514k`, HEAD `7793ff349977`, compiler `D:/projects/compiler/new lang/build-snap-T514k/build/axiomc2.exe`, `-j 2`
- change set: 14 file(s) (working tree of build-snap-T514k vs HEAD)
  - `_workspaces/reports/T514k-qa.md`
  - `_workspaces/reports/T514k-report.md`
  - `std/alloc/box.ax`
  - `tests/run/box_typed/box_drop_order.ax`
  - `tests/run/box_typed/box_into_from_raw.ax`
  - `tests/run/box_typed/box_moved_no_drop.ax`
  - `tests/run/box_typed/box_nested_drop.ax`
  - `tests/run/box_typed/box_no_box_dll_import.test`
  - `tests/run/box_typed/box_no_box_dll_import_oracle.py`
  - `tests/run/box_typed/qa_box_hosted_edges.ax`
  - `tests/run/global_allocator/box_drop_before_dealloc.ax`
  - `tests/run/global_allocator/counting_box_vec_string.ax`
  - `tests/std/global_alloc_dispatch/freestanding_box_vec.ax`
  - `tests/std/global_alloc_dispatch/ui_box_without_global_allocator.ax`
- planned: 462 ids (own 13, affected 427, smoke 35; deduplicated), 57 under selfhost/; ETA <= 2h03m at -j 2
- wall time: 4916.2 s (axtest 4859.8 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 13 | 33 | 33 | 0 | 0 | 0 | 0 |
| affected | 427 | 1107 | 1106 | 0 | 1 | 0 | 0 |
| smoke | 35 | 58 | 58 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 462 | 1165 | 1164 | 0 | 1 | 0 | 0 |

Skipped (1):
- requires axiom0-internal (excluded for this compiler): `selfhost/drop/drop_oracle.test` []

Counts per group:
- `abi`: 1, `build_native`: 1, `conformance`: 46, `diff`: 2, `driver`: 19, `encode`: 1, `examples`: 3, `ffi`: 1, `fuzz`: 1, `hir`: 1, `inspect`: 1, `lex`: 1, `link`: 8, `link2`: 1, `lir`: 2, `mc`: 1, `mir`: 4, `modules`: 12, `obj`: 1, `opt`: 1, `opt2`: 1, `parse`: 1, `perf`: 5, `programs`: 1, `resolve`: 1, `run`: 109, `selfhost`: 57, `std`: 151, `tools`: 1, `typeck`: 4, `ui`: 21, `unit`: 1, `verify`: 1 (0 failing across all groups).

- Affected-set derivation: `tools/axtest_affected.py` selected all tests referencing `std.alloc.box`, transitive `std/` dependents (`Drop`, `std.alloc`, `std.sync`, `std.text.string`, `std.mem`, etc.), `cache-inputs: std` tests, and changed test files; unmatched changed files: none.
- Smoke: seed=`1237204370`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 32 per-group picks.
- Cache: `CACHED 0, miss 46, uncacheable 405, stored 33, dep_source exact, verification sample seed=1952697572 n=11 of 11 hits, mismatch none, rejected {}, producer snapshot`.
- `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`.
- `Baseline: BASELINE OK`, `Failing ids: none`.
- `archcheck: clean (exit 0) archcheck: 270 files scanned, 0 violations`.
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 27 s`.

4. **Explicit acceptance-criteria suites**
   - Command (inside `build-snap-T514k`):
     `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --filter run/box_typed --filter run/global_allocator --filter std/global_alloc_dispatch --filter std/alloc/qa_box --filter std/alloc/qa_vec_box --filter run/drop_in_place_glue --filter conformance/p15/e15_2_alias_escape --filter bundles_current`
   - Result: `TOTAL 116 PASS 116 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
   - PE32+ import-table check (`run/box_typed/box_no_box_dll_import.test`): verified no `Box.dll` import or `box.dll` bytes in native `-O0` and `-O1` images for `box_drop_order.ax` and `box_nested_drop.ax`.

5. **Native-evidence spot-proof (Gate protocol §4a)**
   - In `build-snap-T514k` only, mutated `tests/run/box_typed/box_drop_order.ax` expected stdout (`drop 7\ndealloc 1` -> `drop 999\ndealloc 1`) and ran:
     `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter run/box_typed/box_drop_order`
   - Mutated result: `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all failed at byte 21 with `expected: \ndrop 999\ndealloc 1` vs `actual: \ndrop 7\ndealloc 1`).
   - Restored file and re-ran: `TOTAL 3 PASS 3 FAIL 0` (`WEAK-NATIVE 0`).

6. **Adversarial boundary test (Gate protocol §5)**
   - Added `tests/run/box_typed/qa_box_hosted_edges.ax` covering hosted default allocator (no `@global_allocator`), LIFO drop order, transitive drop through a struct field holding `Box<Noisy>`, null `box_from_raw<Noisy>(0)` guard, non-Drop primitive `Box<i32>`, and conditional move vs scope drop. Passed in `interp`, `native`, and `native-O1` (`WEAK-NATIVE 0`).

### Findings
none

## Files changed
- tests/run/box_typed/qa_box_hosted_edges.ax

VERDICT: PASS round=0
