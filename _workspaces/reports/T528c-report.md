# T528c Report — Bodyless `extern "abi" fn` items: `@at` / `@addr` function overlays and single foreign functions

STATUS: COMPLETE round=1

## Summary
Implemented T528c across parser, HIR, typeck, LIR, and MIR interpreter (`--interp`) so that bodyless item-level `[unsafe] extern "abi" fn` declarations work as function overlays (with `@at` / `@addr`) or standalone foreign functions (without `@at` / `@addr`, including `@link`):

1. **Parser (`compiler/syntax/parse.ax`)**:
   - Allowed bodyless item-level `[unsafe] extern "abi" fn` (when `(*item).abi.v != 0u32`) per `SPEC-02 AXS-GRM-025`.
   - Non-`extern` `fn` without a body (when `!parser.allow_bodiless_fn && (*item).abi.v == 0u32`) now reports `AX_PARSE_FN_BODY_REQUIRED` ("function body required").
   - Added `MSG_FN_BODY_REQUIRED` to `PARSE_DATA` / `PARSE_OFF`.
   - Verified formatter (`compiler/fmt/printer/mod.ax`) and `inspect --emit=ast` preserve bodyless `extern "abi" fn` items cleanly.
2. **HIR (`compiler/hir/lower.ax`)**:
   - Included `fn_addr` in `hir_is_place_addr_intrinsic` so `@addr(fn_addr(target))` lowers its hidden address source to a runtime address function (`PlacementAddr.Dynamic`) rather than attempting compile-time const evaluation.
3. **Typeck (`compiler/types/check/items.ax`)**:
   - Added `tc_is_extern_block_member` and `tc_report_addr_in_extern_block`.
   - `@at` / `@addr` on a member inside an `extern` block now reports `AX_ADDR_BAD_TARGET` with help text: `declare the function overlay as a top-level item: @at(addr) unsafe extern "C" fn name(...) -> Ret`.
4. **LIR (`compiler/lir/builder.ax`)**:
   - Replaced `lb_unhosted_overlay_fn` with `lb_overlay_fn_addr`, handling both constant and dynamic (`HIR_ITEM_FN` / `lb_call_addr_fn`) bodyless `@at` / `@addr` overlay functions in both hosted and unhosted profiles.
   - Direct calls, `fn_addr(overlay)`, `overlay as usize`, and function pointer values resolve to the declared address without emitting a reference to an undefined overlay symbol or installing a trampoline over a target body.
5. **Oracle (`compiler/interp/interp.ax`)**:
   - Updated `interp_fn_placed_sym` and `interp_fn_from_code_addr` to prefer a function with a body over a bodyless `extern` overlay mapped to the same address.
   - Updated `interp_bind_item_placements` so bodyless dynamic overlays always record their `(addr, overlay_sym)` mapping for `fn_addr(overlay)`.
   - Updated `eval_call_into` so calling a bodyless `@at` / `@addr` overlay dispatches to the program function living at that address (`AXS-ADR-024`), or traps deterministically with `panic: unresolved function call` (exit 101) if no program function exists at that address.

## Files changed
- compiler/syntax/parse.ax
- compiler/hir/lower.ax
- compiler/types/check/items.ax
- compiler/lir/builder.ax
- compiler/interp/interp.ax
- tests/parse/extern_overlay/extern_at_nl.ax
- tests/parse/extern_overlay/extern_at_nl.ast
- tests/parse/extern_overlay/extern_no_at.ax
- tests/parse/extern_overlay/extern_no_at.ast
- tests/parse/extern_overlay/extern_semi.ax
- tests/parse/extern_overlay/extern_semi.ast
- tests/parse/extern_overlay/fn_body_required.ax
- tests/run/extern_overlay/overlay_dynamic_call.ax
- tests/run/extern_overlay/link_item_pid.ax
- tests/ui/extern_overlay/addr_in_extern_block.ax
- tests/ui/extern_overlay/overlay_bad_addr_type.ax
- tests/ui/extern_overlay/overlay_call_needs_unsafe.ax
- tests/ui/extern_overlay/overlay_unmapped_interp.ax
- tests/link/fixed_addr_image/fixtures/extern_overlay_abs.ax
- tests/link/fixed_addr_image/extern_overlay_abs.test
- tests/link/fixed_addr_image/extern_overlay_abs_oracle.py
- tests/selfhost/parse/qa_parse_corpus_c.ax.in
- tests/selfhost/parse/qa_parse_corpus_d.ax.in
- tests/selfhost/parse/qa_parse_qa_edge.ax.in

## Verification (impl)
- Snapshot build (`build-snap-T528c`): `python ..\.claude\skills\axiom-tasks\scripts\build_locked.py -- python tools/build_axiomc.py --stage 3 --out build --cache-dir ../_workspaces/artifacts/compiler-cache` ->
  - `BUILD-AXIOMC OK` (`sha256=c63c4be68b7e2b3b55d809fc7eef99480a2f14f2e10d298c0df2614d26e8bc76`, 7305728 bytes)
  - `FIXED-POINT (O1) OK`
  - `STAGE0-GUARD OK` (7 smoke programs)
  - Note: reduced stage-1 bundle hit `stage-1 stub reached #00457`, automatically fell back to full stage-1 bundle and passed.
- Direct checks:
  - `overlay_dynamic_call.ax` (interp, native, native `-O1`): exact stdout `1 1 1 | 30 70 15 115 | 30 70 15 115`
  - `link_item_pid.ax` (native build & run): stdout `1`, exit 0
  - `extern_overlay_abs_oracle.py`: `EXTERN-OVERLAY-ABS ok` (`rom_fn` emitted as COFF `(sec -1)` at `0x402000`; `0x00402000` present in `--format bin` image)
  - `overlay_unmapped_interp.ax` (`run --interp`): `panic: unresolved function call`, exit 101
  - `addr_in_extern_block.ax`: `error[AX_ADDR_BAD_TARGET]` with help showing `@at(addr) unsafe extern "C" fn name(...) -> Ret`
- `tools/archcheck.py`: `294 files scanned, 0 violations`
- `tools/axtest.py --smoke`: `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- Targeted `tools/axtest.py` (`parse/extern_overlay`, `run/extern_overlay`, `link/fixed_addr_image/extern_overlay_abs`, `ui/extern_overlay`, `run/fixed_addr_oracle`, `ui/fixed_addr`, `fmt`):
  - Initial run: `TOTAL 123 PASS 119 FAIL 4` (only missing `//~ ERROR` markers on the 4 new UI tests; all goldens, run tests, link test, `fixed_addr_oracle`, `fixed_addr`, and `fmt` passed with `0 WEAK-NATIVE`).
  - After adding `//~ ERROR` markers and re-running the 4 UI tests: `parse/extern_overlay/fn_body_required` (`1/1 PASS`), `ui/extern_overlay/{addr_in_extern_block,overlay_bad_addr_type,overlay_call_needs_unsafe}` (`3/3 PASS`).

## Notes for QA
- `tests/parse/extern_overlay/fn_body_required.ax` and the 3 UI tests were updated after `build-snap-T528c` was created (only test files, no compiler source changes). Refresh snapshot before running full `taskgate.py`.
- `compiler/mir/builder.ax` / `compiler/mir/lower/*.ax` did not need any edits.

## Round 1 Fixes
- Updated stale byte-encoded expected diagnostic strings (`error[AX_PARSE_EXPECTED_TOKEN]: Expected '{'` -> `error[AX_PARSE_FN_BODY_REQUIRED]: function body required`) in:
  - `tests/selfhost/parse/qa_parse_corpus_c.ax.in` (`tests/parse/qa_missing_body_impl.ax`)
  - `tests/selfhost/parse/qa_parse_corpus_d.ax.in` (`tests/parse/fn_missing_body.ax`)
  - `tests/selfhost/parse/qa_parse_qa_edge.ax.in` (`qa_edge_4.ax`, `qa_edge_6.ax`)
- Kept both QA adversarial tests (`tests/run/extern_overlay/overlay_two_aliases.ax`, `tests/ui/extern_overlay/overlay_unaligned_interp.ax`).
- Did not commit generated bundles (`qa_parse_interp.ax`, `qa_parse_native.ax`).
- Note: `tests/parse/qa_missing_body_impl.ax` and `tests/parse/fn_missing_body.ax` themselves (and their `.ast` goldens) did not need any changes — only the byte-encoded expected stderr inside the 3 `.ax.in` corpus files.
