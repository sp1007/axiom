# T514d report — returned views (AXS-CAP-010), `fn(mut_view<T>)` verify, `AX_CAP_DMA_ACTIVE_CONFLICT`

## Summary

ADR-0058 D1 and D5 are implemented in the self-hosted compiler.

### D1: returned views with single-root elision (SPEC-11 AXS-CAP-010)

- **Signature (definition site)**, in `compiler/own_mir_verify/session.ax`. The blanket rejection in
  `check_fn_stored_view_escape` is replaced by the root rule. If the first parameter is named `self` and has type
  `view<..>` / `mut_view<..>`, it is the root. Otherwise the root is the single parameter whose type contains a view.
  A returned `mut_view` needs a root that contains a `mut_view`. Anything else is `AX_TYPE_STORED_VIEW_ESCAPE` on
  the return type. A fn reachable both as an impl/trait member and as a top-level item is now reported once; before
  this change, impl methods were reported twice.
- **Callee**: `own_returned_view_check` in `compiler/own/init.ax`, called from `own_check_init_only`, so it runs on
  both the driver pipeline path and the session path. It is a typed, flow-insensitive provenance pass with the bits
  ROOT, FOREIGN and LOCAL:
  - The root parameter is ROOT. Every other view parameter is FOREIGN.
  - `&place` without a deref is LOCAL. Statics, TLS and consts have no provenance.
  - A reborrow through `*l` takes the provenance of `l`. A raw-pointer deref has none, because the unsafe author is
    responsible for it (AXS-CAP-008).
  - Copy, move and aggregate take the union of their sources. A call result takes the provenance of the callee's root
    argument. Casts reset to none.

  Any write into `_0` that carries FOREIGN or LOCAL is reported as `AX_CAP_OUTLIVES_OWNER` at that statement.
  `compiler/own/cap.ax` already reports a direct view of a local or by-value parameter that is stored into `_0`.
  It no longer reports a deref reborrow stored into `_0` (`cap_store_outlives`), because that data belongs to the
  caller and the new pass checks it.
- **Caller**:
  - `own_mark_returned_view_calls` (init.ax) is called from `session_mark_body_copy_locals`, which the driver
    already runs right before `own_cap_check`. For each call whose callee returns a view, it marks the destination
    place and the root argument operand with the root's view kind (`MirPlace.view_kind`). The root is read only from
    the callee fn type (`own_fn_returned_view_root`), so it works across modules.
  - In `compiler/own/cap.ax` the call destination inherits the root argument's capability, including through chains
    such as `a.inner().first()` (`cap_fast_resolve_reborrow_owner`). The candidate-holder closure gets a call edge.
    Outlives is checked when the capability is stored.
  - **Live range**: a capability obtained from a returned view carries `CAP_VK_RETURNED`. A conflicting borrow of the
    owner is reported only while some holder of that capability is still used (`cap_local_used_from`, AXS-CAP-009).
    This is the spec's "for the returned value's whole live range". It is needed because the MIR has no
    `StorageDead`, so without it a block-scoped `let m = b.first()` would block `b` until the function ends. Plain
    `view(x)` locals keep their previous behaviour, so the AXS-CAP-003 tests are unchanged.

### `fn(mut_view<T>)` call through a function pointer

The actual failure was `AX_VERIFY_TYPE_MISMATCH` on `let f: fn(mut_view<u32>) = bump`: the two `TY_FN` types are
structurally equal but interned under different ids. `verify_types_compatible` (`compiler/verify/verifier.ax`) now
compares two `TY_FN` types structurally: same safety, ABI and target features, and compatible parameter and result
types. The call then verifies and runs in interp, native and native-O1.

### D5: `AX_CAP_DMA_ACTIVE_CONFLICT`

- The code is 324. It is added in `compiler/diag/code.ax` (name, default message). No `--explain` registry entry
  was added: `compiler/diag/explain/mod.ax` pins the count at 39, and so do three probes outside `paths:`
  (`tests/run/diag_ux2/diag_ux2_probe.ax.in:472`, `tests/run/diag_ux2/qa_t497_probe.ax.in:86`,
  `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in:382`). Follow-up: add the explain
  entry and raise those three pins to 40 in one change.
- In `own_check_use` (init.ax), a use after move of a local whose type is the struct `std.core.dma.DmaBuffer` is
  reported with the DMA code. The type is matched by `module_path` plus name. The move must be covered by a call or
  aggregate whose destination type is `std.core.dma.DmaTransfer` (`own_dma_active_conflict`). Any other move stays
  `AX_MOVE_USE_AFTER_MOVE`; the test `dma_other_move_stays_use_after_move.ax` covers this.
- The two std tests are re-pinned to the new code.

### Implementation notes

- The new code lives in the existing modules `compiler/own/init.ax` and `compiler/own_mir_verify/session.ax`.
  New module files would have required editing the selfhost bundle module lists under `tests/selfhost/**`, which are
  outside `paths:`.
- Tests that pin `AX_TYPE_STORED_VIEW_ESCAPE` on a signature that is now valid: none.
  - `tests/ui/cap/test_view.ax` and `tests/ui/concurrency/tls/tls_escape_return.ax` have no view parameter, so they
    stay errors.
  - The selfhost `own_mir_verify` corpus uses the same `test_view.ax`.

## Tests

- `tests/ui/cap_return_view/` (15 tests):
  - Signature: `sig_two_roots`, `sig_no_root`, `sig_mut_from_view_root` (trait method and free fn),
    `sig_aggregate_no_root` (`Option<view<u32>>`) → `AX_TYPE_STORED_VIEW_ESCAPE`.
  - Callee: `callee_view_of_local` (spec row `bad2`), `callee_view_of_by_value_param`, `callee_non_root_param`,
    `callee_reborrow_of_local_view` → `AX_CAP_OUTLIVES_OWNER`.
  - Caller: `caller_conflict_read` (spec row), `caller_conflict_mut`, `caller_outlives_owner`,
    `caller_move_owner_while_viewed`.
  - DMA: `dma_read_while_active`, `dma_write_while_active` → `AX_CAP_DMA_ACTIVE_CONFLICT`; and
    `dma_other_move_stays_use_after_move`.
- `tests/run/cap_return_view/` (interp, native, native-O1; stdout and exit code checked):
  - `accessors.ax`: struct-field and array-element accessors, writes through a returned `mut_view` that the owner
    observes, nested `inner_mut().a_mut()`, and the chain `o.inner().first()`.
  - `generic_and_modules.ax`: generic `impl<T> Vec2<T>` accessors, and a free fn whose root is its second parameter,
    defined in module `geom` and used from `main`.
  - `fn_ptr_mut_view_param.ax`: `fn(mut_view<u32>)` called directly and passed to a function.
- Re-pinned: `tests/std/freestanding_core/ui_dma_{read,write}_while_active.ax`.

## Results

- Build: `python tools/build_axiomc.py --out build-T514d/build` →
  `FIXED-POINT (O1) OK` (sha256 892f0050…), `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`.
- `axtest --compiler build-T514d/build/axiomc.exe --exclude-requires axiom0-internal -j 2 --no-cache` over
  `cap_return_view std/freestanding_core run/diag_ux2 conformance/p19/e19_4 ui/cap ui/own ui/verify run/cap run/own
  run/verify ui/init ui/ptr run/native_own`: TOTAL 217 PASS 217 FAIL 0, WEAK-NATIVE 0.
- Selfhost groups of the changed modules, `selfhost/{own,cap,own_mir_verify,verify,diag}` (`-j 2 --gate`):
  TOTAL 31 PASS 31 FAIL 0.
- Not mine: `compiler/driver/pipeline.ax` is modified in the working tree by another task (T514a); it is not part of
  this change set.

## Files changed
- compiler/own/cap.ax
- compiler/own/init.ax
- compiler/own_mir_verify/session.ax
- compiler/verify/verifier.ax
- compiler/diag/code.ax
- tests/std/freestanding_core/ui_dma_read_while_active.ax
- tests/std/freestanding_core/ui_dma_write_while_active.ax
- tests/ui/cap_return_view/sig_two_roots.ax
- tests/ui/cap_return_view/sig_no_root.ax
- tests/ui/cap_return_view/sig_mut_from_view_root.ax
- tests/ui/cap_return_view/sig_aggregate_no_root.ax
- tests/ui/cap_return_view/callee_view_of_local.ax
- tests/ui/cap_return_view/callee_view_of_by_value_param.ax
- tests/ui/cap_return_view/callee_non_root_param.ax
- tests/ui/cap_return_view/callee_reborrow_of_local_view.ax
- tests/ui/cap_return_view/caller_conflict_read.ax
- tests/ui/cap_return_view/caller_conflict_mut.ax
- tests/ui/cap_return_view/caller_outlives_owner.ax
- tests/ui/cap_return_view/caller_move_owner_while_viewed.ax
- tests/ui/cap_return_view/dma_read_while_active.ax
- tests/ui/cap_return_view/dma_write_while_active.ax
- tests/ui/cap_return_view/dma_other_move_stays_use_after_move.ax
- tests/run/cap_return_view/accessors.ax
- tests/run/cap_return_view/generic_and_modules.ax
- tests/run/cap_return_view/fn_ptr_mut_view_param.ax

STATUS: COMPLETE round=0
