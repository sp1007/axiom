# `grep` — Substring Search CLI

Searches files (or `stdin`) for lines containing a pattern, supporting `-i` (ASCII case-insensitive), `-n` (1-based line numbers), and `-c` (match counts per file). Returns exit code `0` on match, `1` on no match, and `2` on usage or I/O error.

## What It Shows

- **Value types & `@derive(Copy)`**: `GrepOpts` passed by value across calls
- **Ownership & views**: borrowing `view<ByteBuf>` and `view<Str>` across line-scanning loops
- **`Result` & `Option` error handling**: propagating file-open failures to exit code `2` while continuing over remaining files
- **CLI flag parsing**: handling `-i`, `-n`, `-c`, combined flags (`-in`), and `--`

## Build & Run

```powershell
# Run via the MIR interpreter
build/axiomc2.exe run --interp examples/grep/main.ax -- -in "axiom" README.md

# Build and run as a standalone native PE32+ executable
build/axiomc2.exe build -o build/grep.exe examples/grep/main.ax
build/grep.exe -n "Phase" README.md
```
