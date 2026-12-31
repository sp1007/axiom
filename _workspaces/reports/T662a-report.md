# T662a report

## Summary
`A64SelectQuery` now carries `rmw_kind` (add/sub/and/or/xor/swap/
smax/umax/smin/umin); `A64SelectResult` returns the acquire/release
parts actually selected, the operand transform (negate for fetch_sub
into LDADD, invert for fetch_and into LDCLR), and the store-exclusive
opcode for LL/SC loops. With `+lse` each kind selects its own
instruction per AXS-A64-035 (LDADD/LDCLR/LDSET/LDEOR/SWP/LDSMAX/
LDUMAX/LDSMIN/LDUMIN, CAS for compare-exchange); without it the
LL/SC halves follow AXS-A64-034 (LDXR/LDAXR by acquire part,
STXR/STLXR by release part). Unknown kind, unknown ordering, a
missing kind on RMW, or a kind on CAS are rejected — selection never
guesses LDADD. IsaTable gained rows/opcodes 119–129 for the new LSE
instructions, CAS, LDXR and STXR (table 165 → 176 rows); emit
helpers `a64_emit_ldxr/stxr/lse` added.

Test: `tests/mc/aarch64_isel` probe `check_atomic_select` covers
every RMW kind and CAS × all five orderings × with/without `+lse`
against a table written from AXS-A64-034/035, including "no non-add
query returns LDADD" and the reject cases.

## Verification (snapshot build-snap-T662a, Linux, -j2)
- `mc/aarch64_isel` PASS (interp/-O0/-O1 parity via oracle).
- Round 1: `tests/mc/isa_table/isa_table_probe.ax.in` count
  165 → 176 (paths extended by architect); targeted
  `mc/isa_table` + `mc/aarch64_isel` PASS 2/2 --no-cache
  (snapshot, -j2, main-tree axiomc2 as compiler binary).
- smoke: 56 PASS / 0 FAIL / 5 skip windows-only.
- archcheck: 525 files in snapshot (526 main tree), 0 violations.
- `axiom0_parse_check --root build-snap-T662a`: OK.
- Not verified: Windows leg, encoding of A/L suffixes (T663),
  full taskgate (QA).

## Files changed
- compiler/target/aarch64/isel/mod.ax
- compiler/target/isa/mod.ax
- tests/mc/aarch64_isel/aarch64_isel_oracle.py
- tests/mc/aarch64_isel/aarch64_isel_probe.ax.in
- tests/mc/isa_table/isa_table_probe.ax.in
- _workspaces/reports/T662a-report.md

STATUS: COMPLETE round=1
