# T593z report

`OnceCell.into_inner` moved `tmp[0]` out of a `[1]T`, which the T593
element-move check rejects. It now reads the value directly through the raw
pointer (`let val: T = unsafe { *p }`, annotated) before freeing the
allocation — same ownership transfer, no element move, no check weakening.

The four `ui/copy_generic/qa_item_*` tests stored the item in a `[T.Item; 1]`
and extracted with `id(q)[0]`, which now fails earlier with
AX_MOVE_OUT_OF_PLACE instead of the intended AX_MOVE_USE_AFTER_MOVE. The
container is now a 1-tuple `(T.Item,)` extracted with `.0`; the double-drop
scenario and the expected diagnostic are unchanged.

Verification in snapshot build-snap-T593z (Linux, -j2): stage-3 build
FIXED-POINT (O1) OK sha256 dc0e21a1…, targeted `std_on_demand qa_item`
TOTAL 60 PASS 54 FAIL 0 SKIP 6 WEAK-NATIVE 0, smoke 60/55/0/5, archcheck
511 files 0 violations, harness OK.

Round 1: same pattern in `std/sync/rc.ax` `Rc.try_unwrap`
(`Result.Ok(tmp[0])`) now reads `let val: T = *address_of_mut((*p).data)`
(annotated, mirroring Arc.try_unwrap) and returns `Result.Ok(val)`.
Scanned std for similar move-out-of-element patterns: remaining `[1]T`
uses are address-taking (`mem.swap`), drop-as-array (`tcb_drop_payload`),
or Copy elements — no other move-out. Verification in snapshot:
targeted rc_basic/big_struct_sync/local_executor_rc/
spec34_local_executor_example/std_on_demand/qa_item TOTAL 72 PASS 58
FAIL 0 SKIP 14; smoke 60/55/0/5; archcheck 511 files 0 violations.
Note: `box_across_await` interp leg now compiles but panics
"panic in a destructor during unwinding" (exit 101) — reproduced
identically on the main tree at HEAD, pre-existing and outside paths,
masked before by the rc parse rejection; needs its own task.


## Files changed
- std/sync/once.ax
- std/sync/rc.ax
- tests/ui/copy_generic/qa_item_mut_capture_err.ax
- tests/ui/copy_generic/qa_item_returned_mut_view_err.ax
- tests/ui/copy_generic/qa_item_stored_mut_view_err.ax
- tests/ui/copy_generic/qa_item_tuple_mut_view_err.ax
- _workspaces/reports/T593z-report.md

STATUS: COMPLETE round=1
