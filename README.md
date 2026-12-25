# Axiom

[![CI](https://github.com/sp1007/axiom/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sp1007/axiom/actions/workflows/ci.yml)

**Axiom** is a self-hosted systems programming language and ahead-of-time native compiler engineered from first principles with zero external runtime, assembler, or linker dependencies.

Originally bootstrapped from a minimal C11 seed (`bootstrap/axiom0/`, frozen after reaching the Phase 10 self-hosting fixed point), the compiler (`compiler/`, ~363k LOC of Axiom) and standard library (`std/`, ~63k LOC of Axiom) are written in Axiom itself and compile directly to native Windows x64 PE32+ executables (`.exe`), dynamic libraries (`.dll`), import/static libraries (`.lib`), relocatable COFF objects (`.obj`), and `.axlib`/`.axmod` module artifacts without invoking an external C compiler, assembler, or system linker.

---

## Key Highlights

- **Self-Hosted Fixed Point (`axiom0` → `axiomc1` → `axiomc2`)**: `bootstrap/axiom0` (C11) is permanently frozen at the Phase 10 bootstrap boundary (`SPEC-20`). All post-bootstrap language, optimizer, linker, stdlib, and tooling features live exclusively in `compiler/` and `std/`. During bootstrap verification, host C compilers and linkers are stripped from `PATH` to guarantee hermetic code generation.
- **Capability-Based Ownership & Safety**: Deterministic drop elaboration, move tracking, and explicit read/write view capabilities (`view<T>`, `mut_view<T>`) verified on Mid-level IR (`MIR`) prior to interpretation or native codegen (`SPEC-11`), paired with scoped `unsafe`, raw pointers, `@at(...)` fixed-address bindings, and `extern "C"` / `extern "system"` FFI.
- **Numerics & SIMD**: Integers up to 128 bits, IEEE-754 `f16`/`f32`/`f64`, portable vector types and masks, SSE2/SSE4.1/AVX2/FMA3 code generation, per-function `@target_feature(...)`, and `@multiversion` clones selected at run time from CPU feature detection.
- **Freestanding & Hardened Builds**: `--profile freestanding|kernel` images with zero imports, user-supplied `@panic_handler` (message plus `file:line:col`) and `@global_allocator`; safety profiles (`--safety-profile safe|system|sandbox`), constant-time `Secret<T>`, and `--hardened` (Intel CET, type-hash CFI, stack canaries, stack-clash guards).
- **Clean, Unambiguous Syntax**:
  - Variable binding and assignment use `=` exclusively (no `:=`, no `var`).
  - Module, type, enum, and member paths use `.` exclusively (no `::`).
- **Dual Execution Engines (Differential Parity)**: Every runnable program can execute in the deterministic `MIR` interpreter (`run --interp`) and as a standalone CRT-free native binary (`build` / `run` at `-O0` and `-O1`), continuously cross-checked byte-for-byte on exit codes, `stdout`, and `stderr`.
- **Direct Native Backend & Linker**: Target-independent Low-level IR (`LIR`), ABI lowering, Optimizer 2.0 (`OptIR`/SSA, `MemorySSA`, alias/escape analysis, SROA, inlining, devirtualization, loop optimizations/BCE, vectorization), linear-scan register allocation, machine-IR verification, a direct x86-64 machine-code encoder (cross-checked against GNU `as` across 10,000+ instruction vectors), COFF writer, and built-in PE32+ `.exe`/`.dll`/`.lib` linker.
- **Deterministic Byte-Exact Output**: `stdout` and `stderr` use binary mode on Windows (`\n` only, never `\r\n`), object/PE timestamps and checksums are zeroed (`SOURCE_DATE_EPOCH=0`), and Stage-1 vs Stage-2 outputs are byte-for-byte identical.

```axiom
module main

pub fn main() -> i32 {
    print("Xin chào thế giới\n");
    0
}
```

---

## Project Status & Roadmap

_Last updated: 2026-12-15._

**What works today:** The self-hosted `axiomc` compiler runs on Windows x64 and x86-64 Linux. It compiles Axiom programs, and itself to a byte-identical Stage-2/Stage-3 fixed point, into native PE32+ `.exe`, `.dll`, `.lib`, and COFF `.obj` artifacts (and into static ELF executables on and for x86-64 Linux, see [Ubuntu](#ubuntu)), and runs programs in the deterministic MIR interpreter (`run --interp`). Phases **P0–P12**, **P15**, **P18**, and **P19** are complete; the most recent gates are **P11** (concurrency & async) and **P12** (numeric, floating point & SIMD).

**In progress:**
- **P13**: the unsafe model, volatile/MMIO, freestanding, and security epics are implemented. Native unwinding is still open: `--panic unwind` and `std.panic.catch_unwind` currently unwind in the MIR interpreter only. The remaining `@at` fixed-address and module-relative binding work is also open.
- **P14**: `comptime` functions and const generics, plus the front end for generators (`gen fn` / `yield`), have landed. Reflection/derive, generator lowering, and `dyn` vtables have not.
- **P20**: workspaces, the package manager, registry, reproducible builds, ABI checks, plugins, and SDK bundles are implemented. Polyglot bindings (C header import and SDK export) remain.

**Not available yet:** The supported targets are Windows x64 and, since `P16` started, x86-64 Linux (static ELF, still incomplete). macOS Mach-O, Wasm, ARM64, and RISC-V (`P16`) have specifications but no backend. DWARF/PDB debug info (`P17`), the rest of the standard library (`P21`), GPU compute (`P22`), and the v1.0 release (`P23`) are planned.

Canonical specifications (`SPEC-*`), Architecture Decision Records (`spec/decisions/ADR-*`), requirement traceability (`spec/requirements/`), and the binding phase graph live in [`spec/ROADMAP.md`](spec/ROADMAP.md).

| Phase | Milestone | Status |
|-------|-----------|--------|
| **P0–P9** | Kernel, lexer/parser, resolver/HIR, typechecker/traits/generics, ownership/capabilities/drop, MIR interpreter, x86-64 native backend, FFI, self-host `std` subset | **Completed** |
| **P10** | Self-hosting compiler port (`compiler/`) & Stage-1/Stage-2 fixed point (`T087`; `axiom0` frozen) | **Completed** |
| **P11** | Threads, atomics, channels, structured concurrency, `async`/`await` runtime (`T311`) | **Completed** |
| **P12** | 128-bit integers, IEEE-754 floats, SIMD, AVX2/FMA3 backend, CPU feature detection & multiversioning (`T312`) | **Completed** |
| **P15** | Optimizer 2.0 (`OptIR`, `MemorySSA`, SROA, inlining/devirt, loop opts/BCE, vectorization, LTO/PGO) & linear-scan register allocation (`T315`) | **Completed** |
| **P18** | Compiler Architecture 2.0: query engine, incremental & parallel compilation, `.axlib`/`.axmod` containers, separate compilation, PE32+ `.dll` & `.lib` (`T318`) | **Completed** |
| **P19** | Developer Tooling: formatter (`fmt`), doc generator (`docgen`), LSP/VFS (`lsp`), refactoring engine (`refactor`), semantic query (`ai_query`), test runner (`T319`) | **Completed** |
| **P13** | Unsafe/UB model, volatile/MMIO, freestanding & kernel profiles, security hardening, panic strategy | **In Progress** |
| **P14** | `comptime` 2.0, reflection & derive, generators, `dyn` | **In Progress** |
| **P20** | Build graph, package manager, registry, plugins, SDK bundles; polyglot bindings remaining | **In Progress** |
| **P16** | Multi-target backends: Linux ELF, macOS Mach-O, Wasm, ARM64, RISC-V | **In Progress** (x86-64 Linux) |
| **P17, P21–P23** | DWARF/PDB debugging (`P17`), standard library completion (`P21`), GPU & heterogeneous compute (`P22`), v1.0 conformance & release freeze (`P23`) | **Planned** |

---

## Repository Layout

| Directory | Contents |
|-----------|----------|
| `compiler/` | Self-hosted `axiomc` compiler written in Axiom — see [`compiler/README.md`](compiler/README.md) for the module map, pipeline order, and core vs session-layer rules |
| `std/` | Axiom standard library written entirely in Axiom (`core/`, `alloc/`, `collections/`, `text/`, `bytes/`, `io/`, `fs/`, `path/`, `env/`, `process/`, `time/`, `thread/`, `sync/`, `future/`, `async/`, `simd/`, `security/`, `panic/`, `sys/`, `pkg/`, `vcs/`, `sdk/`, ...) |
| `examples/` | Real CLI example programs (`wc/`, `grep/`, `json_fmt/`) with READMEs and interp/native test fixtures |
| `bootstrap/axiom0/` | Frozen Stage-0 bootstrap compiler in C11 (`CMakeLists.txt`, `cmake/`, `src/<module>/`; ~37k LOC) |
| `spec/` | Normative language & compiler specifications (`SPEC-*.md`), ADRs (`spec/decisions/`), `ROADMAP.md`, and requirement catalogs (`spec/requirements/`) |
| `tests/` | ~4,200 test ids: `lex/`, `parse/`, `resolve/`, `hir/`, `typeck/`, `ui/`, `mir/`, `verify/`, `opt/`, `opt2/`, `lir/`, `mc/`, `encode/`, `obj/`, `link/`, `link2/`, `run/`, `diff/`, `std/`, `modules/`, `driver/`, `inspect/`, `conformance/`, `fuzz/`, `perf/`, `unit/`, and `selfhost/` |
| `tools/` | Build, bootstrap, test runner, dependency cache, architecture checker, requirement tracer, and gate scripts (Python 3 standard library only — zero external packages) |
| `docs/` | Original design & research corpus (read-only archive) |

---

## Compiler Pipeline

```text
.ax / axiom.toml
  └─► Lexer & Recursive-Descent Parser (compiler/lex, compiler/syntax)
  └─► Name Resolver & HIR Lowering (compiler/resolve, compiler/hir)
  └─► Type Checker, Trait Solver & Monomorphizer (compiler/types, compiler/traits)
  └─► MIR Builder, Async/Drop Elaboration, Capability/Move Checker & Verifier (compiler/mir, compiler/own, compiler/verify)
        ├─► Deterministic MIR Interpreter (`run --interp` / comptime; compiler/interp)
        └─► Optimizer 2.0 (`-O1` / `OptIR` / `MemorySSA`; compiler/opt)
              └─► LIR & Target ABI Lowering (compiler/lir, compiler/abi)
              └─► Machine IR, Linear-Scan Regalloc & Machine Verifier (compiler/backend)
              └─► Direct Machine-Code Encoder & Object Writer (compiler/obj)
              └─► Built-in PE32+ `.exe` / `.dll` / `.lib` & `.axlib` Linker (compiler/link, compiler/artifact)
```

---

## Building from Source

> **Light clone:** If you only want a lightweight working tree without fetching full historical file blobs upfront, use a blobless clone:
> ```powershell
> git clone --filter=blob:none https://github.com/sp1007/axiom.git
> ```

### Prerequisites
- **Python 3.10+** (standard library only; no `pip install` needed)
- **CMake 3.20+** and **Ninja**
- **Clang or GCC** (e.g. MSYS2 `ucrt64` on Windows) — required **only** to compile the C11 Stage-0 seed `axiom0` (and optional GNU `as`/`ld`/`objdump` differential oracle tests). Once `axiom0` is built, `axiomc` compiles itself and user programs with zero external toolchain dependencies.

### 1. Build the Self-Hosted Compiler (`axiomc`) — Recommended

`tools/build_axiomc.py` builds `axiom0` (if absent), strips external C compilers/linkers from `PATH`, compiles Stage-1 (`axiomc1.exe`) using `axiom0`, and compiles Stage-2 (`axiomc2.exe` / `axiomc.exe`) using `axiomc1`:

```powershell
python tools/build_axiomc.py --out build
build/axiomc2.exe version
```

Useful flags for `tools/build_axiomc.py`:
- `--stage 1` — build up to `axiomc1.exe` only (fast local iteration on `compiler/` changes)
- `--stage 2` — build through Stage-2 `axiomc2.exe` (default)
- `--force` — force a clean rebuild even when `build/axiomc2.exe` is newer than `compiler/**` and `std/**`

### 2. Build Stage-0 (`axiom0`) Only

```powershell
cmake -S bootstrap/axiom0 -B build -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
```

CMake options for `bootstrap/axiom0`: `-DCMAKE_BUILD_TYPE=Debug|Release`, `-DAX_WERROR=ON|OFF` (strict C11 `-Wall -Wextra -Wpedantic` by default), `-DAX_SANITIZE=ON` (ASan + UBSan where supported). Build directories (`build/`, `build-*/`) are git-ignored.

---

## Ubuntu

Axiom can be built and used on x86-64 Ubuntu. No C compiler, CMake or Ninja is needed: the repository holds a compressed
Linux compiler ([`bootstrap/seed/`](bootstrap/seed/README.md)) whose hash is checked before it is run.

Install the packages (`binutils` is used only by some tests):

```bash
sudo apt install git python3 python-is-python3 binutils
```

Clone and build. The build compiles the compiler three times and checks that the last two results are identical; it
takes about 15 minutes and 1 GB of free memory:

```bash
git clone https://github.com/sp1007/axiom.git
cd axiom
python tools/build_axiomc.py
build/axiomc2 version
```

First program:

```bash
printf 'module main\npub fn main() -> i32 { print("Xin chào thế giới\\n"); 0 }\n' > hello.ax
build/axiomc2 build -o hello hello.ax
./hello
build/axiomc2 run hello.ax
```

Tests:

```bash
python tools/axtest.py --compiler build/axiomc2 --build-dir build -j 2 run/basic
```

What differs from Windows:

- The programs are `build/axiomc` and `build/axiomc2`, without `.exe`; there is no `axiom0` and no `axiomc1`.
- Without `--target` the compiler builds for the system it runs on, so no `--target` is needed. From Windows, `--target x86_64-linux`
  builds a Linux program.
- Linux programs are static ELF executables. Parts of the standard library (threads among them) are not there yet, and
  not every test group runs on Ubuntu yet.

---

## CLI Usage

```powershell
# Type-check a single file or an `axiom.toml` package
build/axiomc2.exe check path/to/main.ax
build/axiomc2.exe check --json path/to/main.ax

# Compile a standalone native PE32+ executable (no external linker or CRT)
build/axiomc2.exe build -o app.exe path/to/main.ax
build/axiomc2.exe build -O1 -o app.exe path/to/main.ax

# Emit a relocatable COFF object (.obj) or PE32+ DLL + import library (.dll + .lib)
build/axiomc2.exe build --emit=obj -o mod.obj path/to/mod.ax
build/axiomc2.exe build --kind dll -o plugin.dll path/to/plugin.ax

# Enable CPU features, or build a hardened binary
build/axiomc2.exe build -O1 --target-feature=+avx2,+fma -o app.exe path/to/main.ax
build/axiomc2.exe build --hardened -o app.exe path/to/main.ax

# Build a freestanding image (no OS imports)
build/axiomc2.exe build --profile freestanding -o image.exe path/to/boot.ax

# Compile and run (native by default, or via the MIR interpreter)
build/axiomc2.exe run path/to/main.ax
build/axiomc2.exe run --interp path/to/main.ax

# Inspect intermediate representations
# (<name>: tokens | ast | resolved | hir | thir | mir | mir-opt | optir | memssa | async-layout | lir | mi | mc | obj)
build/axiomc2.exe inspect --emit=mir path/to/main.ax
```

### Exit Codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Source/compile error diagnostics reported |
| `2` | CLI usage error (unknown command/flag or missing argument) |
| `3` | Internal compiler error (ICE) |
| `101` | Runtime panic in an executed Axiom program (`assert` / `panic`) |

---

## Examples

The [`examples/`](examples) directory contains three standalone CLI utilities written in Axiom using only `std/` APIs, runnable both via the MIR interpreter (`run --interp`) and as standalone native PE32+ executables (`build`):

- [`examples/wc/`](examples/wc/README.md) — line, word, UTF-8 character, and byte counter (`wc`-style table + `total` row, file args or `stdin`)
- [`examples/grep/`](examples/grep/README.md) — substring search (`[-i] [-n] [-c] <pattern> <files…>`, `grep`-compatible `0`/`1`/`2` exit codes)
- [`examples/json_fmt/`](examples/json_fmt/README.md) — RFC 8259 JSON validator (`line:column` errors) and 2-space pretty-printer with lossless `\uXXXX` round-trip

```powershell
# 1. wc — count lines, words, UTF-8 chars, and bytes
build/axiomc2.exe build -o build/wc.exe examples/wc/main.ax
build/wc.exe tests/examples/fixtures/hello_vn.txt tests/examples/fixtures/ascii.txt
#        2       7      36      41 tests/examples/fixtures/hello_vn.txt
#        3       5      29      29 tests/examples/fixtures/ascii.txt
#        5      12      65      70 total

# 2. grep — case-insensitive (-i) search with line numbers (-n)
build/axiomc2.exe build -o build/grep.exe examples/grep/main.ax
build/grep.exe -in "alpha" tests/examples/fixtures/ascii.txt
# 1:Alpha Beta
# 2:alpha gamma

# 3. json_fmt — validate and pretty-print JSON (or run directly in the MIR interpreter)
build/axiomc2.exe run --interp examples/json_fmt/main.ax -- tests/examples/fixtures/sample.json
# {
#   "greeting": "Xin chào thế giới",
#   "escape": "hello \u0041\u1234",
#   "nums": [
#     1,
#     -2.5,
#     true,
#     false,
#     null,
#     {}
#   ],
#   "empty": []
# }
```

---

## Testing & Verification

All test and verification tools live in `tools/` and use Python 3's standard library exclusively:

```powershell
# List all discovered tests (~4,200 test ids, ~8,800 entries across interp, native, and native-O1 modes)
python tools/axtest.py --list

# Run specific test groups against the Stage-2 self-hosted compiler (use -j 2 on 4-core/16 GB hosts)
python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 run/str ui/typeck diff/opt

# Enforce compiler module layer boundaries (acyclic dependency graph)
python tools/archcheck.py

# Verify all self-host single-file test bundles match live compiler/ sources
python tools/axtest.py --compiler build/axiomc2.exe --build-dir build -j 2 selfhost/bundles_current.test

# Verify stage-0 / stage-1 / stage-2 bootstrap & binary determinism parity
python tools/axtest.py --compiler build/axiomc2.exe --build-dir build -j 2 selfhost/stage1/stage1_bootstrap.test

# Check requirement traceability coverage against spec/requirements/CATALOG.md
python tools/reqcov.py
```

Key testing invariants:
- **Generated Selfhost Bundles (`tools/gen_selfhost_bundles.py`)**: Selfhost test bundles (`tests/selfhost/generated-files.txt`, ~121 MB) are build products, not committed; the first test run generates them automatically (~70 s, stamped at `tests/selfhost/.bundles.stamp`).
- **Observable Native Evidence (`WEAK-NATIVE 0`)**: Native `run` tests must verify an observable outcome (exact `// stdout:`, `// stderr:`, `stdout-contains:`, non-zero `// exit:`, or `test: diff` agreement against `--interp`), never a bare exit-code `0` alone.
- **Content-Addressed Test Cache (`tools/axtest_cache.py`)**: Caches deterministic test outcomes keyed by `sha256(compiler)` and exact transitive source/fixture dependencies (`--no-cache` forces a cold run; `--gate` re-verifies a deterministic random sample fresh).
- **Binary Fixtures Policy**: Compiled artifacts (`*.exe`, `*.obj`, `*.dll`, `*.lib`, `*.pdb`) are git-ignored everywhere except under `tests/**/fixtures/` (marked `binary` in `.gitattributes`). All source, spec, and test files enforce LF (`\n`) line endings.
- **Full CI Script**: `powershell -File tools/ci.ps1` (Windows) or `bash tools/ci.sh` (POSIX).

---

## Continuous integration

The badge above is the [`CI` workflow](.github/workflows/ci.yml) (push to `main`, pull requests, manual dispatch) on one
`windows-latest` job. It runs, in this order, and fails on the first problem:

1. **Bootstrap with the fixed-point check**: `python tools/build_axiomc.py --out build-ci/build --stage 3 --force` builds
   `axiom0` (C11, clang from an MSYS2 UCRT64 install), then Stage-1, Stage-2 and Stage-3 with `axiom0` -> `axiomc1` ->
   `axiomc2` -> `axiomc3`. The job fails unless `tools/bootstrap.py` prints `FIXED-POINT (...) OK`, i.e. the Stage-2 and
   Stage-3 compilers are byte-identical.
2. **A fixed test subset**: `python tools/ci_hosted.py --compiler build-ci/build/axiomc.exe` runs the ids selected by
   [`tests/ci-hosted.list`](tests/ci-hosted.list) with `tools/axtest.py -j 2 --timeout-scale 3 --no-cache` (about 3,550
   test ids: every `always:` id of `tests/smoke.list`, the smoke draw with `--seed 0`, and whole groups such as
   `run/basic`, `run/str`, `ui`, `diff`, `mir`, `lex`, `lir`, `mc`, `opt`, `std/core` and the rest of the cheap groups),
   followed by `python tools/archcheck.py`. `python tools/ci_hosted.py --check` validates the list; `--dry-run` prints the
   ids. The subset leaves out `perf/**`, every id of `_workspaces/baseline-failures.txt`, the heavy `selfhost/**` bundles,
   the ids measured above 120 s, and tests that need GNU `ld`/`gcc`/`objdump`, WSL or QEMU.
3. Logs, the stage hashes and the selected ids are uploaded as the `ci-logs-windows-x64` artifact.

The **full suite** (about 8,800 test entries including the selfhost bundles, many minutes each) does **not** run on a
hosted runner; it runs locally as the maintainers' periodic Tier-1 (non-selfhost sweep) and Tier-2 (phase-gate, `--no-cache`) full runs. Tags `v*` run the
[`Release` workflow](.github/workflows/release.yml), which repeats the bootstrap and attaches
`axiom-<tag>-windows-x64.zip` (`axiomc.exe`, `std/`, `LICENSE`, `NOTICE`, `README.md`) to the GitHub release.

---

## License

Licensed under the [Apache License, Version 2.0](LICENSE) (see also [`NOTICE`](NOTICE)).
