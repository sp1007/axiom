# T533b report — Module-relative host crash on Windows

## Root cause
The synthesized `__ax_modbase$<hex>` stub in `compiler/link/import.ax` was 7 bytes:
`[0x48, 0x8B, 0x05, 0, 0, 0, 0xC3]` for `mov rax, [rip + slot]; ret`. That encoding is
8 bytes (REX + opcode + ModRM + disp32 + ret); with only 3 disp bytes the REL32
relocation patch at stub+3 overwrote the `ret`. In the pre-fix plugin.dll the stub
bytes were `48 8b 05 89 15 00 00 00` — byte 7 is `00`, not `c3` — so calling
`image("host.exe")` fell through into padding and crashed the host with
0xC0000005 after printing FN_RVA/STATE_RVA (CI #329, both module-relative legs).

## Fix
- `compiler/link/import.ax`: stub is now the full 8 bytes
  `[0x48, 0x8B, 0x05, 0, 0, 0, 0, 0xC3]`.
- The link oracle (`tests/link/module_rel_dll`) now structurally
  require an intact `48 8b 05 disp32 c3` stub whose `rip+7+disp` targets the
  descriptor slot, on every host. The new check fails against the pre-fix
  compiler (`no intact mov-rax/ret modbase stub targeting slot 0x3000`) and
  passes after the fix; post-fix stub bytes `48 8b 05 89 15 00 00 c3`.

Note: the conformance oracle shares the structural check pattern but sits
under running task T313 paths, so it was left untouched; the link oracle
check covers the same stub.

## Verification (snapshot build-snap-T533b)
- Compiler build FIXED-POINT (O1) OK sha256 `285749c8…`, 7,995,904 bytes.
- `axtest --filter module_rel --no-cache`: TOTAL 8 PASS 8 FAIL 0, WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Windows execution leg remains final proof on CI after push.

## Files changed
- compiler/link/import.ax
- tests/link/module_rel_dll/module_rel_dll_oracle.py
- _workspaces/reports/T533b-report.md

STATUS: COMPLETE round=0
