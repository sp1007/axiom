# T559a report

## Summary
The primitive trait impls in `std.core` now agree with the `@derive` field rule (SPEC-61 AXS-RFL-021 section 3,
ADR-0066 D1) and with SPEC-41 AXS-FLT-005.

- `std/core/cmp.ax`: `PartialEq`, `Eq`, `Ord` for `i128`, `u128`, `Str` (byte order, a proper prefix is less) and
  `()`; `PartialEq` for `f16`, `f32`, `f64` (no `Eq`, `Ord` or `Hash`); `Clone` for every primitive and `Str`.
- `std/core/partial_ord.ax` (new): `PartialOrd: PartialEq` (`partial_cmp -> Option<Ordering>`) for every primitive and
  `Str`; floats give `Option.None` for a NaN operand and `Equal` for `-0.0` against `0.0`.
- `std/core/default.ax` (new): `Default` for every primitive and `Str` (zero, `false`, NUL, `()`, `""`, `+0.0`).
- `std/core/hash.ax`: `Hash` for `i128`, `u128` (low 8 bytes, then high 8), `Str` (length, then bytes) and `()`
  (nothing): the bytes the T558b derive expansion feeds, so a derive and a bound hash alike.

Decisions:
- `PartialOrd` and `Default` have their own modules (SPEC-52 lists neither). With them inside `cmp.ax`, every program
  that reaches `std.core.cmp` (for example through float formatting) paid for 38 more impls and memgate failed:
  `b2_json_fmt_O1` arenas +2.97 % (limit 2 %). After the split: +1.3 %, `MEMGATE PASS`.
- `PartialOrd` has the supertrait `PartialEq` (as `Eq: PartialEq`). No tuple impls of the two new traits (scope).
- axiom0 is not affected: it does not load `std.core.cmp` or `std.core.hash`.

## Files changed
- std/core/cmp.ax
- std/core/hash.ax
- std/core/partial_ord.ax
- std/core/default.ax
- tests/std/core_impls/eq_ord_generic.ax
- tests/std/core_impls/partial_ord_generic.ax
- tests/std/core_impls/clone_default_generic.ax
- tests/std/core_impls/hash_generic.ax
- tests/std/core_impls/float_total_bounds_err.ax
- _workspaces/reports/T559a-report.md

## Acceptance order (read before the gate)
T559a must be accepted **after T558b**. With `Clone` impls for primitives, `.clone()` on a `mut_view<i32>` now finds
`i32`'s `Clone`, so under the HEAD text generator `tests/ui/derive/table_copy_clone_err.ax:21` reports
`AX_TYPE_MISMATCH` where it expected `AX_TYPE_UNKNOWN_FIELD`. T558b removes that follow-on expectation and the body
behind it; with the T558b snapshot compiler and this std the file passes. This task does not own `tests/ui/derive`.

## Tests
- `tests/std/core_impls`, final sources, snapshot compiler: 13 PASS (interp, native, native-O1, ui), 0 WEAK-NATIVE.
  Hash pins come from `tests/unit/kernel/gen_hash_vectors.py` (`axh64`).
- Fixed point: `build_axiomc.py --stage 3` in `build-snap-T559a` OK; seed A, stage 2 and stage 3 byte-identical
  (sha256 `ca3e0393deb1b1f4...`, the same as the HEAD seed). The compiler uses none of the changed modules.
- memgate (small corpus), final sources: PASS.
- `--filter derive` with the T558b snapshot compiler: 97 PASS, 1 FAIL (the T558a expectation that compiler lacks).
- First full task gate (`taskgate.py --task T559a -j 2`; sources BEFORE the module split):
  1133 ids, `TOTAL 2613 PASS 2605 FAIL 4 SKIP 4 XFAIL 0`, `WEAK-NATIVE 0`, archcheck clean
  (`_workspaces/artifacts/T559a-gate.md`). The failures:
  - `conformance/p15/e15_6_lto_pgo_gc/...oracle.test`, `run/opt_pgo_gc/opt_pgo_gc_engine.test`: fail at HEAD too
    (7 `AX_DERIVE_FIELD_BOUND` on `@derive(Copy)` structs with `SectionId` members in `compiler/link/gc`; same errors
    with the HEAD std). Not in the baseline.
  - `std/float_fmt/qa_adv.ax`: TIMEOUT under load; rerun alone: 3 PASS (interp, native, native-O1).
  - `ui/derive/table_copy_clone_err.ax`: see "Acceptance order".
- On the final sources (after the split):
  - every non-selfhost test naming `std.core.cmp/hash/convert/partial_ord/default`, plus `tests/ui/derive` and
    `tests/run/derive_bodies` (`--id-file`, 71 ids): `TOTAL 133 PASS 131 FAIL 1 XFAIL 1`, `WEAK-NATIVE 0`; the FAIL is
    `ui/derive/table_copy_clone_err.ax` ("Acceptance order");
  - `std/float_fmt/parse_f64.ax` PASS in the interrupted wider run (no failure among the results it reached);
  - a second FULL task gate on the final sources was started and stopped before any result: it could not end before
    the 05:16 task limit (the first one took 4.5 h). **It has not been run; the QA gate must run it.** The split moved
    only the two new traits, which no test outside `tests/std/core_impls` names.

## Spec deviations
none

## Follow-ups
- Failing at HEAD: the two `compiler/link/gc` oracle tests above.
- Compiler gap (semantics): `let raw = *s; raw[1]` with `s: view<Str>` type-checks and is then rejected by the MIR
  verifier (`AX_VERIFY_TYPE_MISMATCH: index projection on non-indexable type`), in `build` and `run --interp`.
  Workaround: `let bytes: view<[u8]> = *s`. `std/text/chars/chars.ax` (`get_str_byte`) has the same shape.
- `PartialOrd` / `Default` impls for tuples.

## What is left for acceptance
1. Accept T558b first (or give this task `tests/ui/derive/table_copy_clone_err.ax`).
2. Fix, or add to the baseline with a fix task, the two oracle tests that fail at HEAD.
3. Run the full task gate on the final sources.

STATUS: BLOCKED implementation complete, but the full task gate cannot pass at HEAD (needs T558b accepted first for ui/derive/table_copy_clone_err; 2 oracle tests already fail at HEAD outside the baseline) and has not been rerun after the module split
