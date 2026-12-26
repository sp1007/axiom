# T651p QA Report

## Round 0

### Summary
PASS. Windows handle tables (`std/sys/windows/fs.ax`, `std/sys/windows/io.ax`) now live in a single process-local `VirtualAlloc` region at fixed address `0x7A5100000000` protected by an SRW lock and magic word, with zero `GetEnvironmentVariableW`/`SetEnvironmentVariableW`/`AX_FT`/`AX_DT` usage in `io.ax` and `fs.ax`, and `std/sys/windows/self_process.ax` no longer hides/restores `AX_FT`/`AX_DT`. All 4 tests under `tests/std/handle_tables` (including QA adversarial test `qa_handle_contention.ax`) pass in `interp`, `native`, `native-O1`, and `diff` with `0 WEAK-NATIVE`.

### Build & Integrity Checks (inside `build-snap-T651p/` at HEAD `ff99b3ec` + T651p)
- **Stage-3 fixed-point build** (`python tools/build_axiomc.py --stage 3 --out build`):
  - `INPUTS: 342 source files hashed in 0.11s (sources a4c0838a73c839d9)`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 41fa91349bf5279b46d47862adae5288a4c8a8cf656f87ec22caa696f1de40d9 (11027456 bytes)`
- **Stage-0 smoke guard** (`bootstrap.run_stage0_smoke_guard` on `build/axiomc1.exe` vs `build/dir_seed_B_O1/axiomc_B.exe` at `O1`):
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
- **Layer check** (`python tools/archcheck.py`): `archcheck: 292 files scanned, 0 violations` (exit 0).
- **Harness check** (`python .claude/skills/axiom-tasks/scripts/harness_check.py`): `HARNESS OK` (exit 0).

### Acceptance Criteria Verification
1. **`tests/std/handle_tables` in `interp`, `native`, `native-O1` with `AX_FT`/`AX_DT` set to text, `1000`, and valid-looking addresses (`exit 0`, exact output); `0 WEAK-NATIVE`:**
   - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -j 2 tests/std/handle_tables`:
     `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (covers `handle_tables.ax`, `handle_tables_env.test` (`-O0` and `-O1` with `None`, `"x"`, `"not a table"`, `"1000"`, `"7a5100000040"`, `"000000000014f000"`), `handle_threads.ax`, and `qa_handle_contention.ax`).
   - Direct `interp` verification of `handle_tables.ax` with `AX_FT=AX_DT` set to `'x'`, `'not a table'`, `'1000'`, `'7a5100000040'`, `'000000000014f000'`: all 5 exited 0 with exact 155-byte stdout match.
2. **8-thread concurrent open/write/close test (`handle_threads.ax` / `qa_handle_contention.ax`):**
   - `handle_threads.ax` (`test: diff`, 8 threads × 40 rounds × 8 files + directory listings, then verifies 253 free file slots): PASS.
   - `qa_handle_contention.ax` (`test: diff`, 10 threads contending for 32 files each > 253 table capacity, concurrent double-close of 200 handles by 2 threads, environment cleanliness check for `AX_FT`/`AX_DT`, and full 253 file / 64 listing slot recovery): PASS. (Fixed a test-only bug in the prior interrupted QA draft where `65u8 + j` for `j = 27` generated `'\\'`, an illegal Windows filename, causing 120 spurious errors; replaced with alphanumeric `A..Z`, `0..5`.)
3. **Environment variable removal:**
   - `Select-String -Path std/sys/windows/io.ax, std/sys/windows/fs.ax -Pattern "GetEnvironmentVariableW|SetEnvironmentVariableW|AX_FT|AX_DT"`: 0 matches.
   - `Select-String -Path std/sys/windows/self_process.ax -Pattern "AX_FT|AX_DT"`: 0 matches (`git diff std/sys/windows/self_process.ax` confirms removal of the save/hide/restore of `AX_FT`/`AX_DT` in `spawn_self`).
4. **Native-evidence mutation spot-proof (snapshot only, restored):**
   - Mutated `build-snap-T651p/tests/std/handle_tables/handle_threads.ax` line 4 `files 253` -> `files 254`.
   - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache tests/std/handle_tables/handle_threads.ax`:
     `FAIL std/handle_tables/handle_threads.ax [diff]: stdout differs at byte 27 (expected 29 bytes, got 29 bytes)` (`expected: les 254\n`, `actual: les 253\n`).
   - Restored line 4 to `files 253` and re-ran: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`.

### Task Gate Run (`build-snap-T651p/`)
Command:
`python tools/taskgate.py --task T651p --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" --json-out _workspaces/artifacts/taskgate-T651p.json`

- Planned: `592 ids (own 4, affected 555, smoke 38; deduplicated), 86 under selfhost/`
- Smoke: `seed=673666608`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`, plus 35 group picks; `smoke-check (tests/smoke.list): OK`
- Cache: `CACHED 29, miss 54, uncacheable 497, stored 13, dep_source exact, verification sample seed=161777010 n=20 of 41 hits, mismatch none, rejected {}, producer snapshot`
- `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`
- `archcheck: clean (exit 0)`
- `axtest`: `TOTAL 1346 PASS 1342 FAIL 3 SKIP 1 XFAIL 0` (1h02m58s)
  - `std/handle_tables/qa_handle_contention.ax [diff]`: failed on the pre-fix `'\\'` filename bug; after fixing `path_of` to alphanumeric `A..Z`/`0..5`, `tests/std/handle_tables` re-ran cleanly (`TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`).
  - `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax [native]` and `[native-O1]` (exit 113): **pre-existing HEAD failure** (not caused by T651p). Exit 113 is `k=1` (`tests/mc/isel/vs1_arith.ax`, 7 lines of pure integer arithmetic with zero `std` imports) failing `build_matches(1, emit_obj=true, opt_o1=true, ...)` against frozen `axiom0`. Verified directly: `axiom0.exe build -O1 --emit=obj tests/mc/isel/vs1_arith.ax` produces 2763 bytes (`EA8E511A...`) while `axiomc2.exe` (with HEAD `ff99b3ec` `compiler/` untouched by T651p) produces 1210 bytes (`40A3B3FA...`) due to `T799l` (`a64bc7c4`: local variables promoted to registers at `-O1`).

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.7 (-7.0 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-6.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.4 (-3.1 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 51.9 (-13.9 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

## Follow-ups
- **New pre-existing HEAD failure (`selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, exit 113 in `[native]` and `[native-O1]`):** `k=1` (`tests/mc/isel/vs1_arith.ax`) diverges on `-O1 --emit=obj` vs frozen `axiom0` because `T799l` (`a64bc7c4`) keeps locals in registers at `-O1` (1210 B vs 2763 B). Architect should baseline or update `tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py` (similar to the `T508` self-consistency check for `k == 6`).

## Files changed
- tests/std/handle_tables/qa_handle_contention.ax

VERDICT: PASS round=0
