# T542 Report — E13.1 Oracle UB-06 capability-alias detector

## Summary

The MIR oracle (`--interp`) now reports UB-06 (`AX_UNSAFE_INTERP_UB`, `data.ub_kind = "capability_alias_violation"`,
exit 125):
- a raw-pointer write into bytes read-locked by an active `view`;
- a raw-pointer read or write into bytes uniquely locked by an active `mut_view`, through a pointer not derived from it.

A lock starts at `MakeView` / `MakeMutView` (a whole-local `Ref` whose destination is a `view` / `mut_view`). It ends at
the capability's semantic last use. That end point comes from a per-body side table that `compiler/own` computes with
the same effect functions as the capability checker. The oracle does not re-derive liveness (ADR-0034).

## Design

1. **Where the facts come from (`compiler/own/cap.ax`).**
   - `own_cap_facts_build(body, arena)` builds `OwnCapFacts`:
     - the candidate holder locals: the closure of whole-local `Ref` destinations through whole-local copies, moves and
       aggregate operands, the same propagation as `own_cap_check`;
     - per block, the live-out bitset of those locals, from a backward dataflow. The transfer functions are the exact
       duals of `cap_stmt_effect` / `cap_term_uses` / call-destination kill. A use wins over a kill, as in
       `cap_local_used_from`.
   - `own_cap_live_at(facts, body, bb, stmt, l)` answers "is `l` used at or after this position before a kill". It
     scans the rest of the block with `cap_stmt_effect` / `cap_term_uses`, then reads the live-out bit. This is the
     `cap_local_used_from` query (T157 semantic last use) answered from the table.
   - `own_cap_stmt_binds(body, bb, stmt, src)` states the holder-propagation rule of `cap_visit_stmt`: a whole-local
     copy or move, or an aggregate operand, except the inline call-argument closure.
   - `own_cap_facts_is_holder` tests membership.
   - The interp reads the table through these functions only. There is no MIR or driver change: interp is above own in
     the layer order (`archcheck_rules.txt`). The facts are built lazily, once per body, cached by body pointer in
     `InterpCtx.cap_fcache`, and stored in `ctx.arena`.
2. **Locks (`compiler/interp`).**
   - `exec_mir_body` keeps an `InterpFramePos` (body, frame storage, current block and statement; the terminator is
     `stmt == stmt_count`) and publishes it in `ctx.cap_pos`. The previous value is restored on return.
   - `exec_assign_ref` creates a lock `{host [lo, hi), is_mut, derived, pos, holders[8], pointee type}` when the `Ref`
     destination is a whole-local holder candidate of a tracked frame. The byte range is the pointee size, or
     `len * elem` for a slice view; `str` views are not locked.
   - No lock is created where the facts are missing: comptime, `async_lowered` bodies (own skips them), frames run by
     the thread and fiber schedulers (`interp_cap_frame_pos` requires the frame's storage and body to match), and
     bodies without candidates.
3. **How locks are released.**
   - (a) Lazily, when an access overlaps the lock: if no holder is live at the owning frame's current position
     (`own_cap_live_at`), the lock is removed and the access is allowed.
   - (b) Eagerly, when a holder is reassigned or its storage ends (`interp_caplock_before_stmt`, which also adds holders
     via `own_cap_stmt_binds`). A lock with no holders left is removed.
   - (c) When the frame returns (`interp_caplock_release_frame`).
   - A capability passed to a call stays live during the callee, because the caller is at its `Call` terminator, which
     uses the holder.
4. **Checked accesses.** Places resolved by `get_place_ptr` record the kind of their last dereference
   (`ctx.cap_deref_kind`: none / raw / capability). Checks run only when the last dereference went through a raw
   pointer:
   - typed loads (`interp_load_place_ptr`) are reads;
   - assignment destinations (use, aggregate, repeat, ref, len, scalar paths) are writes;
   - `ptr_copy` / `ptr_copy_nonoverlapping` are a read of the source and a write of the destination;
   - `ptr_write_bytes` is a write.
5. **Derived pointers.** A raw pointer derived from a capability whose referent overlaps a `mut_view` lock marks that
   lock `derived`. Two cases count:
   - a cast of a `view` / `mut_view` value to `*T` (`address_of(*mv)` lowering);
   - a `Ref` to a raw-pointer destination whose place's last dereference is through a capability
     (`address_of_mut((*mv)[0])`).
   A derived `mut_view` lock accepts raw accesses.
6. **Interior mutability.** An access that lies entirely inside a field, or an array element, whose struct name starts
   with `UnsafeCell`, `Atomic`, `Volatile` or `Mmio` is exempt. This is `BOOTSTRAP-SHORTCUT(T505)`: name-based until
   these types carry lang items; std only has `Atomic<T>`.
7. **Diagnostic.** `interp_report_cap_alias` reports at the current span. The two messages are:
   - "write through a raw pointer to a region read-locked by an active view";
   - "access through a raw pointer not derived from the active mut_view that uniquely locks the region".
   Each carries `data.ub_kind = capability_alias_violation`.
8. **Harness.** `tests/selfhost/interp/gen_interp_tests.py` gets one line: `("compiler.own.cap", "compiler")` in
   `UNIT_MODULES`, because the interp unit bundle now needs the own facts API. The coordinator approved the change and
   added the file to `paths:`. The driver and interp_opt bundles already contained `compiler.own.cap`. I did not edit
   or list any bundle; snapshot and accept regenerate them. I checked it by running the generator in a scratch copy.
   The resulting `qa_interp_all.ax` passes natively and under `--interp`.

### Known limits (no false positives; possible false negatives)
- The `derived` flag is per lock, not per pointer. After any pointer has been derived from a `mut_view`, an unrelated
  pointer into the same region is no longer caught. The stacked rule "a derived pointer is invalidated when `mv` is
  used directly again" (AXS-UNS-014 bullet 3) is also not modelled. Real per-pointer provenance tags would need tagged
  pointer values in the oracle.
- A capability returned from a callee (`_0 = &...`) loses its lock when the callee returns; the lock is not transferred
  to the caller's destination. A capability stored into a projected place (`s.v = view(x)`) is not locked. This matches
  what `own` tracks.
- Accesses through capabilities created by `view_from_raw` are not raw accesses and are not checked.

## Results

All runs used `build-snap-T542` (HEAD 4352176 + this change set; bundles regenerated by `taskctl snapshot`) unless
stated otherwise.

**Build and fixed point.**
- `python tools/build_axiomc.py` gave `FIXED-POINT (O1) OK` (axiomc2 == axiomc3, sha256 7a968bff...) and
  `BUILD-AXIOMC OK`.

**Task tests (`tests/run/unsafe/oracle_ub_alias`, 10 programs + 5 `.test` pins).** All pass.
- UB tests are `modes: interp` with `reason: oracle-only check`, as UB detection is oracle-only by design. Each one pins:
  - the message;
  - the `file:line:col` span;
  - exit 125;
  - via its `pin_ub_kind_*.test`, the JSON `"data":{"ub_kind":"capability_alias_violation"}`.
- Positive tests run in interp, native and native-O1 with checked stdout. They cover:
  - access after the last use while still in lexical scope;
  - pointers derived from a `mut_view` (local, and through a `mut_view` parameter with pointer arithmetic);
  - raw reads and `ptr_copy` out of a `view`;
  - an `UnsafeCell` sub-region;
  - a disjoint sibling field;
  - a view variable reassigned to another place.
- Negative tests cover:
  - a raw write under a `view`;
  - raw read and raw write under a `mut_view` through an unrelated pointer (whole array, and a struct field = partial
    overlap);
  - a loop where the view is used again only via the back edge;
  - `ptr_write_bytes` under a `view`.

**`taskgate --task T542 -j 2`: exit 0.**

| part | ids | results | PASS | FAIL |
|------|-----|---------|------|------|
| own | 15 | 25 | 25 | 0 |
| affected | 308 | 711 | 711 | 0 |
| smoke | 35 | 56 | 56 | 0 |

- The affected set includes the selfhost groups `interp/qa_interp_all.ax`, `driver/qa_driver_full_interp.ax` and
  `qa_driver_full_native.ax`, `interp_opt/*`, `own`, `own_mir_verify`, `cap` and `obj_link_driver`, plus their
  `bundles_current.test`.
- BASELINE OK; archcheck clean (252 files, 0 violations); WEAK-NATIVE 0 in the task's own and changed tests.
- Wall time 3532 s.

**Required suites.**
- `run/unsafe` (snapshot): TOTAL 123, PASS 115, FAIL 0, SKIP 8. The skips are the native modes of oracle-only tests.
- `run/own*`: 54/54 PASS.
- `mir/unsafe`: 11/11 PASS.
- These two were run with the main-tree build `build-T542`. In that tree, `run/unsafe/addr_native/qa_freestanding_direct`
  failed: the object references VirtualQuery and VirtualAlloc. That comes from another task's uncommitted
  `compiler/lir/builder.ax` in the main tree. It passes in the snapshot.

**Interp unit bundle.**
- Generated in a scratch copy with the edited generator.
- Native: all three members pass.
- `--interp`: all pass in 55 s. The detector runs over the compiler's own interp code and reports nothing.

**Performance (lock bookkeeping).**
- Baseline is `build-snap-T449c/build/axiomc2.exe`, i.e. HEAD 4352176 without this change. Each test ran twice per
  compiler, interleaved on the shared machine while the T504 gate was running.

| test (`--interp`) | baseline ms | T542 ms |
|---|---|---|
| std/async/waker/cancel_self_waking | 94860, 84001 | 86607, 85346 |
| std/arena/qa_interner | 1566 (cold), 362 | 394, 365 |
| selfhost interp bundle (qa_interp_all) | 39506, 34571 | 39322, 35044 |

- Differences are within run-to-run noise (about 1-2 %).
- Why the cost is low:
  - with no active locks, the extra work per statement is one `caplock_len > 0` test and two position stores;
  - raw accesses are checked only when a lock exists, and liveness is computed only for overlapping locks;
  - facts are built once per body.

## Spec deviations

None found: no compiler or std code was flagged by the detector in the runs below. That covers the interp unit bundle
under `--interp` and the selfhost interp/driver groups.

A related finding that is not a deviation: axiom0 (frozen) ICEs (`TypeInterner: invalid id 0` in x64 isel) on a
pattern like `let pos = view_param.ptr_field; (*pos).f`, where the local's pointer type is inferred from a field
whose pointee struct is declared later. I worked around it with explicit annotations in `interp.ax`. I filed nothing,
since axiom0 only needs to build axiomc and the workaround is in place.

## Files changed
- compiler/own/cap.ax
- compiler/interp/value.ax
- compiler/interp/frame.ax
- compiler/interp/interp.ax
- tests/selfhost/interp/gen_interp_tests.py
- tests/run/unsafe/oracle_ub_alias/ok_after_last_use.ax
- tests/run/unsafe/oracle_ub_alias/ok_derived_from_mut_view.ax
- tests/run/unsafe/oracle_ub_alias/ok_disjoint_and_reassigned.ax
- tests/run/unsafe/oracle_ub_alias/ok_raw_read_under_view.ax
- tests/run/unsafe/oracle_ub_alias/ok_unsafecell_subregion.ax
- tests/run/unsafe/oracle_ub_alias/ub_mut_view_raw_read.ax
- tests/run/unsafe/oracle_ub_alias/ub_mut_view_raw_write.ax
- tests/run/unsafe/oracle_ub_alias/ub_view_loop_reuse.ax
- tests/run/unsafe/oracle_ub_alias/ub_view_ptr_write_bytes.ax
- tests/run/unsafe/oracle_ub_alias/ub_view_raw_write.ax
- tests/run/unsafe/oracle_ub_alias/pin_ub_kind_ub_mut_view_raw_read.test
- tests/run/unsafe/oracle_ub_alias/pin_ub_kind_ub_mut_view_raw_write.test
- tests/run/unsafe/oracle_ub_alias/pin_ub_kind_ub_view_loop_reuse.test
- tests/run/unsafe/oracle_ub_alias/pin_ub_kind_ub_view_ptr_write_bytes.test
- tests/run/unsafe/oracle_ub_alias/pin_ub_kind_ub_view_raw_write.test

STATUS: COMPLETE round=0
