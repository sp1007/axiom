# Review of T564a (`39dbe850`), imported with one fix

T564a: `flatten` over a generator of generators, capturing closures in the `std.iter` adapters.
The code is the change parked from the local session, except `verifier.ax`, which Muse made smaller:
the loosening of the drop-flag check in the parked version is gone. That was the right decision.

## Found and fixed here

Correct programs were refused with `--panic unwind`: `AX_VERIFY_TYPE_MISMATCH: drop flag local does
not have bool type`, 13 tests of `run/closure_refill/unwind_*`. The new rule of `verify_mir_drop_flags`
takes a temporary at the tail with a name or a span for a local of an inlined callee. A drop flag that
was adopted from an existing local (`compiler/mir/drop.ax`) kept the span of that local, so the
verifier skipped the flag. The flag now has no name and no span, like every other flag.

The gate on Linux could not see it: these tests are for Windows only.

## Checked

- Fixed point of the compiler, before and after the fix.
- Own program (`build-n6/r101/b.ax`), `-O0`, `-O1`, `-O2`: a closure with a droppable capture and `break`,
  a closure that changes a captured variable, `filter` over `flatten`, `return` out of a loop. Values and
  order of the drops agree with a calculation by hand.
- 682 tests of iterators, generators, closures, traits, MIR, verifier, interpreter: only the 13 above
  failed; they pass with the fix.

## Tóm tắt

T564a đạt sau khi sửa một lỗi: chương trình đúng bị từ chối khi bật `--panic unwind` (13 test chỉ chạy
trên Windows nên Muse không thấy).
