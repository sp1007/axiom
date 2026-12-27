# T066c — QA Report

## Round 0

### Gate Summary
- **Snapshot:** `build-snap-T066c/` (HEAD `5cd32b187a4d` + T066c's 6 files, bundles regenerated)
- **Compiler under test:** `build-snap-T066c/build/axiomc2.exe` (11347456 bytes)
- **Scope:** `taskctl.py changes T066c`, `taskgate.py`, `harness_check.py`, `SPEC-80 §3` (`AXS-ELFS-021..026, -028, -029`) & ADR-0068 verification, WSL binutils oracle comparison, and `.bss` round-trip check.

### Automated Checks

1. **`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T066c`** (from repo root): exit 0, zero `REFUSED` lines.
   - `stage _workspaces/reports/T066c-report.md`
   - `stage compiler/elf/archive.ax`
   - `stage compiler/elf/object.ax`
   - `stage tests/obj/elf_object/elf_obj_probe.ax.in`
   - `stage tests/obj/elf_object/elf_object.test`
   - `stage tests/obj/elf_object/elf_object_oracle.py`
2. **`python .claude/skills/axiom-tasks/scripts/harness_check.py`** (inside `build-snap-T066c/`): exit 0, `HARNESS OK`.
   - `WARN .claude/settings.json: optional PreToolUse guard hook (guard.py) not enabled`
3. **`taskgate.py`** (inside `build-snap-T066c/`):

```text
### taskgate T066c (`tools/taskgate.py`), compiler `D:/projects/compiler/new lang/build-snap-T066c/build/axiomc2.exe`

- root `D:/projects/compiler/new lang/build-snap-T066c`, HEAD `5cd32b187a4d`, compiler `D:/projects/compiler/new lang/build-snap-T066c/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 6.9 GB (0.8 x 8.7 GB available at start); peak reserved 1.0 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 6 file(s) (working tree of build-snap-T066c vs HEAD)
  - `_workspaces/reports/T066c-report.md`
  - `compiler/elf/archive.ax`
  - `compiler/elf/object.ax`
  - `tests/obj/elf_object/elf_obj_probe.ax.in`
  - `tests/obj/elf_object/elf_object.test`
  - `tests/obj/elf_object/elf_object_oracle.py`
- planned: 43 ids (own 1, affected 5, smoke 38; deduplicated), 1 under selfhost/; ETA <= 1m04s at -j 2 (history for 42 of 43 ids)
- wall time: 95.5 s (axtest 78.4 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| affected | 5 | 5 | 5 | 0 | 0 | 0 | 0 |
| smoke | 38 | 61 | 61 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 43 | 66 | 66 | 0 | 0 | 0 | 0 |

Affected-set derivation:
- `build/stage1_bundle/stub_mechanism.test` <- test: cache-inputs: compiler names compiler/elf/archive.ax (+1 more)
- `link/elf_image/elf_image.test` <- compiler: map compiler/elf -> tests/link/elf_image (compiler/elf/archive.ax) (+1 more)
- `link/elf_image/qa_bounds.test` <- compiler: map compiler/elf -> tests/link/elf_image (compiler/elf/archive.ax) (+1 more)
- `link/elf_image/qa_sections.test` <- compiler: map compiler/elf -> tests/link/elf_image (compiler/elf/archive.ax) (+1 more)
- `obj/elf_object/elf_object.test` <- test: tests/obj/elf_object/elf_obj_probe.ax.in is in the test's directory (+2 more)
- no-op (select nothing): `_workspaces/reports/T066c-report.md`
- unmatched changed files: none

Cache: CACHED 0, miss 13, uncacheable 17, stored 13, dep_source exact, verification sample seed=1620131922 n=13 of 13 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T066c\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 65 s
memgate: PASS (exit 0, 8.0 s, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

axtest: `TOTAL 66 PASS 66 FAIL 0 SKIP 0 XFAIL 0` (exit 0)
TASKGATE T066c exit=0
```

### Acceptance Criteria Verification

1. **`compiler/elf/object.ax` (`AXS-ELFS-021..026, -028`)**:
   - Direct `readelf -S/-s/-r -W` comparison of `synth1.o` vs `synth_rt.o` in WSL: all 13 sections, 5 relocations (`R_X86_64_PLT32`, `R_X86_64_PC32`, `R_X86_64_32`, `R_X86_64_32S`, `R_X86_64_64`), and 16 symbols match identically.
   - Local-before-global `.symtab` invariant satisfied (`sh_info = 9`, entries 0..8 `STB_LOCAL`, 9..15 `STB_GLOBAL`/`STB_WEAK`).
   - `SHN_ABS` (`LAPIC_BASE = 0x00000000fee00000`), `SHT_GROUP` (`GRP_COMDAT`, `.text.comdat_fn` with `AXG`), `STB_WEAK` (`weak_hook`), and non-allocated `.axmeta` (`PROGBITS`, empty `Flg`, no `SHF_ALLOC`) verified.
   - Real Axiom program (`real_prog.ax`) compiled with `--emit=obj`, converted to ELF64, round-tripped, checked warning-free with `readelf -a`/`nm`/`objdump -dr`, linked with GNU `ld -static` + ADR-0068 `_start` stub, and executed in WSL via `wsl.exe --exec` verifying UTF-8 stdout, `1234567\n`, and exit code `42` (PASS inside `obj/elf_object/elf_object.test`).
   - **FAIL** on `SHT_NOBITS` (`.bss`) size preservation during round-trip — see Finding 1 below.
2. **`compiler/elf/archive.ax` (`AXS-ELFS-029`)**:
   - Deterministic output (byte-identical), short + long (>15-char) filenames via `//` table, big-endian `/` symbol table, `gnu_ar_find_symbol`, GNU `ar t` / `nm --print-armap` compatibility, and reading GNU `ar rcs` output verified via `obj/elf_object/elf_object.test` (PASS).
3. **Negative tests**:
   - Empty, truncated, bad magic, `ELFCLASS32`, `ELFDATA2MSB`, `ET_EXEC`, `EM_AARCH64`, truncated archive, bad archive magic, corrupt `` `\n `` trailer, corrupt decimal size, corrupt `/` symbol count all rejected with expected error codes (PASS).
4. **Fixed-point / archcheck / harness / WEAK-NATIVE**:
   - `FIXED-POINT (O1) OK` recorded in `T066c-report.md` (sha256 `8ca2cdfd0dc55b8b4a22fa7864a4aafe5e6b299d84471acf95be8dbda0808fcf`).
   - `archcheck`: 293 files scanned, 0 violations.
   - `harness_check.py`: `HARNESS OK`.
   - `WEAK-NATIVE`: 0 in the task's own/changed tests.

### Findings

1. **`compiler/elf/object.ax:1367-1416`, `compiler/elf/object.ax:494-510` — `SHT_NOBITS` (`.bss`) section `sh_size` is dropped on round-trip for unsized `.bss` symbols / trailing padding**
   - **Expected (`SPEC-80 AXS-ELFS-028`):** Reading an ELF64 `ET_REL` object (including GNU `as` output) and writing it back preserves the `sh_size` of `SHT_NOBITS` (`.bss`) sections.
   - **Actual:** `elf_obj_read_from_buf_ext` skips `section_append_bytes` for `SHT_NOBITS` without recording `sh_size_u64` anywhere (since `ObjModel`'s `Section` has no separate `nobits_size` field). On write, `elf_obj_write_to_buf_ext` calls `elf_compute_bss_size`, which only computes `max(sec.bytes_len, max(sym.value + sym.size))`. When a `.bss` symbol has `st_size = 0` (standard for GNU `as` `.skip`/`.space` labels without `.size`) or there is trailing `.bss` padding, `sh_size` silently shrinks.
   - **Repro (using the test's own `FOREIGN_ASM_S` GNU `as` fixture in `tests/obj/elf_object/elf_object_oracle.py`):**
     ```text
     === ORIGINAL foreign.o .bss ===
       [ 5] .bss              NOBITS          0000000000000000 000062 000010 00  WA  0   0  1
     === ROUNDTRIPPED foreign_rt.o .bss ===
       [ 3] .bss              NOBITS          0000000000000000 000062 000000 00  WA  0   0  1
     ```
     Original `foreign.o` has `.bss` `sh_size = 0x10` (16 bytes); after `elf_obj_read_from_buf_ext` + `elf_obj_write_to_buf_ext`, `foreign_rt.o` has `.bss` `sh_size = 0x00` (0 bytes).
   - **Suggested fix (within T066c `paths:`):** Record per-section `nobits_sizes` in `ElfReadInfo` (without modifying `compiler/obj/coff.ax`), pass it when writing back in `elf_obj_write_to_buf_ext`, and add an assertion in `tests/obj/elf_object/elf_object_oracle.py` verifying that `foreign_rt.o`'s `.bss` `sh_size` matches `foreign.o`'s `0x10`.

### Notes (non-blocking)
- `clang` is not installed in WSL, so the optional `clang --target=x86_64-linux-gnu -c` branch in `elf_object_oracle.py` was skipped cleanly.
- In `tests/obj/elf_object/elf_object_oracle.py`, the `readelf -S -W` `.axmeta` flag check uses `if len(parts) >= 11:`, which is skipped when `Flg` is empty (10 tokens). Checking the column directly against `readelf -S -W` header positions or confirming `0` via `sh_flags` from binary bytes would make it stricter.

## Files changed
(none — no adversarial test files added in main tree this round)

VERDICT: FAIL round=0

## Round 1

### Gate Summary
- **Snapshot:** `build-snap-T066c/` (HEAD `5cd32b187a4d` + T066c's Round 1 changes, bundles regenerated)
- **Compiler under test:** `build-snap-T066c/build/axiomc2.exe`
- **Scope:** Re-gate after fix round 1 verifying Round 0 Finding 1 (`SHT_NOBITS` `.bss` `sh_size` preservation across round-trip), `taskctl.py changes T066c`, `harness_check.py`, `archcheck.py`, and full `taskgate.py --task T066c`.

### Finding 1 Audit & Verification
1. **Code audit (`compiler/elf/object.ax`):**
   - `ElfNobitsSize { sec_id: SectionId, size: u64 }` is a plain value struct with no owned allocations.
   - `ElfReadInfo` initializes `nobits_sizes = 0`, `nobits_len = 0`, `nobits_cap = 0` in `elf_read_info_new()`.
   - `elf_read_info_free()` frees `coff_mul_usize(info.nobits_cap, size_of<ElfNobitsSize>())` with `align_of<ElfNobitsSize>()` when `nobits_cap > 0 && ptr != 0` and zeroes the fields (matches allocation, no leaks, safe to double-free).
   - `elf_read_info_push_nobits()` grows geometrically (`4 -> 8 -> ...`), copies existing entries, frees the old buffer, and records every `SHT_NOBITS` section including zero-size sections and multiple `SHT_NOBITS` sections keyed by unique `SectionId`.
   - `elf_lookup_nobits_size()` handles null/empty safely and returns `0u64` if absent.
   - `elf_obj_write_to_buf_full()` emits `max(elf_compute_bss_size(...), explicit_sz)` for `SHT_NOBITS` `sh_size`; `elf_obj_write_to_buf_ext()` delegates to it cleanly with null/0.
   - `tests/obj/elf_object/elf_obj_probe.ax.in` `cmd_roundtrip` passes `info.nobits_sizes` / `info.nobits_len` to `elf_obj_write_to_buf_full()`.
2. **Regression & non-blocking note verification (`tests/obj/elf_object/elf_object_oracle.py`):**
   - Confirmed lines 318-323 run `readelf -S -W` on `foreign_rt.o` in WSL and assert exactly one `.bss` `NOBITS` section containing `000010` (`sh_size == 0x10`, matching `foreign.o` even though `gas_bss` has `st_size == 0`).
   - Confirmed `.axmeta` `sh_type == 1` (`SHT_PROGBITS`) and `sh_flags == 0` check now unpacks `Elf64_Shdr` directly from binary bytes (resolving Round 0 note).
   - `obj/elf_object/elf_object.test` ran fresh and passed inside `taskgate.py` (`[1/43] PASS obj/elf_object/elf_object.test (22.1s)`).

### Automated Checks

1. **`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T066c`** (from repo root): exit 0, 0 `REFUSED` lines.
   - `stage _workspaces/reports/T066c-qa.md`
   - `stage _workspaces/reports/T066c-report.md`
   - `stage compiler/elf/archive.ax`
   - `stage compiler/elf/object.ax`
   - `stage tests/obj/elf_object/elf_obj_probe.ax.in`
   - `stage tests/obj/elf_object/elf_object.test`
   - `stage tests/obj/elf_object/elf_object_oracle.py`
2. **`python .claude/skills/axiom-tasks/scripts/harness_check.py`** (from repo root): exit 0, `HARNESS OK` (warning only for optional `guard.py` hook).
3. **`python build-snap-T066c/tools/archcheck.py`**: exit 0, `archcheck: 293 files scanned, 0 violations`.
4. **`taskgate.py`** (inside `build-snap-T066c/` with `--cache-dir ..\_workspaces\artifacts\compiler-cache`):

```text
### taskgate T066c (`tools/taskgate.py`), compiler `D:/projects/compiler/new lang/build-snap-T066c/build/axiomc2.exe`

- root `D:/projects/compiler/new lang/build-snap-T066c`, HEAD `5cd32b187a4d`, compiler `D:/projects/compiler/new lang/build-snap-T066c/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 6.4 GB (0.8 x 8.0 GB available at start); peak reserved 0.5 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 7 file(s) (working tree of build-snap-T066c vs HEAD)
  - `_workspaces/reports/T066c-qa.md`
  - `_workspaces/reports/T066c-report.md`
  - `compiler/elf/archive.ax`
  - `compiler/elf/object.ax`
  - `tests/obj/elf_object/elf_obj_probe.ax.in`
  - `tests/obj/elf_object/elf_object.test`
  - `tests/obj/elf_object/elf_object_oracle.py`
- planned: 43 ids (own 1, affected 5, smoke 38; deduplicated), 1 under selfhost/; ETA <= 1m13s at -j 2
- wall time: 113.6 s (axtest 88.8 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| affected | 5 | 5 | 5 | 0 | 0 | 0 | 0 |
| smoke | 38 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 43 | 64 | 64 | 0 | 0 | 0 | 0 |

Affected-set derivation:
- `build/stage1_bundle/stub_mechanism.test` <- test: cache-inputs: compiler names compiler/elf/archive.ax (+1 more)
- `link/elf_image/elf_image.test` <- compiler: map compiler/elf -> tests/link/elf_image (compiler/elf/archive.ax) (+1 more)
- `link/elf_image/qa_bounds.test` <- compiler: map compiler/elf -> tests/link/elf_image (compiler/elf/archive.ax) (+1 more)
- `link/elf_image/qa_sections.test` <- compiler: map compiler/elf -> tests/link/elf_image (compiler/elf/archive.ax) (+1 more)
- `obj/elf_object/elf_object.test` <- test: tests/obj/elf_object/elf_obj_probe.ax.in is in the test's directory (+2 more)
- no-op (select nothing): `_workspaces/reports/T066c-qa.md`, `_workspaces/reports/T066c-report.md`
- unmatched changed files: none

Cache: CACHED 0, miss 7, uncacheable 17, stored 7, dep_source exact, verification sample seed=285752460 n=19 of 19 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T066c\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 74 s
memgate: PASS (exit 0, 9.1 s, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.9 (-1.9 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

axtest: `TOTAL 64 PASS 64 FAIL 0 SKIP 0 XFAIL 0` (exit 0)
TASKGATE T066c exit=0
```

### Findings
None. Round 0 Finding 1 is cleanly fixed.

## Files changed
(none — no additional files written in main tree)

VERDICT: PASS round=1
