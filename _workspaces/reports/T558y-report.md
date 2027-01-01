# T558y report — refill flag identity across closures

## Cause

T558x gave one flag per place inside one closure, but flag identity depended on
how many places that closure refilled: a one-place closure used
`owner | top bit` whatever the place (so `h.v` and `h.other` in different
closures shared a flag), and a several-place closure packed a 15-bit hash above
the owner's low 16 bits (so the same place had different flags in a one-place
vs a two-place closure, hash collisions were only checked within one closure,
and an owner symbol >= 65536 was refused for several places).

## Fix

- `compiler/mir/drop.ax`: per-compile table keyed by
  `(owner symbol, projection chain)` -> ordinal, stored next to the type
  interner (`interner.scratch[2].fields`, same idiom as `DropNeedsCache`;
  synthetic interners without the sentinel fail closed). Flag symbol =
  `0x80000000 | entry index`. No packing of owner+hash into `u32`, no hash.
  Entries are never removed, so a flag symbol keeps its meaning across trial
  rollbacks. Chain elements are root-to-leaf field name ids + 1, or tuple
  index + `0x40000000`; `len = 0` is the whole variable. Public accessors:
  `drop_refill_flag_sym`, `drop_refill_flag_owner`,
  `drop_refill_flag_conflict`, `drop_refill_flag_active`. Each entry counts
  how many currently-applied closures refill that place.
- `compiler/own/unsafe.ax`: imports those accessors; `refill_flag_sym` /
  `refill_place_hash` and the owner >= 65536 / hash-collision refusals are
  gone. Every place of every closure gets its table flag, whatever the place
  count. A candidate whose place overlaps (whole vs member, member vs
  sub-member) an already-active place of the same owner is left as an ordinary
  `CAP_MOVE` capture, so the normal move-out refusal reports it naming both
  closures; identical places are not a conflict. Active counts are paired
  with flag-capture presence on apply/rollback, so refused candidates and
  bisect rollbacks stay balanced.
- `compiler/mir/drop.ax` adoption scan: matches a scanned assignment to a flag
  capture by exact table symbol; grouping uses table owner lookup. The
  whole-capture fallback now applies only for a lone flag, and `pushed`
  counts matched places even when another closure already adopted the same
  place with the same flag (dedup previously made `pushed == 0`, so the
  fallback adopted a member flag for the whole variable and the verifier
  reported `AX_VERIFY_MISSING_DROP` for subset-reuse closures after a
  superset closure).

Whole+member overlap: the later closure keeps an ordinary once-only capture.
A single use runs correctly (`mix_whole_then_one`, `mix_one_then_whole` run
with the expected drops); reuse is refused with ordinary
`AX_MOVE_USE_AFTER_MOVE` naming both closures
(`unwind_xclos_whole_member_reuse_err`). No `AX_VERIFY_MISSING_DROP`.

## Tests

- 13 review programs as `tests/run/closure_refill/unwind_xclos_*.ax` with the
  task's expected exit codes/stdout, plus the whole+member reuse error test.
- `xclos_matrix_oracle.py` (+ `.test`): every combination of 2-3 closures each
  refilling a non-empty subset of 3 members (1-3 members), panic at each
  refill in turn and no panic, for a plain struct member type and for `Vec`
  members: 4648 scenarios, expected output from an independent hand model in
  the oracle. Interpreter legs always run; native `-O0`/`-O1` legs run only
  when a probe build shows `--panic unwind` is supported on the host.
- `xclos_big_symbols_oracle.py` (+ `.test`): generator emits 70000 top-level
  `const` items before one-member closures for `h.v` / `h.other` and a
  two-member closure called twice, so the owner symbol is past 65536;
  expected `d1 d20 d2 d21 d3 d22 d4 d23 `. The pre-fix compiler refuses this
  program with `AX_MOVE_USE_AFTER_MOVE`, which proves the owner symbol is
  past the old 16-bit packing limit.

## Verification (snapshot build-snap-T558y, HEAD e053dea + task files)

- `taskctl snapshot T558y`: refreshed, 20 changed files, bundles regenerated.
- `python3 tools/axiom0_parse_check.py --root build-snap-T558y`:
  `AXIOM0-PARSE OK`.
- `python3 tools/build_axiomc.py --stage 3` in snapshot: FIXED-POINT (O1) OK,
  sha256 `8268b9186f48de42f192f0242808539f61afab59a7f49122147bf09dd927504e`,
  8671128 bytes.
- 13 programs, interpreter `--panic unwind`: all 13 exact expected
  stdout/exit code.
- Matrix oracle: `MATRIX-OK scenarios=4648 batches=48 interp=ok
  native=skipped-unwind-unsupported`.
- Big-symbols oracle: `BIG-SYMBOLS-OK consts=70000 interp=ok
  native=skipped-unwind-unsupported`.
- `axtest -j 2 closure_refill`: TOTAL 126 PASS 46 FAIL 0 SKIP 80 XFAIL 0.
  The 80 skips are the native `[native]`/`[native-O1]` legs of
  `run/closure_refill/unwind_*.ax`, windows-only on x86_64-linux
  (`tests/windows-only.list`): skipped, not passed.
- `axtest -j 2 --smoke`: TOTAL 60 PASS 55 FAIL 0 SKIP 5.
- `axtest -j 2 conformance/p15`: TOTAL 194 PASS 178 FAIL 0 SKIP 16.
- `python3 tools/archcheck.py`: 534 files scanned, 0 violations.
- Nested-closure refill ad hoc (inner closure refills `h.v`, outer
  `h.other`, then a second closure panics refilling `h.v`): `d1 d20 d2 d21`,
  exit 101, as expected.

Unverified: native `-O0`/`-O1` `--panic unwind` legs on this Linux host
(`AX_TARGET_UNSUPPORTED_OP: x86_64-linux does not support --panic unwind
yet`); they are windows-only skipped in axtest and the oracles report
`native=skipped-unwind-unsupported`, not a pass. Windows CI must cover them.

## Files changed

- `compiler/mir/drop.ax`
- `compiler/own/unsafe.ax`
- `tests/run/closure_refill/unwind_xclos_a_two_panic.ax`
- `tests/run/closure_refill/unwind_xclos_ab_panic_a2.ax`
- `tests/run/closure_refill/unwind_xclos_mix_one_then_two.ax`
- `tests/run/closure_refill/unwind_xclos_mix_one_then_two_v.ax`
- `tests/run/closure_refill/unwind_xclos_mix_one_then_whole.ax`
- `tests/run/closure_refill/unwind_xclos_mix_two_then_one.ax`
- `tests/run/closure_refill/unwind_xclos_mix_two_then_one_other.ax`
- `tests/run/closure_refill/unwind_xclos_mix_whole_then_one.ax`
- `tests/run/closure_refill/unwind_xclos_ok_a_b.ax`
- `tests/run/closure_refill/unwind_xclos_ok_a_two.ax`
- `tests/run/closure_refill/unwind_xclos_ok_two_a.ax`
- `tests/run/closure_refill/unwind_xclos_one_a_one_b.ax`
- `tests/run/closure_refill/unwind_xclos_two_a_panic.ax`
- `tests/run/closure_refill/unwind_xclos_whole_member_reuse_err.ax`
- `tests/run/closure_refill/xclos_big_symbols.test`
- `tests/run/closure_refill/xclos_big_symbols_oracle.py`
- `tests/run/closure_refill/xclos_matrix.test`
- `tests/run/closure_refill/xclos_matrix_oracle.py`
- `_workspaces/reports/T558y-report.md`

STATUS: COMPLETE round=0
