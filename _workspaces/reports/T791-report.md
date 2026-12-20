# T791 — Fix T783: deep-copy Token.str_ptr into parse_arena during parsing

## Summary
Eliminated the use-after-free introduced by T783 (`6dc89229`) where `hir_clone_token` dereferenced `Token.str_ptr` after `LexResult.arena` had been released at the end of `STAGE_PARSE`.

### Root cause
- `compiler/lex/scanner.ax` allocates literal byte payloads for `TOK_STR`, `TOK_BYTE_STR`, and `TOK_FLOAT` in `LexResult.arena` (`res.arena`).
- `compiler/syntax/parse.ax` `copy_token_into` shallow-copied `dst.str_ptr = (*src).str_ptr`, leaving AST literal nodes (`AstExpr.literal`, `AstPat.tok`) holding raw pointers into `lex_res.arena`.
- `compiler/hir/hir.ax` `hir_clone_token` (line 552) already assumed `src.str_ptr` had been cloned into `parse_arena`, so after T783 released `lex_res.arena` at the end of `STAGE_PARSE`, `hir_clone_token` read freed memory.

### Fix
1. **`compiler/syntax/parse.ax`**:
   - Updated `copy_token_into(arena: mut_view<Arena>, dst: mut_view<Token>, src: *const Token)` to deep-copy `(*src).str_ptr` (when non-null, including `len == 0` with NUL terminator `len + 1` bytes) into `arena` (`parse_arena`), matching `hir_clone_token`'s contract.
   - Updated all 7 call sites of `copy_token_into` inside `compiler/syntax/parse.ax` to pass `mut_view(*parser.arena)`.
   - In `split_gt`, bound `let src = peek_ptr(view(*parser)) as *const Token;` prior to calling `copy_token_into(mut_view(*parser.arena), mut_view(*dst), src)` to avoid `AX_CAP_CONFLICT_READ` between `mut_view(*parser.arena)` and `view(*parser)`.
   - Audited all other `str_ptr` references in `compiler/syntax/parse.ax` (lines 1477, 2253, 3376, 3587): all four immediately call `interner_intern_bytes(...)` during parsing and do not retain raw `str_ptr` pointers.
2. **`compiler/hir/hir.ax`**:
   - Audited `hir_clone_token` (lines 554–567): no change needed. It safely checks `(src.str_ptr as usize) != 0`, allocates `len + 1` bytes in `hir_arena`, copies `len` bytes (handles `len == 0`), and NUL-terminates.
3. **`tests/perf/memory/phase_lifetimes/`**:
   - Extended `pattern_and_comptime_poison.ax` with `EMPTY_STR: str = ""` and `BYTE_TAG: str = b"bx"` and updated expected stdout to `poison_ok:bx:37`.
   - Extended `check_phase_lifetimes.py` to build (`-O0` plain vs `AXIOM_DEBUG_POISON_ARENA=1`, asserting byte-identical executable), `check` (poisoned), and `run` (poisoned) `pattern_and_comptime_poison.ax`.

## Verification (in `build-snap-T791/`)
- Stage-3 fixed-point build (`python tools/build_axiomc.py --stage 3 --out build`): PASS
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == eeeac322e94ef3218b7af457b5f592dfee7fc47f79759d73195f33ecc395bfd1`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1)`
- `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache run/opt_alias/qa_t545_strict_interp.test`: PASS (`TOTAL 1 PASS 1 FAIL 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache selfhost/own_mir_verify/qa_own_mir_diff_interp.ax`: PASS in `[interp]`, `[native]`, `[native-O1]` (3/3)
- `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache perf/memory/phase_lifetimes`: PASS (`TOTAL 7 PASS 7 FAIL 0`)
- `AXIOM_DEBUG_POISON_ARENA=1 python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache perf/memory/phase_lifetimes`: PASS (`TOTAL 7 PASS 7 FAIL 0`)
- `AXIOM_DEBUG_POISON_ARENA=1 python tools/axtest.py --compiler build/axiomc2.exe --smoke`: PASS (`TOTAL 58 PASS 58 FAIL 0`)
- `AXIOM_DEBUG_POISON_ARENA=1 python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache selfhost/lex selfhost/parse selfhost/resolve selfhost/hir selfhost/ast selfhost/driver`: PASS (`TOTAL 48 PASS 48 FAIL 0`)
- `python tools/archcheck.py`: PASS (`archcheck: 279 files scanned, 0 violations`)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

Note: Full `taskgate.py` (including `memgate`) is deferred to QA per the `impl` vs `qa` rule in `AGENTS.md`.

## Files changed
- compiler/syntax/parse.ax
- tests/perf/memory/phase_lifetimes/check_phase_lifetimes.py
- tests/perf/memory/phase_lifetimes/pattern_and_comptime_poison.ax

## Spec deviations / questions
None.

STATUS: COMPLETE round=0
