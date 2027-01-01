# T663z QA round 0 (ci_fix)

Gate in snapshot `build-snap-T663z` (Linux, `-j 2`). Diff verified test-only:
`tests/ui/linux_target/linux_target.py` (+ report); `kind_dll` and
`link_declaration` moved from REFUSED to ACCEPTED_EXTRA, no case deleted
(21 cases), `kind_dll` output must be ELF ET_DYN (e_type 03 00).

- Targeted `ui/linux_target` via axtest `--no-cache`: TOTAL 2 PASS 1
  FAIL 0 SKIP 1 (windows-only), WEAK-NATIVE 0.
- Oracle run directly (windows-only `run` case neutralised in a scratch
  copy only, compiler from build-snap-T558y since the main-tree build
  predates T659): `LINUX-TARGET PASS 21 cases`.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- archcheck: 534 files, 0 violations.
- `axiom0_parse_check --root build-snap-T663z`: AXIOM0-PARSE OK.
- Mutation: ET_DYN expectation `\x03\x00` -> `\x02\x00` in scratch copy
  gives `LINUX-TARGET FAIL kind_dll: output is not ET_DYN`, rc=1;
  snapshot file byte-identical to main tree (md5 match).

Not verified: Windows hosted leg itself (CI decides); full hosted
subset not run locally.

VERDICT: PASS round=0
