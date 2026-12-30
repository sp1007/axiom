# E16.9 — Linux x86-64 static ELF conformance suite (T652)

Certifies epic E16.9 against `spec/SPEC-80-linux-x86-64-elf-static.md` as amended by
`spec/decisions/ADR-0068-linux-host-first.md`. Dynamic ELF is out of scope (T660).

## How to run

```bash
python3 tools/axtest.py --filter conformance/p16/e16_9_linux_x64_static
```

Each oracle is also runnable directly: `python3 <oracle>.py <compiler> <root> <tmp>`.
Linux programs run natively on a Linux host and through `wsl.exe --exec` on a Windows
host (never `wsl.exe -- bash -c`, which expands `$` twice). Without a Linux runner the
manifests SKIP (`skip-unless: runner linux`); a skip is not a pass. The C-boundary oracle
needs `clang` on PATH as the independent ABI oracle and fails without it.

| Oracle | Scope |
|---|---|
| `c_boundary.py` | SysV C boundary matrix: 1..10 integer and 1..10 float arguments in both directions, register-exhaustion aggregates, every eightbyte struct class as argument and result, `sret`, narrow integers, `i128`, callbacks, callee-saved preservation, stack alignment/DF read by assembly, variadic `AL` read by assembly, `extern "system"` = SysV, `extern "win64"` = Win64 (against clang `ms_abi`) |
| `elf_structure.py` | ELF64 headers/segments/permissions/symbols/relocations parsed from the gABI, W^X, `PT_GNU_STACK`, no `PT_INTERP`/`PT_DYNAMIC`, determinism (repeat, target aliases, different directory, multi-module vs `--low-memory`), GNU `ar` archive + `-L`/`-l`, default artifact names, default target, freestanding/kernel entry, hosted `@at` mapping, `readelf -a` cross-check |
| `interp_native.py` | `--interp` against native Linux (-O0 and -O1) on the same programs: UTF-8 output, arguments, environment, files, heap, threads, panic exit 101. Exit code and stdout bytes must agree in all three modes and with the expected value |
| `rejections.py` | Everything `x86_64-linux` must refuse (AXS-ELFS-058) plus corrupt/unsupported foreign ELF objects mutated one property at a time, link resolution and driver diagnostics. Each case must fail with the named code and leave no output file |
| `bench.py` | P15 benchmarks (`tools/bench/bench_*.ax`) at -O1 for Linux and, on a Windows host, Windows on the same machine (ADR-0068 D2 revisit). No limit; numbers recorded below |
| `host_independence.py` | Standalone SHA-256 manifest for cross-host byte identity (AXS-ELFS-061). Run on both hosts from the same commit and compare; one host cannot prove the other |

Oracles print `NOT-CHECKED` for legs this host cannot execute and `FINDING` for measured
deviations from SPEC-80. Neither is counted as a pass.

## Rule map: AXS-ELFS-001..062

"Suite" = checked by an oracle above. "Delivered by" = the task/suite that carries the
proof where this suite does not repeat it.

| Rule | Covered by |
|---|---|
| 001 target record, aliases | Suite: `elf_structure` (aliases byte-identical, default target) |
| 002 shared x86-64 backend | Suite: `elf_structure` (same source → ELF and PE, provider names); delivered by T066/T651 |
| 003 profiles, invariant semantics | Suite: `elf_structure` (freestanding/kernel), `rejections` (freestanding import), `interp_native` |
| 004 freestanding entry, no global ctors | Suite: `elf_structure`; `rejections` (C constructors refused) |
| 005 16-byte stack alignment | Suite: `c_boundary` (assembly reads RSP at C entry, incl. deep recursion) |
| 006 red zone | Delivered by T066 (Axiom convention never uses one, ADR-0068 D2); not directly observable here |
| 007 zero shadow space, stack args | Suite: `c_boundary` (exhaustion patterns) |
| 008 direct object emission | Suite: `elf_structure` (`.o` parsed, `readelf` clean) |
| 009 deterministic ELF | Suite: `elf_structure` |
| 010 integer argument registers | Suite: `c_boundary` (1..10, both directions) |
| 011 float/vector registers | Suite: `c_boundary` (f32/f64 1..10); v128/v256/f16 delivered by `tests/run/linux_c_abi` (T066) |
| 012 i128 / fat pointers | Suite: `c_boundary` (i128 in register/stack positions); fat pointers delivered by `tests/run/linux_c_abi/qa_sysv_edge` |
| 013 eightbyte classification | Suite: `c_boundary` (all classes, packed aligned/unaligned, nested, arrays) |
| 014 register returns | Suite: `c_boundary` |
| 015 hidden sret | Suite: `c_boundary` (incl. sret shifting explicit registers, sret callback) |
| 016 caller-saved / clobbers | Suite: `c_boundary` (clobbering C callee, live values across) |
| 017 callee-saved | Suite: `c_boundary` (RBX/R12–R15 around Axiom definitions) |
| 018 parallel copies | Delivered by T066 fuzz (`tests/run/linux_c_abi/qa_sysv_fuzz*`); exercised by the whole matrix |
| 019 variadic AL | Suite: `c_boundary` (AL read by assembly: 0/1/3/8, struct counts) |
| 020 C/system/win64 mapping | Suite: `c_boundary` (`"system"` is SysV, `"win64"` is Win64 vs clang `ms_abi`) |
| 021 ET_REL header | Suite: `elf_structure` |
| 022 section table | Suite: `elf_structure` — FINDING: the `.o` names the read-only section `.rdata`, not `.rodata` |
| 023 `.axmeta` non-alloc, stripped in image | Suite: `elf_structure` |
| 024 symbol table, local-before-global | Suite: `elf_structure` |
| 025 `@at` SHN_ABS | FINDING: a source-level `@at` overlay becomes a `.bss` symbol plus hosted mapping metadata, no `SHN_ABS` in the `.o`; writer-level `SHN_ABS` delivered by `tests/obj/elf_object` (T066c). Hosted `@at` read/write checked in `elf_structure` |
| 026 relocations | Suite: `elf_structure` (types in the SPEC-80 set, PC32/PLT32 addend) |
| 027 relocation overflow | Delivered by `tests/link/elf_image/qa_bounds` (T066b) |
| 028 reader round-trip, corrupt objects | Suite: `rejections` (mutations); round-trip delivered by `tests/obj/elf_object` |
| 029 GNU ar archives | Suite: `elf_structure` (deterministic headers, symbol index, `-L`/`-l`) |
| 030 ET_EXEC header | Suite: `elf_structure` |
| 031 PT_LOAD layout, W^X, GNU_STACK | Suite: `elf_structure` |
| 032 page congruence, overlap | Suite: `elf_structure`; overlap diagnostic in `rejections` |
| 033 `_start`, argc/argv/envp, exit | Suite: `interp_native` (args/env), `elf_structure` |
| 034 zero libc/interp | Suite: `elf_structure` |
| 035 artifact names, -L/-l | Suite: `elf_structure` (package default names/mode), `rejections` (library not found). Note: a single-file build without `-o` is refused by the driver; default names apply to package builds |
| 036 symbol resolution | Suite: `rejections` (duplicate/undefined); weak/common delivered by T066e (`tests/run/linux_c_abi/weak_common`) |
| 037 section GC | Delivered by `tests/link/elf_image` (T066b); no `--gc-sections` flag exists |
| 038 freestanding/kernel layout, pinned VMA | Suite: `elf_structure` (entry); pinned placement see 025 FINDING |
| 039 GNU tooling interop | Suite: `elf_structure` (`readelf -a`; NOT-CHECKED when readelf is absent) |
| 040 raw syscall ABI | Delivered by T651 (`tests/run/linux_sys`); exercised by every native program here |
| 041 errno mapping | Delivered by T651 (`tests/run/linux_sys/qa_linux`) |
| 042 heap mapping | Suite: `interp_native` (Vec/String/HashMap); provider detail T651 |
| 043 console/file I/O | Suite: `interp_native` |
| 044 process/args/env/exe_path | Suite: `interp_native` (args/env); exe_path delivered by `tests/run/linux_x64` |
| 045 filesystem/directory | Suite: `interp_native` (files) |
| 046 monotonic clock | Delivered by `tests/run/linux_x64` (process case) |
| 047 threads/futex | Suite: `interp_native` (spawn/join); futex/TLS delivered by `tests/run/linux_threads` (T651j) |
| 048 fibers | Delivered by `tests/run/linux_fiber` (T651k) |
| 049 aio + WSL runner | Suite: `rejections` (aio refused, T941 delivers it); runner is `common.py` (`wsl.exe --exec`) |
| 050 diagnostics | Suite: `rejections` — FINDING: `@at` overlap is `AX_UNSAFE_MISALIGNED_AT`, not `AX_LINK_AT_OVERLAP`/`AX_UNSAFE_AT_OVERLAP` |
| 051 positive examples | Suite: equivalents in `c_boundary`/`elf_structure` probes |
| 052 negative examples | Suite: `rejections` (overlap, freestanding import) |
| 053 traceability | This README |
| 054 main stack | Suite: `elf_structure` (`--stack-reserve`); detail delivered by `tests/link/elf_image` |
| 055 runtime stubs, panic 101 | Suite: `interp_native` (panic case) |
| 056 shared link model | Suite: `elf_structure` (multi-module = `--low-memory` bytes) |
| 057 provider selection | Suite: `elf_structure` (no Windows names in ELF, PE for Windows target) |
| 058 unsupported-feature errors | Suite: `rejections` |
| 059 default target/names, run refusal | Suite: `elf_structure`, `rejections` |
| 060 compiler host services | Delivered by T651e/T651f; `tools/archcheck.py` |
| 061 host independence | NOT-CHECKED cross-host here: `host_independence.py` manifest must be compared with a Windows-host run from the same commit. Same-host determinism and no-host-path checks are in `elf_structure` |
| 062 Linux self-hosting, seed | Delivered by T651g/T651h (fixed-point B == C, seed hash); not repeated here |

## Benchmark numbers (ADR-0068 D2 revisit)

Measured 2026-12-30 on the Linux VM used for T652 (AMD EPYC 9D25, Linux x86-64),
`bench.py` median of 20 process runs at -O1. These benchmarks finish in well under a
millisecond, so the numbers are dominated by process startup and do **not** by
themselves compare register conventions; they are recorded as the Linux leg only.

| Benchmark | Linux median |
|---|---|
| bench_compile_throughput | 0.0005 s |
| bench_escape_sroa_alloc | 0.0005 s |
| bench_iter_inline_devirt | 0.0004 s |
| bench_minimal_startup | 0.0003 s |
| bench_scalar_loops_bce | 0.0006 s |
| bench_simd_autovec_kernel | 0.0005 s |
| bench_sort_hash_parse | 0.0005 s |
| Windows leg (same machine) | NOT MEASURED — no Windows host in this run |

## Not verified in this suite

- Cross-host byte identity (061) and the Windows benchmark leg: need a Windows host.
- Windows-host behaviour of the oracles themselves (WSL path): the code paths exist
  (`common.py`) but were only executed on Linux for T652.
- `readelf` cross-check on hosts without binutils: printed NOT-CHECKED.
