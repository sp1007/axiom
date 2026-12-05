# T454c QA Report

VERDICT: PASS round=0

Files changed: (none)

## Summary
Independent QA gate for T454c (`round=0`): Fix — reject `@derive(Copy)` on a type with a lang `impl Drop` (`AX_DERIVE_UNSUPPORTED_ITEM`). All builds, tests, adversarial probes, live mutation spot-proofs, and `taskgate.py` ran inside the isolated snapshot `build-snap-T454c/` (HEAD `3596510` + 6 T454c files + 163 regenerated bundles). All checks passed with zero defects.

## 1. Diff & Spec Audit
- **`compiler/diag/code.ax`**:
  - `pub const AX_DERIVE_UNSUPPORTED_ITEM: u32 = 305u32;` appended cleanly after `AX_SIMD_BITCAST_SIZE_MISMATCH = 304u32` (append-only numbering preserved).
  - Registered in `diag_code_name` (`305u32 => "AX_DERIVE_UNSUPPORTED_ITEM"`) and `diag_code_default_message` (`305u32 => "\`@derive(Copy)\` cannot be combined with \`impl Drop\`"`).
  - `diag_code_severity` resolves `305u32` to `DiagSeverity.Error`. Confirmed `compiler/diag/ux2/mod.ax` and `compiler/diag/explain/mod.ax` do not require registration for this code (matches `AX_SIMD_*` 300–304).
- **`compiler/types/typeck.ax`**:
  - `tc_check_derive_copy_with_drop` runs in Pass 1c of `typeck_pass1b_and_2` (after impl collection).
  - Inspects `HIR_ITEM_STRUCT` and `HIR_ITEM_ENUM`, locates `@derive(... Copy ...)` via `tc_find_derive_copy_attr`, and resolves lang `impl Drop` via `tc_find_lang_drop_impl_for_def` using `tc_impl_is_lang_drop` (SPEC-12 AXS-DROP-008: skips negative impls, qualified/generic traits, and locally shadowed `Drop` bindings).
  - Reports `AX_DERIVE_UNSUPPORTED_ITEM` with primary span at `@derive(Copy)` and a secondary `DiagLabel` (`"impl Drop defined here"`) on the `impl Drop` header (`tc_impl_header_span`). Verified `diag_sink_report` deep-copies `labels` into `sink.arena`.
- **Tests (`tests/ui/copy_drop/`)**:
  - `derive_copy_with_drop.ax` (ui): covers empty struct (`Empty`), struct with fields (`WithField`), generic struct (`Generic<T>` with `impl<T> Drop for Generic<T>`), and fieldless enum (`Tag`), with one `//~ ERROR AX_DERIVE_UNSUPPORTED_ITEM` per type.
  - `derive_copy_user_drop_trait_ok.ax` (run, `interp` + `native`): `@derive(Copy)` with `impl user_traits.Drop for Token` compiles, runs, and preserves `Copy` semantics; exact `stdout:`.
  - `drop_without_copy_ok.ax` (run, `interp` + `native`): non-Copy struct with lang `impl Drop` compiles and runs its destructor once; exact `stdout:`.
- **SPEC-00 §9 & Scope**: Compliant; 0 edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or generated bundles.

## 2. Stage-3 Fixed-Point Build (`build-snap-T454c/`)
Command: `python tools/build_axiomc.py --out build --stage 3`
- `STAGE1 OK`: `axiomc1.exe` (`37563904` bytes, `sha256=fe8d8df66b53d9c1`)
- `STAGE2 (O1) OK`: `axiomc2.exe` (`10115584` bytes, `sha256=e4d38eb8517ea17f`)
- `STAGE3 (O1) OK`: `axiomc3.exe` (`10115584` bytes, `sha256=e4d38eb8517ea17f`)
- `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == e4d38eb8517ea17f25ef84e02007afa3ce42e44312b31a8fdaee9b8361c00993` (`10115584` bytes)
- `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`

## 3. Targeted Tests, Adversarial Probes & Live Mutation Spot-Proof (`build-snap-T454c/`)
- **Targeted `axtest`**:
  - Command: `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal ui/copy_drop run/drop ui/drop run/copy std/num`
  - Result: `TOTAL 295 PASS 295 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- **Diagnostic label verification** (`build/axiomc2.exe check --std-root std tests/ui/copy_drop/derive_copy_with_drop.ax`):
  - Verified 4 `error[AX_DERIVE_UNSUPPORTED_ITEM]` diagnostics (`Empty`, `WithField`, `Generic<T>`, `Tag`), each pointing primary span at `@derive(Copy)` and secondary label `impl Drop defined here` underlining the `impl Drop` / `impl<T> Drop` header (`EXIT=1`).
- **Adversarial probes** (temporary files in `build/`, removed after run):
  1. Generic `@derive(Copy) enum GenEnum<T>` with `impl<T> Drop for GenEnum<T>` and multi-arg `@derive(Clone, Copy) struct MultiDerive` with `impl Drop`: both emitted `AX_DERIVE_UNSUPPORTED_ITEM` with primary span on `@derive(...)` and secondary label `impl Drop defined here` on the `impl Drop` header.
  2. Local shadowed `trait Drop` in the same module + `@derive(Copy) struct Shadowed` + `impl Drop for Shadowed`: exited `0` (not falsely rejected, confirming AXS-DROP-008 compliance).
- **Live mutation spot-proof** (`tests/ui/copy_drop/derive_copy_with_drop.ax`):
  - Original SHA-256: `DB261F8B0E7674B3ADEE03FC9D9005E03086C626EA448FFE1F5F3783678B3DA5`.
  - Mutated `//~ ERROR AX_DERIVE_UNSUPPORTED_ITEM` -> `//~ ERROR AX_TYPE_MISMATCH`: `axtest` FAILED (`TOTAL 1 PASS 0 FAIL 1`, `exit=1`) reporting missing `AX_TYPE_MISMATCH` and unexpected `AX_DERIVE_UNSUPPORTED_ITEM` on lines 6, 13, 22, 31.
  - Restored byte-identically (SHA-256 verified identical): `axtest` PASSED (`TOTAL 1 PASS 1 FAIL 0`, `exit=0`).

## 4. Taskgate (`build-snap-T454c/`)
Command: `python -u tools/taskgate.py --task T454c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T454c-qa.json`
- `TASKGATE T454c exit=0`
- `own`: `3 ids / 7 results, PASS 7, FAIL 0`
- `affected`: `224 ids / 361 results, PASS 359, FAIL 0, SKIP 2`
- `smoke`: `35 ids / 58 results, PASS 58, FAIL 0`
- `total (dedup)`: `256 ids / 414 results, PASS 412, FAIL 0, SKIP 2, XFAIL 0` (incl. `selfhost: 108/108 PASS`, `typeck: 32/32 PASS`, `ui: 73/73 PASS`, `conformance: 6/6 PASS`)
- `BASELINE OK`, `Failing ids: none`
- `archcheck`: `clean (exit 0) archcheck: 252 files scanned, 0 violations`
- `smoke-check (tests/smoke.list)`: `OK; est. worst-case draw 30 s`
- `WEAK-NATIVE`: `3 in the run; 0 in the task's own/changed tests`

## 5. Repo Hygiene (main repo root, read-only)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T454c`: 6 staged files, `0 REFUSED`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
