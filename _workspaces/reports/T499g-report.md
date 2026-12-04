# T499g Implementation Report — Module Map & Session-Layer Naming Rule (round=0)

## Summary

Implemented all four scope items from `T499g` (`ADR-0054` D4, D2):

1. **`compiler/README.md`**:
   - Documented the end-to-end compiler pipeline order (`source -> lex -> parse -> resolve -> HIR -> typeck/traits -> THIR -> own/cap -> MIR -> verify -> interp | opt -> LIR/ABI -> x64/backend -> obj -> link`).
   - Documented the core vs session-layer rule and the explicit table of all 9 `(session-layer, core)` pairs (`kernel_source_diag`, `lexer`, `parser`, `resolve_hir`, `typeck`, `typeck_traits`, `own_mir_verify`, `interp_opt`, `obj_link_driver`).
   - Added the complete module map table covering all **44 directories** under `compiler/` (role, main entry function/type, `tools/archcheck_rules.txt` layer, core vs session kind).
   - Added the "Looking Inside Each Stage" section: `axiomc inspect --emit=<name>` views verified against `axiomc2.exe inspect --help` and `compiler/driver/{opts.ax,pipeline.ax}`, GNU `as`/`objdump` encoder cross-check (`tools/gen_encode_tests.py` -> `tests/encode/encode_tests.inc`), `tools/build_axiomc.py`, `tools/axtest.py`, `tools/archcheck.py`, and links to `spec/INDEX.md` and `spec/ROADMAP.md`.
2. **Session-layer `mod.ax` headers**:
   - Added the `// Session layer of compiler.<core>: ... The algorithm lives in compiler/<core>/ (see compiler/README.md).` header comment (comments only, zero code changes) to all 9 session-layer `mod.ax` files.
3. **Root `README.md`**:
   - Linked `compiler/README.md` under "Repository Layout".
   - Added the "Project status — what works today" paragraph under "Project Status & Roadmap" summarizing completed phases (`P0–P10`, `P15`, `P18`, `P19`) and remaining targets/features (`P16` Linux/macOS/Wasm/ARM64/RISC-V, `P17` DWARF/PDB, `E15.7` benchmarks, `P20–P22` stdlib/ecosystem).
   - Added the "Light clone" hint (`git clone --filter=blob:none https://github.com/sp1007/axiom.git`) under "Building from Source".
4. **`.gitignore`**:
   - Added `/*.bak` and `/_qa_*.log` to ignore stray root scratch files.

## Verification (inside `build-snap-T499g/`, `-j 2`)

- **Directory-vs-table completeness**: `DIRS_VS_ROWS: dirs=44 rows=44 missing=[] extra=[]` (all 44 directories under `compiler/` match the module table 1-to-1).
- **Markdown link check**: All relative links in `README.md` (7 links) and `compiler/README.md` (12 links) resolved to existing files (`LINKS_OK`).
- **Stage-2 Selfhost Build (`python tools/build_axiomc.py --out build --root . --stage 2`)**:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == f646e4754c93d6f5d0fb122a960f0254e86c15d6ec3b143f53e682004e7a9cf1` (10,053,120 bytes)
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`
- **Taskgate (`python tools/taskgate.py --task T499g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T499g.json`)**:
  - `TASKGATE T499g exit=0`
  - `axtest: TOTAL 344 PASS 338 FAIL 0 SKIP 6 XFAIL 0 (exit 0)`
  - `BASELINE OK` (`Failing ids: none`)
  - `archcheck: clean (exit 0) archcheck: 252 files scanned, 0 violations`
  - `smoke-check (tests/smoke.list): OK; est. worst-case draw 25 s`
  - `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`

## Files changed

- `compiler/README.md`
- `README.md`
- `.gitignore`
- `compiler/lexer/mod.ax`
- `compiler/parser/mod.ax`
- `compiler/typeck/mod.ax`
- `compiler/resolve_hir/mod.ax`
- `compiler/typeck_traits/mod.ax`
- `compiler/kernel_source_diag/mod.ax`
- `compiler/own_mir_verify/mod.ax`
- `compiler/interp_opt/mod.ax`
- `compiler/obj_link_driver/mod.ax`

## Status

STATUS: COMPLETE round=0
