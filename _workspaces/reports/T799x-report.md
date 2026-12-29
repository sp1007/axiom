# T799x — own_scaling ratio ~10x vs limit 8.00 on Linux

## Diagnosis
Real algorithmic superlinearity, not a Linux measurement artifact. Sub-timers at
200 -> 800 units (interleaved, snapshot compiler at HEAD): `own` 0.27 -> 1.94 s,
`unsafe` 0.011 -> 0.31 s (~28x), `mir_build` 0.135 -> 1.13 s (~8x); all other
sub-timers scale ~4x. Program variants at 800/1600 units isolate the `unsafe`
term to the presence of trait impls: removing the trait impls (or making them
inherent impls) drops `unsafe` at 800 from 0.31 s to 0.032-0.037 s, while
removing the trait method call, the unsafe call, or the cross-unit call does not.

Root cause: `unsafe_check_impl_marker` (compiler/own/unsafe.ax) rescanned every
item of the file to find the trait item for every trait impl. The generated
program has one trait impl per unit and the trait-path symbol does not match the
trait item's symbol, so the scan never breaks early: N impls x N items.

## Fix
Index trait items once in `unsafe_check`, alongside the existing T485/T799p item
index: `UnsafeChecker.traits` (PtrItemMap) keyed by `symbol` (first trait in item
order) and by `name | UNSAFE_NAME_KEY` (last in item order), exactly preserving
the old scan's semantics (symbol match wins, else last name match).
`unsafe_check_impl_marker` uses the index when `item_index` is set and keeps the
scan as the fallback for a checker built without the index. No limit change
(REQ-OWNER-012), no fixture change.

## Measurements (snapshot, interleaved)
- `unsafe` at 800 units: 0.295-0.342 s -> 0.039-0.041 s; at 1600: 1.26 s -> 0.083 s
  (linear again); at 200: 0.011 s -> 0.007 s.
- `own` min 200 -> 800: 0.268 -> 1.940 s (ratio 7.2, and 10+ under the QA gate's
  load) -> 0.261 -> 1.570 s (ratio 6.0).
- `own_scaling.py --units 200 --limit 8`: OK, ratio_cpu 6.18, ratio_wall 6.28,
  limit 8.00 — passes in round 1 with margin.
- Remaining superlinear term is `mir_build` (~8x for 4x units, trait-method-call
  related: 0.68 s at 800 without trait impls vs 1.13 s with). MIR lowering is
  outside this task's paths; recorded here as the next scaling follow-up. It no
  longer blocks the gate.

## Verification
- Snapshot `build-snap-T799x`: `build_axiomc.py --stage 3` FIXED-POINT (O1) OK,
  sha256 aa4498e7..., 7,995,904 bytes, peak 857 MB.
- Sample program with a trait impl and an `unsafe impl` of an unsafe trait:
  output byte-identical to the pre-fix compiler (`cmp` clean), runs exit 0;
  missing-`unsafe impl` diagnostic unchanged.
- Targeted `axtest --filter own_scaling --no-cache -j 2`: TOTAL 15 PASS 15 FAIL 0.
- Targeted `axtest --filter unsafe_trait --filter trait_impl -j 2`: 9/9 PASS.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. archcheck: 511 files, 0 violations.
  harness_check: HARNESS OK.

## Files changed
- compiler/own/unsafe.ax

STATUS: COMPLETE round=0
