# T785 report — E18.8 linker: range-checked relocation patching, `AX_LINK_RELOC_OUT_OF_RANGE` / `AX_LINK_IMAGE_TOO_LARGE`, stack-reserve pin

## Summary
Both relocation loops of the Axiom linker (`linker_apply_relocations`, `linker_apply_relocations_v2`) now go through one
helper, `linker_patch_reloc` (`compiler/link/linker.ax`), that range-checks every 32-bit field before it is written:

| type | field | check |
|---|---|---|
| `REL32`, `REL32_1..5` | signed 32-bit | `S_rva - P_rva - 4 + A` in `[-2^31, 2^31-1]` |
| `ADDR32NB` | unsigned 32-bit | `S_rva + A` in `[0, 2^32-1]` |
| `SECREL` | unsigned 32-bit | `offset-in-section + A` in `[0, 2^32-1]` |
| `ADDR32` | unsigned 32-bit | final VA `image_base + S_rva + A` in `[0, 2^32-1]` |
| `ADDR64`, `SECTION` | 64-bit / 16-bit section index | unchanged |

An overflow emits `AX_LINK_RELOC_OUT_OF_RANGE` (data: `symbol`, `section`, `offset`, `type`, `value`; human message
`relocation out of range: type 4 to 'far_sym' in section '.text' at offset 3: value 2684362745 does not fit in a signed
32-bit field`) and the link fails without writing an output file. `AX_LINK_IMAGE_TOO_LARGE` (data `size_of_image`,
`limit` = 2147483648) is emitted when the image described by the section table exceeds 2 GiB (or cannot be represented in
32-bit RVAs at all). RVA assignment (`linker_assign_rvas`) is now done in u64 and saturates instead of wrapping.
`--stack-reserve` / default pin: `SizeOfStackReserve = 0x100000`, `SizeOfStackCommit = 0x1000`, `--stack-reserve 8388608`
-> `0x800000` are asserted by the new test (no code change was needed: ADR-0064 D8 only confirms the existing defaults).

## Decisions (recorded rationale)
1. **Order of the two diagnostics.** The task text asks for `AX_LINK_IMAGE_TOO_LARGE` "before any section is patched" and
   also for case (1) (target 2.5 GiB away) to give `AX_LINK_RELOC_OUT_OF_RANGE`. A target 2.5 GiB away implies an image
   larger than 2 GiB, so both cannot hold literally. Decision: an overflowing relocation is reported first (it names the
   symbol, section, offset and value, which is the more useful diagnostic); `AX_LINK_IMAGE_TOO_LARGE` is the fallback for
   an image that is over 2 GiB while every relocation still fits (checked after the loop), and it IS raised before the
   first patch when the section table no longer fits 32-bit RVAs (>= 4 GiB). Nothing is ever emitted after either error.
2. **Huge `.bss` costs no memory.** Before T785 a merged section always owned `size` heap bytes and doubled its `u32`
   capacity in a loop that never ends for sizes above 2 GiB. `linker_append_section_data_pad` (compiler/link/pe.ax; the
   plain `linker_append_section_data` now delegates to it with pad byte 0) does its arithmetic in u64, saturates a section
   of >= 4 GiB (`AX_LINK_IMAGE_TOO_LARGE` follows) and tracks a pure-`.bss` section (CNT_UNINITIALIZED_DATA without
   CNT_INITIALIZED_DATA) by size only when it receives a zero fill of >= 1 MiB (`LNK_VIRTUAL_BSS_MIN`); later real data in
   such a section materialises zeros first. The image emitter already never writes pure-`.bss` bytes. A relocation whose
   patched field lies in such a size-only section reports `AX_LINK_BAD_OBJECT`; both object loaders no longer read
   addends from a section without bytes.
3. **`REL32_1..5` keep the pre-T785 displacement formula** (`S - P - 4 + A`, `k` not subtracted). The COFF spec subtracts
   `4 + k`; I did not change it because that alters linked bytes (the task says "range-checked", not "re-derived") and the
   existing test `tests/selfhost/link/qa_pe_headers_and_imports.ax.in` pins this formula (`REL32_1 addend -1 -> 15`).
   Follow-up candidate, not done here.
4. **`ADDR32` now fails against the default image base.** `0x140000000 + rva` never fits 32 bits, so the old silent
   truncation (`0x40001034`) is exactly the bug D7 describes. The pre-existing test above asserted that truncated value;
   I added `tests/selfhost/link/qa_pe_headers_and_imports.ax.in` to this task's `paths:` (it is the only file outside the
   original list that the change breaks) and changed it: the batch is applied against image base `0x10000000` (ADDR32 ->
   `0x10001034`), and a second `linker_apply_relocations` against the default base must fail with
   `AX_LINK_RELOC_OUT_OF_RANGE` (return codes 81/82).
5. **Case (2) is split.** "2 GiB - 4 KiB away links and runs": on this machine the Windows loader refuses to start any
   image larger than about 1.85 GiB at the fixed base `0x140000000` (no base-relocation table, no DYNAMIC_BASE): bisected
   with the pre-T785 linker, OK at `.bss` 0x76000000, `ERROR_BAD_EXE_FORMAT` (WinError 193) at 0x77000000 and above. So
   (2a) a target 2 GiB - 64 KiB away is linked and the image bytes are verified (REL32 field `0x7FFF....`, ADDR32NB field =
   the target RVA, SizeOfImage <= 2 GiB); (2b) a target 1.5 GiB away is linked AND RUN, exit code 0x5A proves the REL32
   displacement and the ADDR32NB record resolve to the same address (the generated `main` writes 0x5A to the far byte,
   reads `PEB.ImageBaseAddress`, adds the ADDR32NB value and compares with the `lea`-computed address). "Prints a
   checksum" became "exits with the checksum" because the object-only program has no imports to print with.
6. **Diagnostics plumbing.** `compiler/diag/format.ax` has no entries for any `AX_LINK_*` code (messages travel in the
   diagnostic), so no edit of it or of `tools/affected_map.txt` was needed (`compiler/link -> tests/link ...` already
   covers `tests/link/reloc_range`). `compiler/diag/code.ax` already defined both codes (114, 116); I only import them.

## Findings outside this task's paths (not edited)
- `compiler/diag/json.ax` prints `DiagDataKind.Integer` as `val as u32`: `--json` data above 4294967295 is truncated
  (e.g. `size_of_image` of a >= 4 GiB image). The human message carries the full value; the test reads it from there.
- `compiler/link/gc/mod.ax` declares its own `AX_LINK_RELOC_OUT_OF_RANGE = 137u32` while `compiler/diag/code.ax` has 114;
  the linker uses the code.ax value. Worth reconciling by whoever owns the gc module.
- `REL32_k` formula, see decision 3.
- Known residual: `import_patch_idata_rvas` / TLS / load-config patches add to RVAs before the relocation pass; for an
  image >= 4 GiB that also has `.idata` placed after the oversize section they could still add a saturated RVA (only
  reachable with a section whose own size already exceeds 4 GiB, which stops at `AX_LINK_IMAGE_TOO_LARGE`).

## Acceptance
- [x] Cases 1-4 pass with exact diagnostics / exit codes: `tests/link/reloc_range/reloc_range.test` (oracle
  `reloc_range_oracle.py`, objects from `tools/gen_coff_obj.py`, no object above 1 KiB). Observed output, case 1:
  `error[AX_LINK_RELOC_OUT_OF_RANGE]: relocation out of range: type 4 to 'far_sym' in section '.text' at offset 3: value
  2684362745 does not fit in a signed 32-bit field`; case 3: `error[AX_LINK_IMAGE_TOO_LARGE]: image too large: SizeOfImage
  3221241856 bytes exceeds the limit of 2147483648 bytes`. Passes with the stage-1, stage-2 (O1) and stage-3 (O1)
  compilers of the snapshot.
- [x] Every `pe_write_i32_le` call in `compiler/link/`: the definition `pe.ax:286` and exactly two uses, both in
  `linker_patch_reloc` (linker.ax ~1421: REL32 family after the signed check; ~1437: ADDR32NB/ADDR32/SECREL after the
  unsigned check). `grep pe_write_i32_le compiler/link` lists nothing else; the other `coff_write_u32_le/u64_le/u16_le`
  calls in `compiler/link/` write PE directory structures (idata, edata, TLS, load config, stub-internal jumps), not
  relocation fields. `ADDR64` / `SECTION` writes are 64-bit / 16-bit and need no 32-bit check.
- [x] Mutation proof: the REL32 range condition replaced by `if false` (bundle patched, rebuilt with the snapshot
  compiler, then the oracle run): FAIL by output, `expected AX_LINK_RELOC_OUT_OF_RANGE first, got AX_LINK_IMAGE_TOO_LARGE`
  (the secondary size check still stops the link, so it is not a crash and not a silent success). The pre-T785 linker
  cannot serve as the mutation (it loops forever on a 2.5 GiB `.bss`).
- [x] Self-host fixed point: `build_axiomc.py --stage 3 --opt both` -> `FIXED-POINT (O1) OK`
  (sha256 2cab7a36741a23d0...), `FIXED-POINT (O0) OK` (b9e62974444dcd92...), `STAGE0-GUARD OK`.
  Link output is unchanged: the same `.obj` linked by the pre-T785 `build/axiomc.exe` and by the new compiler is
  byte-identical (checked for an Axiom program printing `Xin chào thế giới` and for a generated object).
- [x] Full task gate in the snapshot (`taskgate.py --task T785 --compiler build/axiomc.exe -j 2`, after the last edit):
  `TOTAL 190 PASS 190 FAIL 0`, `BASELINE OK`, archcheck clean (279 files, 0 violations), smoke-check OK, memgate PASS
  (milestone M0). The first gate run (before the `qa_pe_headers_and_imports.ax.in` update) had the single new failure
  `selfhost/link/qa_pe_headers_and_linker_diff.ax` (the ADDR32 truncation assertion), fixed as in decision 4.
- `grep -rn "native-after: T785" tests` prints nothing.

## Load / measurement note
Heavy compiles were run one at a time (build chain stages of ~5 GB each; the machine also hosted another task's
snapshot build and gates, free RAM between 2.9 and 9 GB, `-j 2`). The oracle itself commits at most 1.5 GiB for ~3 s.

## Paths / locks needed
- Added to `paths:` in the task file: `tests/selfhost/link/qa_pe_headers_and_imports.ax.in` (decision 4).
- `compiler/diag/format.ax`, `tools/affected_map.txt` (locks): not needed, not edited.

## Files changed
- compiler/link/linker.ax
- compiler/link/pe.ax
- tests/link/reloc_range/reloc_range.test
- tests/link/reloc_range/reloc_range_oracle.py
- tests/selfhost/link/qa_pe_headers_and_imports.ax.in
- tools/gen_coff_obj.py
- _workspaces/tasks/doing/T785-e18-8-linker-range-checked-relocations-image-limit.md
- _workspaces/reports/T785-report.md

STATUS: COMPLETE round=0
