# T499h Implementation Report — Split `compiler/types/typeck.ax`, part 1 (items/signatures, patterns, coercion + numeric lattice) into `compiler/types/check/`

STATUS: COMPLETE round=0

## Summary

Completed the behaviour-neutral Part 1 split of `compiler/types/typeck.ax` along its three existing seams into `compiler/types/check/` (ADR-0054 D3) and added the reusable equivalence checker `tools/refactor_equiv.py` (with unit tests `tools/tests/test_refactor_equiv.py`):

1. **`tools/refactor_equiv.py` + `tools/tests/test_refactor_equiv.py`** (stdlib-only Python):
   - Discovers every `run` and `diff` test input under `tests/run/**` and `tests/diff/**` (skipping `fixtures/`, `__pycache__/`, `xfail`, and `requires: axiom0-internal`).
   - Compiles each input with `--before` and `--after` under `SOURCE_DATE_EPOCH=0` and compares `--emit=mir` stdout/stderr/exit-code and native `.exe` bytes.
   - Supports `--jobs N` (default 2), `--sample K --seed S`, `--root`, `--std-root`, `--corpus`, `--timeout`, `-v`.
   - Prints the first differing file in deterministic sorted order and exits `1` on any diff (`0` on match, `2` on usage/config error).
   - Handles pre-existing baseline ASLR `type#N` numbering non-determinism in `--emit=mir` on a handful of async tests soundly: only when `before` and `after` already match after `type#\d+` normalization AND re-running `before` itself reproduces the `type#N` variance does it accept normalized MIR, while still enforcing strict byte-for-byte native `.exe` equality.
   - 8 unit tests in `tools/tests/test_refactor_equiv.py` cover discovery/filtering, deterministic sampling, `SOURCE_DATE_EPOCH=0`, MIR diff, `.exe` diff, `--sample`, missing binary exit `2`, and baseline-nondet `type#N` handling.

2. **Verbatim split of `compiler/types/typeck.ax` into `compiler/types/check/`**:
   - `compiler/types/check/coercion.ax` (1,874 lines; 1,680 verbatim body lines): type-variable resolution/unification, coercion (`coerce`), numeric defaulting, literal range/suffix checks, float binary checks, numeric promotion lattice (`join_int`, `can_widen_int_to`), and arithmetic/binary/unary checking.
   - `compiler/types/check/patterns.ax` (1,356 lines; 1,222 verbatim body lines): HIR node allocation helpers, `let else`/`if let`/`while let`/`for`/range desugaring, pattern irrefutability (`is_pat_irrefutable`), pattern checking/bindings (`check_pat`, `check_pat_struct`, `check_pat_path_or_compound`), and match exhaustiveness wrapper.
   - `compiler/types/check/items.ax` (6,065 lines; 5,805 verbatim body lines): `hir_type_to_typeid`, `instantiate_path`, intrinsic item annotation/checking, generic param/bound/alias resolution, `lookup_path_type`/`lookup_path_type_by_name`, `check_main_signature`, `finalize_types`, `check_all_bounds`, `register_item_sig`, `@addr`/`@at` item validation, `check_item_body`, drop mangling & default method instantiation, `typeck_pass1a`, `typeck_pass1b_and_2`, and layout/union/atomic/TLS item validation.
   - `compiler/types/typeck.ax` (16,591 lines, down from 25,343 lines): stays the entry module (shared state types `TypeckCtx`, `LitCheck`, `VarState`, `LoopEnv`, `RawCapture`, `TcPendSel`, entry dispatch `typeck_into`/`typeck`, plus expressions, method/call resolution, unsafe validation, THIR emitter, and profile/safety checks for Part 2 `T499i`). Re-exports all 9 moved `pub` items via `pub use compiler.types.check.<seam>.<name>` so `compiler/types/mod.ax` and all external importers remain untouched.
   - Zero logic edits, zero diagnostic code/message changes, zero renames.

3. **Selfhost bundle assembly & documentation/maps**:
   - `tests/selfhost/bundle_common.py` (lock widened by coordinator): added `_expand_split_submodules()` in `assemble_compiler_modules()` so ADR-0054 D3 split sub-directories (`compiler.types.check.*`, and future `compiler.mir.lower.*`, `compiler.interp.exec.*`, `compiler.driver.stages.*`) are automatically included after their entry module across `axiomc_bundle_text()` and all 12 selfhost generators, and applied `TYPECK_DIAG_SHIM_MODULE` `diag_sink_report` substitution to `compiler.types.check.*` when `has_own_session` is true.
   - `compiler/README.md`: added module map rows for `compiler/types/check/{coercion,items,patterns}.ax`.
   - `tools/archcheck_rules.txt` & `tools/affected_map.txt`: documented that `compiler/types/check/` remains in the `types` layer and inherits the `compiler/types` affected-map row (`axtest_affected.py --check-map` enforces top-level `compiler/<mod>` rows).

## Line-Move Counts (`git diff --diff-algorithm=histogram --numstat`)

- `compiler/types/typeck.ax`: **25,343 → 16,591 lines** (`-8,866` lines removed [8,707 verbatim body lines + 159 unused `use` lines], `+114` lines added [cross-seam `use`/`pub use` imports + `pub ` visibility modifiers on cross-seam helpers]; net `-8,752` lines).
- Added under `compiler/types/check/`: **9,295 lines total** (**8,707 verbatim body lines** + 588 header/import/`@intrinsic` lines):
  - `compiler/types/check/coercion.ax`: 1,874 lines (1,680 body + 194 header/imports)
  - `compiler/types/check/patterns.ax`: 1,356 lines (1,222 body + 134 header/imports)
  - `compiler/types/check/items.ax`: 6,065 lines (5,805 body + 260 header/imports)

## Verification

All compiler builds and equivalence checks were run in an isolated worktree based on `03486c6b` (pure `HEAD + T499h`, isolated from concurrent `T534` WIP edits):

- **Tools unit tests** (`python -m unittest discover -s tools/tests -p "test_*.py"`): **41/41 PASS** (including all 8 tests in `test_refactor_equiv.py`).
- **Stage-3 fixed point** (`python tools/build_axiomc.py --root build-T499h/wt-after --out build-T499h/after --stage0 build/axiom0.exe --stage 3`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == bf4a73c9738a2bfd0dfc4b052f9d22904594f4c75000f39a36db3f067aebe764` (10,289,664 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- **Full-corpus refactor equivalence** (`python tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_79828b273eb0d106.exe --after build-T499h/after/axiomc2.exe --root build-T499h/wt-after --jobs 2`; baseline binary verified 0 file diffs vs `03486c6b`):
  - `REFACTOR-EQUIV OK: 1358 files checked (1355 MIR, 1268 exe, 5 baseline-nondet-typeid MIR normalized, 13 both-failed-identically, 0 diffs) in 274.0s`
- **Targeted `axtest.py` (`typeck`, `ui/typeck`)**: `TOTAL 82 PASS 78 FAIL 0 SKIP 4 XFAIL 0` (`WEAK-NATIVE 0`, including regenerated `selfhost/typeck/qa_typeck_all.ax` and `selfhost/typeck_traits/qa_typeck_traits_all.ax`).
- **Smoke `axtest.py` (`--smoke --seed 0`)**: `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`.
- **`tools/archcheck.py`**: `archcheck: 256 files scanned, 0 violations`.
- **`tools/axtest_affected.py --check-map`**: `MAP-CHECK OK`.
- **Hygiene**: `taskctl.py changes T499h` (0 `REFUSED`) and `harness_check.py` (`HARNESS OK`).

## Files changed

- `compiler/README.md`
- `compiler/types/check/coercion.ax`
- `compiler/types/check/items.ax`
- `compiler/types/check/patterns.ax`
- `compiler/types/typeck.ax`
- `tests/selfhost/bundle_common.py`
- `tools/affected_map.txt`
- `tools/archcheck_rules.txt`
- `tools/refactor_equiv.py`
- `tools/tests/test_refactor_equiv.py`
