# T651u report — classify pre-existing Linux gate ids

HEAD c39c20b4, Linux host, compiler build/axiomc2, snapshot build-snap-T651u.

## Reproduction (before classification)
The 8 named ids: TOTAL 17 PASS 4 FAIL 13 SKIP 0. The 4 passes are the interp legs of the
five selfhost bundles. Every failure is a platform refusal, not a compiler regression:

- `selfhost/diag/qa_diag_codes.ax`, `qa_diag_emitter.ax`, `qa_diag_format_json.ax`
  [native]/[native-O1]: `AX_TARGET_UNSUPPORTED_OP: x86_64-linux does not support @link
  declarations yet` at `@link("kernel32")` (line 328 in each bundle).
- `selfhost/link/qa_pe_headers_and_linker_diff.ax`, `qa_pe_local_symbols.ax`
  [native]/[native-O1]: same `@link("kernel32")` refusal (lines 332/331).
- `link/fixed_addr/fixed_addr_coff_link.test`,
  `link/fixed_addr/pinned_zero_with_others.test`: oracle bundles std.sys.windows; build
  fails with the same `@link` refusal (`GetProcessHeap`), 111 errors.
- `link/fixed_addr_image/link_hygiene.test`: oracle pins PE/COFF sections;
  `AX_LINK_BAD_OBJECT: x86_64-linux: a section pinned with @at / @addr is not supported
  yet`, then the oracle's COFF parser crashes on the ELF output.

Pre-existing proof was already recorded by T531/T532 QA (identical failures with the
pre-task compilers); this run confirms the same platform causes at HEAD.

## Classification
13 lines appended to `tests/windows-only.list`, mode-scoped for the five bundles so their
interp legs still run on Linux; whole-test for the three oracles. Lifting task T659
(ELF64/PIE/.so linker + libc/dlopen) for the @link ids; proposed follow-up for
link_hygiene (oracle `--target x86_64-windows`, or ELF pinned-section support). No
baseline lines, no cap changes (REQ-OWNER-012 untouched).

## Verification (snapshot, --no-cache, -j 2)
- Named ids after classification: TOTAL 17 PASS 4 FAIL 0 SKIP 13, WINDOWS-ONLY skipped 13,
  exit 0.
- Simulated wide gate (`selfhost/diag selfhost/link link/fixed_addr link/fixed_addr_image`):
  TOTAL 39 PASS 11 FAIL 0 SKIP 28, exit 0.
- Mutation: removing the qa_diag_codes lines from a copy of the list brings back
  FAIL 2 (native legs), proving the classification is what greens the gate.
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.

## Files changed
- tests/windows-only.list
- _workspaces/reports/T651u-report.md

STATUS: COMPLETE round=0
