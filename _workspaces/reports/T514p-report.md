# T514p report — `PanicInfo` for sub-MIR panic sites

## Summary

T514p is **BLOCKED** because neither `compiler/lir` nor `compiler/mir/async_lower.ax` has access to `SourceDatabase`, which is required to turn a `Span { file: FileId, start: u32, end: u32 }` into 1-based `file:line:col` (`source_db_path`, `source_db_line_col`), and every file that owns or threads `SourceDatabase` lies outside T514p's `paths:` (`compiler/lir`, `compiler/mir/drop.ax`, `compiler/mir/async_lower.ax`, `compiler/target/x64/isel.ax`, `tests/link/freestanding_panic_info_glue`).

### Evidence

1. **LIR SIMD checks (`compiler/lir/builder.ax:4612`, `lb_emit_simd_assert`, 10 call sites):**
   - `lir_lower_ext_opt(arena, mir, hir, interner, str_in, const_table, fn_ty, is_opt)` receives no `SourceDatabase`, and none of `MirBody`, `HirFile`, `TypeInterner`, `StrInterner`, or `LirConstTable` stores a `*const SourceDatabase` (`compiler/lir/builder.ax:1665` already has to pass `0 as *const SourceDatabase`).
   - Carrying a `Span` from `LIR_TERM_ASSERT` into `X64_MI_ASSERT` (`compiler/target/x64/isel.ax`) also cannot resolve `file:line:col` inside T514p's `paths:`: `isel.ax` has no `SourceDatabase`, `X64_MI_ASSERT` is encoded to `.text`/`.rdata` in `compiler/driver/pipeline.ax:4774` and `compiler/backend/session.ax:3267`, and the `axiom_panic` thunk is emitted by `compiler/driver/pipeline.ax:8582` (`x64_emit_panic_handler_thunk` in `compiler/target/x64/encode.ax`) — all outside `paths:`.
2. **Async glue assert (`compiler/mir/async_lower.ax:2629`, `bb_invalid`: `"polling a completed Future state machine"`):**
   - `mir_lower_async_body(arena, func, body, thir, hir, str_in, out_poll_item, out_poll_body)` receives no `SourceDatabase`, and none of `Thir`, `HirFile`, `MirBody`, or `StrInterner` stores one.
   - Its only callers (`compiler/own_mir_verify/session.ax:658`, `:828`) already have `db_ptr` in scope, but `compiler/own_mir_verify/session.ax` is outside `paths:`.
3. **Drop glue (`compiler/mir/drop.ax`):**
   - Audit finding (not a blocker): `compiler/mir/drop.ax` does not construct any `MIR_TERM_ASSERT`, panic, trap, or abort anywhere (it only emits `MIR_TERM_DROP`, `MIR_TERM_GOTO`, `MIR_TERM_SWITCH_INT`, and `MIR_TERM_CALL`). The only sub-MIR panic sites in the compiler are `compiler/mir/async_lower.ax:2629` and `compiler/lir/builder.ax:4612`.

### Files needed to unblock (recommended minimal expansion)

Add `compiler/types/types.ax` and `compiler/driver/pipeline.ax` (plus `compiler/backend/session.ax` if direct backend-session paths should also populate it) to T514p's `locks:` (or `paths:`):

- `compiler/types/types.ax`: add `pub source_db: *const SourceDatabase` to `TypeInterner` right beside `pub fixed_unhosted: bool` (T504), initialized to null in `type_interner_init`. `compiler/types/types.ax` already imports `compiler.source.span.Span` and `compiler/source` has no dependency on `compiler.types` (zero cycle).
- `compiler/driver/pipeline.ax`: set `ctx.thir.interner.source_db` in `pipe_sync_fixed_unhosted` (line 3168, right next to `fixed_unhosted`).
- With that 2-file addition, **no function signatures change** across `mir_lower_async_body`, `lir_lower_ext_opt`, `compiler/own_mir_verify`, `compiler/backend`, or any selfhost bundle, and both `compiler/mir/async_lower.ax` (via `(*thir).interner.source_db`) and `compiler/lir/builder.ax` (via `(*b.interner).source_db`) can emit full `PanicInfo { message, file, line, col }` calls directly to the user `@panic_handler` (matching T514c, leaving hosted builds and the T513 thunk untouched).

(Alternative if explicit parameter threading is preferred over a `TypeInterner` field: add `compiler/own_mir_verify/session.ax`, `compiler/backend/session.ax`, and `compiler/driver/pipeline.ax` to `locks:`/`paths:` to thread `db: *const SourceDatabase` into `mir_lower_async_body` and `lir_lower_ext_opt`.)

## Files changed

- _workspaces/reports/T514p-report.md

## Tests

None run (no compiler or test files were modified before encountering the `paths:` blocker).

## Spec deviations

none

## Follow-ups

- Architect unblock for T514p: add `compiler/types/types.ax` and `compiler/driver/pipeline.ax` (or the parameter-threading files above) to `locks:`/`paths:` so `SourceDatabase` is reachable in `compiler/mir/async_lower.ax` and `compiler/lir/builder.ax`.

STATUS: BLOCKED SourceDatabase is not reachable in compiler/lir or compiler/mir/async_lower.ax; needs compiler/types/types.ax and compiler/driver/pipeline.ax (or compiler/own_mir_verify/session.ax + compiler/backend/session.ax + compiler/driver/pipeline.ax) in paths/locks
