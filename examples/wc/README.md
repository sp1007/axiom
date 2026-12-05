# `wc` — Word, Line, Character, and Byte Counter

Counts lines, words, UTF-8 characters (`chars`), and bytes for each file on the command line (or `stdin` when no files or `-` are given), and prints a `wc`-style right-aligned table with a `total` row when multiple inputs are provided.

## What It Shows

- **Command-line arguments**: `std.process.args()`
- **File & stream I/O**: `std.fs.read` returning `Result<ByteBuf, FsError>`, `std.core.host.stdio` + `read` for `stdin`, and `std.io.eprintln` for diagnostics
- **Ownership & views**: passing `view<ByteBuf>` and `mut_view<ByteBuf>` without copying buffers
- **UTF-8 awareness**: counting UTF-8 scalar values separately from raw byte lengths (e.g. `"Xin chào thế giới"` is 17 chars, 22 bytes)
- **Formatting**: `std.text.fmt.format.format_into_uint` and `pad_left_into`

## Build & Run

```powershell
# Run via the MIR interpreter
build/axiomc2.exe run --interp examples/wc/main.ax -- README.md

# Build and run as a standalone native PE32+ executable
build/axiomc2.exe build -o build/wc.exe examples/wc/main.ax
build/wc.exe README.md LICENSE
```
