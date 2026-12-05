# T499o QA Gate Report

VERDICT: PASS round=0

Files changed: (none)

## Scope & Diff Audit (`build-snap-T499o/`)

- **19 changed/new files** of T499o verified against `HEAD` (`ccbf73a43c02`):
  - `examples/wc/main.ax`, `examples/wc/README.md`
  - `examples/grep/main.ax`, `examples/grep/README.md`
  - `examples/json_fmt/main.ax`, `examples/json_fmt/README.md`
  - `tests/examples/wc.test`, `tests/examples/wc_oracle.py`
  - `tests/examples/grep.test`, `tests/examples/grep_oracle.py`
  - `tests/examples/json_fmt.test`, `tests/examples/json_fmt_oracle.py`
  - `tests/examples/fixtures/{ascii.txt,hello_vn.txt,invalid.json,sample.json}`
  - `tests/smoke.list`, `README.md`, `_workspaces/reports/T499o-report.md`
- **No out-of-scope edits**: zero changes in `compiler/`, `std/`, `docs/`, `bootstrap/axiom0/`, and zero `extern "C"` FFI in `examples/*/main.ax`. (Note: `examples/*/main.ax` use `unsafe` for `std.core.host.{stdio, read, write}`, `address_of`, and `String`/`Str`/`Vec` raw pointer indexing where `std` currently lacks `String.as_str()`, `io.stdin`, and `Vec.get()`, as documented in `T499o-report.md`.)
- **`tools/affected_map.txt` check**: Verified in `build-snap-T499o/tools/axtest_affected.py` (line 710) that `read_map()` enforces `^(compiler/[A-Za-z0-9_]+)\s*->\s*(.*)$` and `check_map()` requires every key to be a directory under `compiler/`. Adding `examples/ -> tests/examples` without extending `axtest_affected.py` (out of scope) would break `--check-map` and `taskgate.py`. Meanwhile, `tests/examples/*.test` declare `cache-inputs:` covering `examples/{wc,grep,json_fmt}`, so `taskgate.py` still derives all 3 `affected` tests.
- **Spec coverage**:
  - `wc`: lines, words, UTF-8 scalar chars, bytes; files + stdin/`-`; right-aligned `wc`-style table + `total` row; UTF-8 Vietnamese `"Xin chào thế giới"` verified.
  - `grep`: `[-i] [-n] [-c] <pattern> <files…>`, ASCII case folding `-i`, 1-based `-n`, per-file `-c`, `--`, stdin, exit codes `0`/`1`/`2`.
  - `json_fmt`: RFC 8259 validation (`1`-based `line:column` error on `stderr`, exit `1`), 2-space pretty-print, lossless `\uXXXX` and UTF-8 round-trip.

## Verification Results

1. **Verbatim `README.md` "Examples" commands** (in `build-snap-T499o/` using `../build/axiomc2.exe`):
   - `build -o build/wc.exe examples/wc/main.ax` + `./build/wc.exe tests/examples/fixtures/hello_vn.txt tests/examples/fixtures/ascii.txt`: exit 0, exact 3-row table output matching `README.md`.
   - `build -o build/grep.exe examples/grep/main.ax` + `./build/grep.exe -in "alpha" tests/examples/fixtures/ascii.txt`: exit 0, `1:Alpha Beta\n2:alpha gamma\n`.
   - `run --interp examples/json_fmt/main.ax -- tests/examples/fixtures/sample.json`: exit 0, exact 2-space pretty-printed JSON matching `README.md`.
2. **`axtest.py` on `examples`** (in `build-snap-T499o/`):
   - `python tools/axtest.py --compiler "../build/axiomc2.exe" --build-dir "../build" --exclude-requires axiom0-internal examples`: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (each oracle verifies both `run --interp` and native `build` stdout/stderr/exit codes).
3. **Live mutation spot-proof** (in `build-snap-T499o/`):
   - Mutated `examples/wc/main.ax` (`lines = lines + 1u64;` → `lines = lines + 2u64;`): `examples/wc.test` FAILED (`exit 1`, `TOTAL 1 PASS 0 FAIL 1`).
   - Restored byte-identically: `examples/wc.test` PASSED (`exit 0`, `TOTAL 1 PASS 1 FAIL 0`).
4. **Smoke & CI checks** (in `build-snap-T499o/`):
   - `python tools/axtest.py --smoke --check`: `SMOKE-CHECK worst-case estimate 31 s at -j 2 (bound 1200 s)` / `SMOKE-CHECK OK`.
   - `python tools/ci_hosted.py --check`: `CI-HOSTED CHECK OK` (3066 ids).
5. **`taskgate.py`** (in `build-snap-T499o/` with `tests/selfhost/generated-files.txt` restored to `HEAD` after snapshot bundle generation):
   - `python tools/taskgate.py --task T499o --compiler "../build/axiomc2.exe" --build-dir "../build" --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T499o-qa.json`: exit 0, `own` 3/3 PASS, `affected` 3/3 PASS, `smoke` 59/59 PASS, `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, `archcheck` 252 files scanned 0 violations, `smoke-check` OK (32 s), `WEAK-NATIVE 0` in own/changed.
6. **Main repo hygiene checks**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499o`: exit 0, 19 `stage` files, 0 `REFUSED`.
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
