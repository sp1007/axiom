# T535 report

## Summary
Implemented the `--hardened` binary exploit mitigation shield for x86-64 (E13.4, `REQ-SEC-123`, `REQ-CAP-141`):
- CLI & driver plumbing: added `--hardened`, `--cfi=type-hash|none`, and `--stack-protector=strong|none` in `compiler/driver/opts.ax` and threaded hardening flags through `compiler/driver/pipeline.ax` and `compiler/backend/session.ax`.
- PE GuardCF & Load Config Directory: added `IMAGE_DLLCHARACTERISTICS_GUARD_CF`, `IMAGE_GUARD_CF_INSTRUMENTED`, and `IMAGE_LOAD_CONFIG_DIRECTORY64` (`PE_DIR_LOAD_CONFIG`) emission in `compiler/link/{pe,linker,mod}.ax`.
- x86-64 encodings: added `X64_MI_ENDBR64` (`F3 0F 1E FA`), `X64_MI_KCFI_CHECK`, `x64_endbr64`, `x64_mov_r_gs_disp32`, and `x64_emit_kcfi_check` in `compiler/target/x64/encode.ax` and refreshed `tests/encode/axiom/gnu_as_vectors.ax`.
- LIR & x64 hardening passes: implemented deterministic 32-bit FNV-1a KCFI signature hashing, KCFI prefix word emission before function entry, indirect-call KCFI verification (`UD2` on mismatch), Intel CET `ENDBR64` landing pads, `--stack-protector=strong` stack canary slot (`GS:[0x14]`) prologue/epilogue verification (`UD2` on mismatch), and 4 KiB stack-clash guard probing in `compiler/lir/{lir,builder,mod}.ax` and `compiler/target/x64/{isel,frame,mod}.ax`.
- `std.security.spectre_index`: updated fallback body in `std/security/secret.ax` to be branchless (`black_box(idx & mask)`) alongside MIR `ct_select` + `lfence` lowering.
- Added LIR golden + COFF disassembly tests in `tests/lir/hardened/` and end-to-end run + trap + PE header tests in `tests/run/hardened/`.

## Files changed
- compiler/backend/mod.ax
- compiler/backend/session.ax
- compiler/driver/mod.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/link/linker.ax
- compiler/link/mod.ax
- compiler/link/pe.ax
- compiler/lir/builder.ax
- compiler/lir/lir.ax
- compiler/lir/mod.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- compiler/target/x64/mod.ax
- std/security/secret.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/lir/hardened/check_hardened_x64.py
- tests/lir/hardened/check_hardened_x64.test
- tests/lir/hardened/hardened_lir.ax
- tests/lir/hardened/hardened_lir.test
- tests/lir/hardened/hardened_lir_o1.test
- tests/run/hardened/check_hardened_traps.py
- tests/run/hardened/check_hardened_traps.test
- tests/run/hardened/kcfi_valid_indirect_call.ax
- tests/run/hardened/spectre_index_hardened.ax
- tests/run/hardened/stack_clash_large_frame.ax
- tests/run/hardened/zero_padding_repr_c.ax

## Tests
Built stage-3 fixed-point compiler in `build-snap-T535/build/axiomc2.exe` (`FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 0cf537d7b7531c7e761a3d3e21d15f0d931c592144259d31dcedf74f1682c113`, `STAGE0-GUARD OK`):
- `python tools/gen_encode_tests.py check`: `OK encode tables current (10211 vectors)`
- `axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal lir/hardened run/hardened encode/encode_tables_current.test`: `TOTAL 17 PASS 17 FAIL 0 SKIP 0 XFAIL 0`
- `axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal std/security`: `TOTAL 21 PASS 21 FAIL 0 SKIP 0 XFAIL 0`
- `axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal selfhost/backend`: `TOTAL 6 PASS 6 FAIL 0 SKIP 0 XFAIL 0`
- `axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke`: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`
- `python tools/archcheck.py`: `277 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T535`: `rc=0` (all 28 files under T535 paths/locks)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Spec deviations
none

## Follow-ups
none

## Round 1
Fixed both QA round-0 findings inside T535's existing `paths`/`locks`:
1. **F1 (`selfhost/link/qa_pe_headers_and_linker_diff.ax`)**: Restored `LinkerContext` in `compiler/link/pe.ax` to its exact pre-T535 layout (removed `load_config_dir_rva`, `load_config_dir_size`, `guard_cf_enabled`) and moved GuardCF/LoadConfig directory state into `LinkerLoadConfigInfo` + internal `linker_emit_*_pe_image_hardened` / `guard_cf: bool` parameters in `compiler/link/linker.ax`. All existing `LinkerContext { ... }` struct literals compile unchanged.
2. **F2 (`WEAK-NATIVE` on 4 `tests/run/hardened/*.ax` tests)**: Added observable `print(...)` output and exact `// stdout:` directives to `kcfi_valid_indirect_call.ax`, `spectre_index_hardened.ax`, `stack_clash_large_frame.ax`, and `zero_padding_repr_c.ax`.

Round 1 verification in `build-snap-T535/` (`FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 14cc4cb3649cf759e74d33475f12f547d06c87da5e64db9d384b32d47d09574c`, `STAGE0-GUARD OK`):
- `axtest.py --compiler build/axiomc2.exe --no-cache --exclude-requires axiom0-internal selfhost/link/qa_pe_headers_and_linker_diff.ax`: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `axtest.py --compiler build/axiomc2.exe --no-cache --exclude-requires axiom0-internal lir/hardened run/hardened encode/encode_tables_current.test`: `TOTAL 18 PASS 18 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke`: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/archcheck.py`: `277 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T535`: `rc=0` (0 REFUSED)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

STATUS: COMPLETE round=1
