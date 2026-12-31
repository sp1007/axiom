# T559b report — tuple `Clone`, `PartialOrd`, `Default` (arity 2–4)

## Summary
- `std/core/cmp.ax`: `Clone` for `(A, B)`, `(A, B, C)`, `(A, B, C, D)` when every element is `Clone`; each element is cloned in place through `view(self.N)` via a `clone_item` helper, never moved out of the view (AXS-CAP-012).
- `std/core/partial_ord.ax`: `PartialOrd` for arity 2–4 when every element is `PartialOrd`; lexicographic, the first result that is not `Equal` — `Option.None` included — is returned, so `(1.0, NaN)` vs `(1.0, 2.0)` is `None` and vs `(2.0, NaN)` is `Less`.
- `std/core/default.ax`: `Default` for arity 2–4 when every element is `Default`, elementwise `A.default()` etc.
- New test `tests/std/core_impls/tuple_clone_partial_ord_default.ax` (interp, native, native-O1 via the runner; exact stdout): each trait and arity through a generic function, nested tuples, the two NaN cases plus `None` propagation at arity 3/4, and `Clone` of `(i32, D)` with droppable `D` dropping the copy (`drop 30`) and the original (`drop 3`) once each.

## Verification (snapshot `build-snap-T559b`, Linux, `-j 2`)
- `build_axiomc.py --stage 3 --opt O1`: FIXED-POINT (O1) OK, sha256 `22f7a205b74e7022…`.
- Targeted `axtest.py --no-cache std/core_impls`: TOTAL 19, PASS 19, FAIL 0, WEAK-NATIVE 0.
- Smoke `axtest.py --smoke`: TOTAL 58, PASS 53, FAIL 0, SKIP 5 windows-only (WEAK-NATIVE 1 in the smoke pick, not in the new test).
- `archcheck.py`: 521 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T559b`: OK.
- `taskctl.py changes T559b`: exit 0.

## Not verified
- Windows native/hosted subset (CI decides); full taskgate is QA's run.
- No old test, golden, baseline, threshold or windows-only list changed.

## Files changed
- std/core/cmp.ax
- std/core/default.ax
- std/core/partial_ord.ax
- tests/std/core_impls/tuple_clone_partial_ord_default.ax

STATUS: COMPLETE round=0
