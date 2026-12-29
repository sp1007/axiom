# T651u QA — round 0

Gate run independently in snapshot `build-snap-T651u` (compiler `build/axiomc2` from main
tree; `--no-cache -j 2`), HEAD c39c20b4 + impl changes.

## Evidence
- Named ids (qa_diag_codes/emitter/format_json, qa_pe_headers_and_linker_diff,
  qa_pe_local_symbols, fixed_addr_coff_link, pinned_zero_with_others, link_hygiene):
  TOTAL 17 PASS 4 FAIL 0 SKIP 13, WINDOWS-ONLY skipped 13, exit 0. The 4 passes are
  interp legs still running on Linux (mode-scoped classification).
- Simulated wide gate (`selfhost/diag selfhost/link link/fixed_addr
  link/fixed_addr_image`): TOTAL 39 PASS 11 FAIL 0 SKIP 28, exit 0.
- All 13 new `tests/windows-only.list` lines carry a reason and a lifting task:
  T659 (exists in todo, ELF64/PIE/.so linker) for the @link/pinned-section ids;
  link_hygiene names a proposed follow-up. No baseline lines, no cap changes.
- Mutation: removing the two qa_diag_codes lines (via `--windows-only-list` copy)
  brings back FAIL 2 on [native]/[native-O1] with the exact platform refusal
  `AX_TARGET_UNSUPPORTED_OP ... @link` at line 328, interp leg still PASS 1, exit 1.
  Snapshot list byte-identical to main tree afterwards (md5 match).
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5, exit 0. Archcheck: 511 files, 0 violations.
  Harness: HARNESS OK. `taskctl changes T651u` exit 0, stages report + list only.

## Files changed
- _workspaces/reports/T651u-qa.md

VERDICT: PASS round=0
