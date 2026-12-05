# `json_fmt` — Streaming JSON Validator and Pretty-Printer

Reads a JSON document from a file or `stdin`, validates it against RFC 8259 (reporting `line:column` diagnostics on invalid input), and pretty-prints it with 2-space indentation. String literals (including `\uXXXX` escapes and UTF-8 text) and numbers round-trip losslessly.

## What It Shows

- **Recursive-descent parsing over `view<ByteBuf>`**: tracking `line` and UTF-8 `col` in a `Parser` struct passed via `mut_view<Parser>`
- **`Result` & `Option` error handling**: clean `1`-based `line:column` error reporting to `stderr` with non-zero exit status
- **Zero-loss formatting**: validating `\uXXXX` escapes and string control bytes while preserving exact literal tokens into an output `ByteBuf`

## Build & Run

```powershell
# Run via the MIR interpreter
build/axiomc2.exe run --interp examples/json_fmt/main.ax -- tests/examples/fixtures/sample.json

# Build and run as a standalone native PE32+ executable
build/axiomc2.exe build -o build/json_fmt.exe examples/json_fmt/main.ax
build/json_fmt.exe tests/examples/fixtures/sample.json
```
