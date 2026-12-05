# T499o Implementation Report

STATUS: COMPLETE round=0

## Summary

Implemented the `examples/` CLI showcase and `tests/examples/` interp + native test suite using only existing `std/` APIs:

1. **`examples/wc/main.ax`** (+ `examples/wc/README.md`): Counts lines, words, UTF-8 scalar characters, and bytes for CLI file arguments (or `stdin` / `-`), printing a right-aligned `wc`-style table and a `total` row when multiple inputs are given.
2. **`examples/grep/main.ax`** (+ `examples/grep/README.md`): Implements `grep [-i] [-n] [-c] <pattern> <files…>` with ASCII case folding (`-i`), 1-based line numbers (`-n`), per-file counts (`-c`), `--` end-of-flags, `stdin` fallback, and `grep`-compatible exit codes (`0` match, `1` no match, `2` usage/I/O error).
3. **`examples/json_fmt/main.ax`** (+ `examples/json_fmt/README.md`): Streaming RFC 8259 JSON validator (reporting `1`-based `line:column` errors on `stderr` with exit code `1`) and 2-space pretty-printer with lossless round-trip of `\uXXXX` escapes, UTF-8 strings, and numbers.
4. **`tests/examples/`**: Added committed fixtures (`hello_vn.txt` with `"Xin chào thế giới"`, `ascii.txt`, `sample.json`, `invalid.json`) and Python oracle `.test` manifests (`wc.test`, `grep.test`, `json_fmt.test`) verifying exact stdout, stderr, and exit codes in both `run --interp` and native `build` executables (`WEAK-NATIVE 0`).
5. **`tests/smoke.list`**: Added `pool examples:` entries for `examples/grep.test`, `examples/json_fmt.test`, and `examples/wc.test`.
6. **`README.md`**: Added an `Examples` section with verbatim-verified build/run commands and sample sessions, plus `examples/` in the Repository Layout table.

## Follow-up Observations (Out of Scope for T499o)

- **`tools/affected_map.txt`**: `tools/axtest_affected.py` (`read_map`, line 710) enforces `^(compiler/[A-Za-z0-9_]+)\s*->\s*(.*)$` and `check_map` requires every key to be a directory under `compiler/`. Because `tools/axtest_affected.py` is outside T499o's `paths`/`locks`, adding `examples/ -> tests/examples` to `tools/affected_map.txt` would break `--check-map` and `taskgate.py`. Extending `axtest_affected.py` to support non-`compiler/` prefixes is a small follow-up if desired.
- **`std` ergonomics**: `std.text.string.String` lacks `as_str()`, `std.io` lacks `print_string`/`stdin`, and `std.process.Vec` lacks `get()`. The examples use existing `std.fs.read`, `std.process.args`, `std.bytes.byte_buf`, `std.text.fmt.format`, and `std.core.host.{stdio, read, write}` without modifying `std/` or using external FFI.

## Files changed

- README.md
- examples/grep/README.md
- examples/grep/main.ax
- examples/json_fmt/README.md
- examples/json_fmt/main.ax
- examples/wc/README.md
- examples/wc/main.ax
- tests/examples/fixtures/ascii.txt
- tests/examples/fixtures/hello_vn.txt
- tests/examples/fixtures/invalid.json
- tests/examples/fixtures/sample.json
- tests/examples/grep.test
- tests/examples/grep_oracle.py
- tests/examples/json_fmt.test
- tests/examples/json_fmt_oracle.py
- tests/examples/wc.test
- tests/examples/wc_oracle.py
- tests/smoke.list
