# T663z report — CI fix hosted subset red after T663

## Cause
CI muse red at 122a3f22 (run 53065175428), Windows hosted subset step;
last green e78ee75d. Reviewer reproduced: `ui/linux_target` fails with
"kind_dll: exit 0". T659 made `--kind dll` on `--target x86_64-linux`
build an ET_DYN shared object and accepted `@link` declarations
(dynamic mode records DT_NEEDED), but `tests/ui/linux_target/linux_target.py`
still listed both `kind_dll` and `link_declaration` in REFUSED.

Verified locally with a compiler built from 122a3f22 (clean worktree,
stage 2, FIXED-POINT OK): `--kind dll` exits 0 and writes ELF with
e_type 3 (ET_DYN); an unused `@link("kernel32")` declaration also
builds (exit 0). Calling the imported function in static mode gives
AX_LINK_UNDEFINED_SYMBOL, so no case was pinned to that behaviour
(T659a is changing @link/-l handling).

## Fix
`tests/ui/linux_target/linux_target.py` only: moved `kind_dll` and
`link_declaration` from REFUSED to a new ACCEPTED_EXTRA table; each
must exit 0, write an ELF file, and `kind_dll` must be ET_DYN
(e_type bytes 03 00). No case deleted: total stays 21 cases.

## Verification (Linux, -j2, worktree at 122a3f22 + this fix)
- Oracle run directly with only the windows-only `run` case neutralised
  in a scratch copy (the test is in tests/windows-only.list because
  `run --target x86_64-linux` succeeds on a Linux host):
  `LINUX-TARGET PASS 21 cases`.
- axtest linux_target: qa_refused PASS, linux_target SKIP windows-only.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only).
- Suspect groups earlier: closure_refill/linux_c_abi/riscv64_isel/
  aarch64_isel/isa_table/wasm32 TOTAL 102 PASS 48 FAIL 0 SKIP 54.
- archcheck at 122a3f22: 534 files, 0 violations.

## Not verified
Windows hosted leg itself (CI decides); the full hosted subset was
not run locally.

## Files changed
- tests/ui/linux_target/linux_target.py
- _workspaces/reports/T663z-report.md
STATUS: COMPLETE round=0
