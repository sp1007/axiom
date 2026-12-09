# T514b report: E13.3 global-allocator dispatch of the heap intrinsics

## Summary

With `@global_allocator static A: G` (G a non-generic `impl GlobalAlloc for G`), MIR construction now rewrites every call
of the host heap intrinsics (ADR-0058 D2, SPEC-52 AXS-FRE-012 item 3):

- `heap_alloc(size, align)` → `G.alloc(view(A), Layout { size, align })`
- `heap_free(p, size, align)` → `if p != null { G.dealloc(view(A), p, Layout { size, align }) }`
- `heap_realloc(p, old, new, align)` → `q = G.alloc(view(A), Layout { new, align })`; if `q != null` and `p != null`:
  copy `min(old, new)` bytes p → q (builtin `ptr_copy_nonoverlapping<u8>`), then `G.dealloc(view(A), p, Layout { old, align })`;
  the result is `q` (null result leaves `p` untouched).

Arguments are evaluated once, left to right, before the call, as for the intrinsic.

## Design choice: rewrite at MIR construction (`compiler/mir/builder.ax`)

Every consumer of a function body (own-verify, the interpreter oracle via `resolve_or_build_mir_body`, the native
pipeline at -O0 and -O1, `inspect --emit=mir`) builds bodies with `mir_build_fn` / `mir_build_fn_subst`. Rewriting the
call there means:

- interp and native see the same MIR, so they agree by construction; no change to `compiler/interp` or the backend;
- the rewritten MIR goes through the verifier like any user call (no unverified path);
- the rewrite precedes reachability and the capability closure, so a freestanding image no longer reaches
  `__ax_host_heap_*` (empty import directory) and typeck's existing rule (RT_CAP_HEAP_ALLOC admitted in freestanding
  when a valid global allocator exists) is now backed by real code;
- `compiler/driver/pipeline.ax` (lock) did not need editing.

Rules:

- The bodies of the registered allocator's own `alloc` / `dealloc` are not rewritten (an allocator that itself calls
  `heap_alloc`, e.g. one layered over the host heap, must not recurse into itself).
- Only `GlobalAlloc` registrations dispatch. Invalid registrations are typeck errors already; an `Allocator`-only
  registration is not dispatched.
- Without a registration nothing changes: hosted programs compile byte-identically (checked, see Tests).
- Impl members are re-registered in later passes under a `_<id>` suffix (`alloc_2147483648`); the member lookup strips
  that suffix (10+ digits after `_`) so the dispatch fires in every pass, not only in the first.

## Probe: "box_new<T> with Drop T didn't run Drop under --interp"

Root cause is in std, outside this task's paths: `std/alloc/box.ax` declares `pub fn box_new<T>(val: T) -> Box`
(the bare generic `Box`, no type argument). The result's `T` is unresolved, so no drop glue for `T` is attached:
the interpreter skips `Drop`, and the native image even imports an unresolved `Box.dll!drop`. MIR shows a bit copy
`_3 = copy _1` and the value is never dropped through `T`. A typed `Box<T>` (built in the tests as
`Box<T> { ptr: heap_alloc(..) as *mut T }`) drops exactly once and only then deallocates, in both modes, before and
after this change. **Follow-up needed (std owner):** change the signature to `-> Box<T>` and add a regression test that
uses `box_new` with a Drop type. Not fixed here because the task forbids std edits and the fix is a std change.

## Tests

New tests:

- `tests/run/global_allocator/counting_box_vec_string.ax`: hosted counting allocator (static pool). Covers `Box` alloc
  and drop, `Vec` growth (4 allocations for 9 pushes), `String` push incl. a 2-byte UTF-8 char, `heap_realloc`
  (alloc + copy + dealloc), `heap_free`, `heap_free(null)` not forwarded, pointer-in-pool check, and the
  "Xin chào thế giới" line. Exact stdout; interp, native, native-O1.
- `tests/run/global_allocator/box_drop_before_dealloc.ax`: `Box<Noisy>`; the output order `drop 7` then `dealloc 1`, with
  counts drops=1, deallocs=1. Exact stdout; interp, native, native-O1.
- `tests/std/global_alloc_dispatch/freestanding_box_vec.ax`: `--profile freestanding` with `StaticBumpAllocator`,
  `Box` + `Vec`; exit 42 (smaller codes name the failed check). interp, native, native-O1.
- `tests/std/global_alloc_dispatch/zero_imports.test` + `zero_imports_oracle.py`: builds the freestanding program at
  O0 and -O1, checks that the PE import directory and IAT are empty, that no `KERNEL32` or `__ax_host_heap` string is
  present, and that the image exits 42.
- `tests/std/global_alloc_dispatch/ui_box_without_global_allocator.ax`: freestanding `box_new` without a registration →
  `AX_DRIVER_PROFILE_FORBIDDEN_CAP`.

Before the change (baseline compiler) the freestanding program failed with `AX_LINK_UNDEFINED_SYMBOL
'__ax_host_heap_free'`, and the counting program's counters stayed at 0. Both prove the tests are live.

The UI test builds `Box<i32>` from `heap_alloc` rather than with `box_new<i32>(..)`. That call also reports
`AX_TYPE_MISMATCH` at `<std>/alloc/box.ax:41` on HEAD (the same bare-`Box` std bug), which would add a second error.

### Results (snapshot `build-snap-T514b`, compiler `build-T514b/axiomc.exe`, `-j 2`)

- Snapshot build `tools/build_axiomc.py`: OK, with an O1 fixed point (axiomc2 == axiomc3, sha256 c9fdfbde48da2f99…).
  The stage0 guard passed (6 smoke programs byte-identical).
- Task tests (`run/global_allocator`, `std/global_alloc_dispatch`), interp + native + native-O1 + ui + oracle:
  **11/11 PASS**.
- Smoke set (`--smoke`): **57/57 PASS**.
- Selfhost groups of the changed module (`selfhost/mir`, `selfhost/interp`): **18/18 PASS**.
- Affected set (570 ids):
  - which tests: every test that uses `heap_alloc` / `heap_free` / `heap_realloc` / `global_allocator` /
    `GlobalAlloc` / `StaticBump` / `box_new` / `vec_push` / `string_push`, plus all of `mir/`, `diff/` and `verify/`;
  - result: **952 PASS, 6 FAIL, 1 SKIP** (959 variants).
  - The 6 failures are `std/async/reactor/iocp_completion_wakeup.ax` and `std/async/reactor/qa_reactor_timer_edge_cases.ax`
    in all three modes. They fail identically with the HEAD compiler (`axiomc2_O1_738f56c7…`, `--no-cache`), so they
    were already failing and are not regressions. They are not listed in `_workspaces/baseline-failures.txt`: QA please
    triage.
  - `--affected compiler/mir/builder.ax` selects 1301 tests (almost the whole suite). The dispatch fires only on
    calls to the heap intrinsics in programs that register a `@global_allocator`, so the symbol-based set above was used.
- Hosted programs without a global allocator: 108 executables (run/drop, run/basic, run/generic, and every run test
  using Box/Vec/String; at O0 and -O1) built by the new compiler are **byte-identical** to the HEAD compiler's.
- Stage1 probe (interp and native): counts 22 for direct `ALLOC.alloc` / `ALLOC.dealloc` calls mixed with dispatched
  `heap_alloc` / `heap_free`. Before the `_<id>` suffix fix, only the first pass dispatched and the count was 11.

## Files changed

- compiler/mir/builder.ax
- tests/run/global_allocator/counting_box_vec_string.ax
- tests/run/global_allocator/box_drop_before_dealloc.ax
- tests/std/global_alloc_dispatch/freestanding_box_vec.ax
- tests/std/global_alloc_dispatch/ui_box_without_global_allocator.ax
- tests/std/global_alloc_dispatch/zero_imports_oracle.py
- tests/std/global_alloc_dispatch/zero_imports.test
- _workspaces/reports/T514b-report.md

STATUS: COMPLETE round=0
