# T504c QA Report

VERDICT: PASS round=0

## Scope & Diff Audit (`build-snap-T504c/`)
- `compiler/backend/session.ax` (`backend_resolve_fn_reloc_symbol`, lines 1966–2024):
  - When `!is_member && (*fn_it).abi.v != 0u32 && (*fn_it).body as usize == 0`, emits `"dll$sym"` for `@link("dll")` or `"KERNEL32.dll$sym"` for bodiless `extern "C"` declarations without `@link` (matching `lb_format_fn_item_sym_name`).
  - When `(*fn_it).body as usize != 0` (program-defined `extern "C" fn`), emits raw symbol `sv`, matching its `.text` definition instead of the dead `__ax_externc_` prefix.
- `compiler/lir/builder.ax` (`lb_fixed_xlat` comment, lines 1807–1809):
  - Documents ADR-0053 D2: the read-only shadow (`A ^ 2^44`) is implementation-defined, never observable through `static_addr`/`addr_of`/`address_of`/casts, and two `@addr` objects whose addresses differ only in bit 44 may alias in hosted native execution.
- `tests/run/ffi/static_extern_c_fn_table.ax`:
  - Defines `extern "C" fn cmp_asc` and `cmp_desc`, stores them in `static TABLE: [2]extern "C" fn(*const i32, *const i32) -> i32 = [cmp_asc, cmp_desc]`, calls both through `TABLE`, and checks function pointer equality with exact `stdout: asc 1 3 5 8 | desc 8 5 3 1 | same-fn 1\n`.
  - Uses `// modes: native` (`// reason: direct FFI is native-only (ADR-0002)`), consistent with all other `tests/run/ffi/*.ax` tests (`interp` rejects `extern "C"` per ADR-0002 / `interp_extern_rejected.ax`); runs in both `native` and `native-O1`.
- `SPEC-00 §9` compliance: 0 edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or hand-edited generated bundles.

## Verification (all inside `build-snap-T504c/` unless noted)
1. **Stage-3 Fixed-Point Build**:
   - `python tools/build_axiomc.py --out build --stage 3`: PASS (`FIXED-POINT (O1) OK`, `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 90c56646cb0cca15194f57ecb420dbdfb0bd78bcdc5cdaa835dba210afe78b65`, `STAGE0-GUARD OK`).
2. **Targeted Tests**:
   - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal run/ffi/static_extern_c_fn_table.ax run/ffi run/unsafe/addr_native link/dll/gnu_ld_run.test`: `TOTAL 82 PASS 82 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`. (`link/dll/gnu_ld_run.test` cross-links all native `tests/run/` programs including `static_extern_c_fn_table.ax`.)
3. **Live Mutation Spot-Proof**:
   - Mutated `cmp_asc` in `build-snap-T504c/tests/run/ffi/static_extern_c_fn_table.ax` (`return -1;` -> `return 1;`): `axtest.py` failed in both `native` and `native-O1` (`TOTAL 2 PASS 0 FAIL 2`).
   - Restored byte-identically (verified SHA256 `24174666D0DB3E8F8B1C2C583608E7AD536638184D6EF82AE0D166AEFFCA2B24`): `axtest.py` passed (`TOTAL 2 PASS 2 FAIL 0`, `WEAK-NATIVE 0`).
4. **Taskgate**:
   - `python -u tools/taskgate.py --task T504c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T504c-qa.json`: `exit=0`, `TOTAL 404 PASS 392 FAIL 0 SKIP 12 XFAIL 0` (`own` 2/2 PASS, `affected` 342/342 PASS + 12 SKIP, `smoke` 57/57 PASS), `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`, `BASELINE OK`, `archcheck: 252 files scanned, 0 violations`, `smoke-check: OK`.
5. **Repo Hygiene (main repo root, read-only)**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T504c`: 4 `stage` files, 0 `REFUSED`.
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed: (none)
