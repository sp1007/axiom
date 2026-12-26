# T528e QA Report

## Round 0

### Checks performed

1. **Change-set check (`taskctl.py changes T528e`)**
   - Command: `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T528e`
   - Result: exit 0, 0 `REFUSED` lines. Staged files:
     - `_workspaces/reports/T528e-report.md`
     - `compiler/link/linker.ax`
     - `tests/link/pe_loader_limits/pe_loader_limits.test`
     - `tests/link/pe_loader_limits/pe_loader_limits_oracle.py`
     - `tests/link/reloc_range/reloc_range_oracle.py`
   - `git -C build-snap-T528e status --short` matched cleanly (no edits to `T558q` or `T796` files).

2. **Full `taskgate.py` in snapshot `build-snap-T528e/`**
   - Command: `python tools/taskgate.py --task T528e --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" -j 2 --json-out _workspaces/artifacts/taskgate-T528e.json`
   - Result: `TASKGATE T528e exit=0`

```
### taskgate T528e (`tools/taskgate.py`), compiler `D:/projects/compiler/new lang/build-snap-T528e/build/axiomc2.exe`

- root `D:/projects/compiler/new lang/build-snap-T528e`, HEAD `f10502fb80e7`, compiler `D:/projects/compiler/new lang/build-snap-T528e/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 5.6 GB (0.8 x 7.0 GB available at start); peak reserved 0.5 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 5 file(s) (working tree of build-snap-T528e vs HEAD)
  - `_workspaces/reports/T528e-report.md`
  - `compiler/link/linker.ax`
  - `tests/link/pe_loader_limits/pe_loader_limits.test`
  - `tests/link/pe_loader_limits/pe_loader_limits_oracle.py`
  - `tests/link/reloc_range/reloc_range_oracle.py`
- planned: 135 ids (own 3, affected 100, smoke 38; deduplicated), 6 under selfhost/; ETA <= 7m30s at -j 2
- wall time: 435.4 s (axtest 397.9 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| affected | 100 | 166 | 162 | 0 | 4 | 0 | 0 |
| smoke | 38 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 135 | 220 | 216 | 0 | 4 | 0 | 0 |

Skipped (4):
- requires axiom0-internal (excluded for this compiler): `link/link.test`, `link/local_symbols/local_symbols.test`, `link/local_symbols/qa_static_not_global.test`, `obj/cdriver_coff.test`

Cache: CACHED 0, miss 47, uncacheable 74, stored 25, dep_source exact, verification sample seed=1316411542 n=14 of 14 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T528e\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 127 s
memgate: PASS (exit 0, 8.5 s, milestone M2)

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-6.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.5 (-2.8 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

axtest: `TOTAL 220 PASS 216 FAIL 0 SKIP 4 XFAIL 0` (exit 0)
```

   - Deferred to periodic full run (4 ids): `selfhost/driver/qa_driver_full_interp.ax`, `selfhost/driver/qa_driver_full_native.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`.

3. **Acceptance criteria verification**
   - `link/pe_loader_limits/pe_loader_limits.test`: **PASS** (5.0s). Covers freestanding EXE, hosted EXE, and DLL at exact `NumberOfSections` in `{93, 94, 95, 96, 97, 195, 196, 197, 198}`, extra `.obj`, `-O1`, and `--hardened` at `{96, 197}`, exact `SizeOfImage == 0x77000000` (loads & runs returning 55), and `0x77001000` (`AX_LINK_IMAGE_TOO_LARGE`, rc=1, `data.limit == 0x77000000`, message contains `1996488704`, no output file).
   - `link/reloc_range/reloc_range.test`: **PASS** (1.3s).
   - `link/reloc_range/reloc_adversarial.test`: **PASS** (0.8s).
   - `link/fixed_addr_image/*` (all 9 tests): **PASS** (`fixed_addr_image.test`, `qa_image_mixed_sections.test`, `qa_image_many_pins.test`, `qa_image_archive_overlay.test`, `qa_image_int_addr_fn.test`, `qa_image_order.test`, plus the remaining 3 tests under `link/fixed_addr_image/`).
   - `link/dll/*` (all 5 tests incl. `gnu_ld_run.test`): **PASS**.
   - Old limit search (`LNK_PE_LOADER_IMAGE_LIMIT`, `2147483648`, `0x80000000`):
     - `compiler/link/*.ax`: only signed 32-bit `REL32` range checks (`-2147483648i64..2147483647i64`) and `pe.ax:347` ordinal flag `(1u64 << 32) | 0x80000000u64`. `LNK_PE_LOADER_IMAGE_LIMIT` is fully removed.
     - `tests/` (excl. `tests/encode/`): no test outside `tests/link/reloc_range/` pins the old PE `SizeOfImage` limit (remaining hits are `IMAGE_SCN_MEM_WRITE`, `REL32` overflow in `reloc_adversarial_oracle.py`, integer min/max tests, and lock bit flags).
   - Code review of `compiler/link/linker.ax`:
     - `linker_assign_rvas` unpinned branch uses `lnk_first_section_rva(ctx.num_sections)` for default alignments (keeping `<= 94` sections at `0x1000`) and `lnk_align_up_u64(pe_compute_headers_size(...), sa)` otherwise.
     - Single `LNK_IMAGE_SIZE_LIMIT = 0x77000000u64` constant; `linker_report_image_too_large` formats it dynamically.
     - `linker_check_image_size` checks `ctx.num_sections > LNK_PE_MAX_SECTIONS` and emits `AX_LINK_IMAGE_TOO_LARGE` without truncating to `u16`.
     - `lnk_loader_accepts` validates finished headers in both `linker_emit_pe_image_stream` (unpinned branch) and `linker_emit_dll_pe_image_hardened` (clears output buffer and reports `AX_ICE_INTERNAL` on failure); pinned branch keeps T528a's `AX_LINK_AT_UNPLACEABLE`.
     - `linker_finalize_dll_v2_with_archives_to_buf` creates `.reloc` after `linker_sort_sections_canonical` so custom `@section` entries (rank 50) stay before `.reloc`, and both DLL linkers re-check `linker_check_image_size` after `pe_populate_reloc_section`.
   - `FIXED-POINT (O1) OK` (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == 82540921d31c05d40c439f60e8217bc23ebf56f6ad1e1adc70a64452e4bf04b3`) and `STAGE0-GUARD OK` (recorded in T528e report for the snapshot build).
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (optional guard hook warning only).

4. **Native-evidence mutation spot-proof (in `build-snap-T528e/` only)**
   - Mutated `tests/link/pe_loader_limits/pe_loader_limits_oracle.py`: `run_exe(out, 42, stem)` -> `run_exe(out, 41, stem)`.
   - Command: `python tests\link\pe_loader_limits\pe_loader_limits_oracle.py build\axiomc2.exe _workspaces\artifacts\mut_tmp .`
   - Result: `MUTATED_EXIT=1`, `PE-LOADER-LIMITS FAIL: freestanding_93_std: rc=42, expected 41`.
   - Restored immediately; verified sha256 matches main tree (`85c6ce603c9071406a9eba8f885fabdc87a890caa795986f08604e83d5d5653f`).

### Findings
None.

### Follow-ups
- Pre-existing `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (T799l) was deferred by `taskgate.py` to the periodic full run and did not fail in this gate.

### Files changed
(none — no additional QA tests written)

VERDICT: PASS round=0
