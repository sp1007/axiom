---
id: T791
title: Fix T783 — deep-copy Token.str_ptr into parse_arena during parsing to eliminate UAF in hir_clone_token
phase: P18-compiler-architecture-2-0
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T783]
priority: 0
status: done
attempts: 1
paths: [compiler/syntax/parse.ax, compiler/hir/hir.ax, tests/perf/memory/phase_lifetimes]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-21 02:01:38
finished: 2026-12-21 04:19:20
---
# T791 — Fix T783 — deep-copy Token.str_ptr into parse_arena during parsing to eliminate UAF in hir_clone_token

## Goal
Eliminate the use-after-free introduced by T783 (`6dc89229`) where `hir_clone_token` dereferences `Token.str_ptr` after `LexResult.arena` has already been released at the end of `STAGE_PARSE`, causing `AX_UNSAFE_INTERP_UB: pointer arithmetic on pointer outside live allocation` in the MIR interpreter (`run/opt_alias/qa_t545_strict_interp.test` `static_atomic` subcase and `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` `[interp]`).

## Scope
- Root cause:
  1. `compiler/lex/scanner.ax` (`scan_string`, line ~625) allocates string/byte-string literal bytes for `Token.str_ptr` in `LexResult.arena` (`res.arena`), NOT `parse_arena`.
  2. `compiler/syntax/parse.ax` (`copy_token_into`, line ~723) shallow-copies `dst.str_ptr = (*src).str_ptr`, so AST literal nodes (`AstExpr.literal`, `AstPat.tok`) hold raw pointers into `lex_res.arena`.
  3. T783 (`6dc89229`) releases `ctx.lex_res.arena` at the end of `STAGE_PARSE` (`pipe_release_lex_result`), and `pipeline_stage_parse` frees non-main `f_lex` per file — both BEFORE `STAGE_HIR` runs `hir_clone_token`.
  4. When `STAGE_HIR` calls `hir_clone_token` (`compiler/hir/hir.ax:554`), `*(buf + i) = *(src.str_ptr + i)` reads freed `lex_res.arena` memory.
- Fix:
  - Deep-copy `(*src).str_ptr` (when non-null) into `parser.arena` (`parse_arena`) inside `copy_token_into` (and audit every other `str_ptr` copy in `compiler/syntax/parse.ax`) so AST nodes never retain pointers into `lex_res.arena` after `STAGE_PARSE`.
  - Verify `hir_clone_token` in `compiler/hir/hir.ax` cleanly clones from live `parse_arena` into `hir_arena` (and handles `len == 0` / null safely).
  - Add or extend a regression check in `tests/perf/memory/phase_lifetimes` covering string/byte-string literal tokens under `AXIOM_DEBUG_POISON_ARENA=1`.

## Acceptance
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache run/opt_alias/qa_t545_strict_interp.test` passes (including `static_atomic: rc=0 ub=False`).
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` passes in `[interp]`, `[native]`, and `[native-O1]`.
- [ ] `AXIOM_DEBUG_POISON_ARENA=1` passes on `tests/perf/memory/phase_lifetimes` and selfhost front-end/driver groups.
- [ ] Stage-3 fixed-point build (`tools/build_axiomc.py --stage 3`) and `tools/archcheck.py` pass with 0 violations; `memgate` passes.

## Out of scope
- Disabling `pipe_release_lex_result` or regressing T783's phase-lifetime memory savings.
- Modifying `compiler/types/types.ax` or `compiler/driver/pipeline.ax` (handled separately for the `orig_item_name` DLL export regression).

## Notes
- Discovered during `fullrun-14` (`_workspaces/reports/fullrun-14.md`) and T557 QA (`_workspaces/reports/T557-qa.md`).
- Native builds previously masked this UAF because freed heap chunks often remained readable without poisoning, whereas the MIR interpreter's strict live-allocation check catches it deterministically.

## Log
- 2026-12-20 created by architect (fullrun-14 triage, T783 regression)
- 2026-12-21 02:01:38 started (attempt 1) T791-impl
- 2026-12-21 04:19:20 accepted by QA -> done
