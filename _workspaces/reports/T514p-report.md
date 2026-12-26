# T514p report — E13.3 `PanicInfo` for sub-MIR panic sites

## Summary

In a freestanding or kernel image with a user `@panic_handler`, panics raised below MIR (LIR SIMD checks in
`lb_emit_simd_assert` and the poll-after-complete assert emitted by `compiler/mir/async_lower.ax`) now construct a
stack-allocated 40-byte `PanicInfo { message, file, line, col }` descriptor with the real message and 1-based
`file:line:col` location (with `\` rewritten to `/`, matching T514c) and call the user `@panic_handler` directly.
No heap is used (REQ-RT-018), and hosted images keep `axiom_panic(ptr, len)` and the T538 hook slot unchanged.

Design:
- **`SourceDatabase` plumbing** (layer-compliant, zero signature churn):
  - `compiler/types/types.ax`: added `pub source_db: *const u8` (opaque `*const SourceDatabase`, initialized to
    `0 as *const u8` in `type_interner_init`) to `TypeInterner` beside `pub fixed_unhosted: bool`.
  - `compiler/driver/pipeline.ax`: set `ctx.thir.interner.source_db` in `pipe_sync_fixed_unhosted` beside
    `fixed_unhosted`.
- **Sub-MIR lowering approach**: direct call to the user `@panic_handler` with a stack-allocated `PanicInfo` slot in
  `compiler/lir/builder.ax` (`lb_pi_enabled` + `lb_emit_panic_info_block`):
  - Tracked `cur_span: Span` on `LirBuilder` (updated per `MirStmt` in `lower_body`) so `lb_emit_simd_assert` has the
    exact source span of the SIMD expression/statement.
  - For `MIR_TERM_ASSERT` reaching LIR in freestanding/kernel mode with a `@panic_handler`, `lb_emit_panic_info_block`
    uses `terminator.span` (falling back to `terminator.location`).
  - `compiler/mir/async_lower.ax`: populated `span` and `location` on the `bb_invalid` `MIR_TERM_ASSERT` terminator
    (`polling a completed Future state machine`) with `(*func).span`, the span of the owning `async fn` item.
  - `compiler/mir/drop.ax`: audited all `MIR_TERM_ASSERT` occurrences — `drop.ax` does not synthesize any panic or
    assert terminator (it only traverses/remaps existing asserts and sets `assert_unwind` under `--panic unwind`). No
    edit needed.
  - `compiler/target/x64/isel.ax`: no edit needed because `lb_emit_panic_info_block` emits standard LIR (`LIR_INST_CONST_STR`,
    `LIR_INST_STACK_ADDR`, `LIR_INST_STORE`, `LIR_INST_ABI_ARG`, `LIR_INST_CALL`).
- **Bootstrap compatibility**: parenthesized `if (b.max_slot_align) < 8u32` in `lb_emit_panic_info_block` because
  `axiom0` parses `b.max_slot_align <` as a generic argument list without parens.

## Files changed

- compiler/types/types.ax
- compiler/driver/pipeline.ax
- compiler/mir/async_lower.ax
- compiler/lir/builder.ax
- tests/link/freestanding_panic_info_glue/simd_extract_oob.ax
- tests/link/freestanding_panic_info_glue/simd_div_zero.ax
- tests/link/freestanding_panic_info_glue/async_poll_after_complete.ax
- _workspaces/reports/T514p-report.md

## Tests

Snapshot `build-snap-T514p` (HEAD `05b15bd` + T514p changes, plus the two lock files `compiler/types/types.ax` and
`compiler/driver/pipeline.ax` synced explicitly into the snapshot).

- Stage 3 build (`build_locked.py -- python tools/build_axiomc.py --stage 3 --out build`):
  - `STAGE1 OK`, `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == ae1d5304a65d6c4791693f2d1b304db88a6cb5797609d73b045dbf5e6e9d6ad5` (11227136 bytes)
  - `STAGE0-GUARD OK` (7 smoke programs byte-identical)
- Targeted `axtest.py` (`link/freestanding_panic_info_glue`, `link/freestanding`, `link/freestanding_panic_info`,
  `std/freestanding_core`, `run/simd`, `lir`, `run/drop`, `run/async`, `run/panic_hook_slot`, `selfhost/lir`,
  `selfhost/isel`, `selfhost/mir`, `selfhost/drop`, `-j 2 --no-cache`):
  - First run: **TOTAL 884 PASS 877 FAIL 7** (`WEAK-NATIVE 0`).
    - 6 of the 7 failures were hardcoded expected line numbers in the 3 new `freestanding_panic_info_glue` tests
      (all 6 exited code 5, proving `PanicInfo` forwarding worked end-to-end). Fixed the line numbers (`67`, `67`, `66`).
    - Re-run of `link/freestanding_panic_info_glue`: **TOTAL 6 PASS 6 FAIL 0** (`WEAK-NATIVE 0`), covering both
      `native` and `native-O1`:
      - `simd_extract_oob.ax`: `panicked at tests/link/freestanding_panic_info_glue/simd_extract_oob.ax:67:5: index out of bounds` (exit 78)
      - `simd_div_zero.ax`: `panicked at tests/link/freestanding_panic_info_glue/simd_div_zero.ax:67:5: division by zero` (exit 79)
      - `async_poll_after_complete.ax`: `panicked at tests/link/freestanding_panic_info_glue/async_poll_after_complete.ax:66:1: polling a completed Future state machine` (exit 80)
    - The 7th failure (`link/freestanding/freestanding_image.test`: `halt_forever` not found in `objdump -d` because
      `.fwtext` has size 0 in `fs_hw.obj`) reproduces identically on the HEAD cached compiler
      (`axiomc2_O1_0bcd2d851d27f208.exe`): **pre-existing at HEAD `05b15bd`**, not caused by T514p.
- Smoke (`axtest.py --compiler build/axiomc.exe --no-cache -j 2 --smoke`):
  - **TOTAL 61 PASS 61 FAIL 0** (`WEAK-NATIVE 1` from an unrelated random smoke pick; `0 WEAK-NATIVE` on T514p tests).
- Static check: `python tools/archcheck.py` -> `292 files scanned, 0 violations`.
- Drop-glue asserts: not reachable because `compiler/mir/drop.ax` does not emit any `MIR_TERM_ASSERT` or panic site.

## Spec deviations

None. Note: `link/freestanding/freestanding_image.test` is pre-existing FAIL at HEAD `05b15bd` (`.fwtext` size 0 in
`fs_hw.obj`), confirmed by running the HEAD cached compiler `axiomc2_O1_0bcd2d851d27f208.exe`.

STATUS: COMPLETE round=0
