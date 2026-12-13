# T514h report — owner access while a capability is live (SPEC-11 AXS-CAP-011, ADR-0059 D3, ADR-0061)

## Summary
Implemented direct owner READ / WRITE / MOVE checking while an overlapping `view` / `mut_view` capability is live (SPEC-11 AXS-CAP-011, ADR-0059 D3), including moves of an owner while a direct or closure-held capability is live (`AX_CAP_OUTLIVES_OWNER`, AXS-CAP-004), and two-phase activation for temporary call-argument `mut_view`s (ADR-0061).

Key implementation details:
- **`compiler/own/cap.ax`, `compiler/own/init.ax`**:
  - `own_cap_check_access` is called from `own_check_init_only` (after `own_cap_check` reports no AXS-CAP-003/004 errors), reusing the per-body slot dataflow with a `CapAccess` context and `OwnCapFacts` last-use liveness.
  - **Access classification**: READ (copy operands, `len`, `discriminant`, switch/assert operands, index/sub-slice locals) conflicts with live `mut_view` → `AX_CAP_CONFLICT_READ`; WRITE (whole/projected assignment and call destinations, compound assignments) conflicts with any live `view`/`mut_view` → `AX_CAP_CONFLICT_MUT`; MOVE (by-value operand of a non-Copy place without dereference) conflicts with any live capability (direct, returned, or closure-captured) → `AX_CAP_OUTLIVES_OWNER`.
  - **Region overlap & exclusions**: uses `own_region_relate_in_body` (disjoint fields/constant indices allowed; unknown/dynamic index overlap conflicts). Raw-pointer dereferences are skipped (AXS-CAP-008). Destination writes check liveness strictly after the statement/call (`capa_live_after`). Capabilities behind a dereference not crossed by the access are skipped for reads and for non-dropping pointer/view writes (`capa_behind_deref`). Diagnostics are merged per span with strongest rank winning (MOVE > WRITE > READ).
  - **Two-phase activation for temporary call-argument `mut_view`s (ADR-0061)**: `capa_build_reserved` runs a single linear O(stmts + terms) pass over the body to mark unnamed compiler temporaries (`MIR_LOCAL_TEMP`) that have a single definition (`MIR_STMT_ASSIGN` whole-local `MIR_RVALUE_REF` with `MIR_BORROW_MUT`), a single use in the entire body as a direct argument of one `MIR_TERM_CALL` terminator, and are not live after that call (`!capa_live_after`). In `capa_check`, direct owner READs (`CAP_ACC_READ`) skip conflicts against such reserved non-returned (`(cv_raw & CAP_VK_RETURNED) == 0`) holders, allowing `f(mut_view(*b), b.n)` and `bump(mut_view(a), a)` across all 84 self-host sites. Direct owner WRITEs (`AX_CAP_CONFLICT_MUT`), MOVEs/drops (`AX_CAP_OUTLIVES_OWNER`), named `let` bindings (`MIR_LOCAL_USER`), returned-view temporaries (`CAP_VK_RETURNED`), and AXS-CAP-003 borrow conflicts remain rejected.
- **Tests**:
  - 23 UI tests in `tests/ui/cap_owner_access/` covering the AXS-CAP-011 matrix, moves (direct + closure capture + closure return), nested closure reader write, disjoint fields, post-last-use access, raw pointer exemption, destination/pointer reads, positive two-phase call-arg reads (`two_phase_call_arg_read_ok.ax`), and all four negative two-phase boundaries (`two_phase_write_in_arg.ax`, `two_phase_move_in_arg.ax`, `two_phase_named_local_read.ax`, `two_phase_returned_view_arg_read.ax`). Replaced the earlier blocked negative `arg_read_after_mut_view_arg.ax`.
  - 2 run tests in `tests/run/cap_owner_access/` (`interleaved_owner_access.ax`, `returned_and_closure_ranges.ax`) verified in interp, native, and native-O1 with exact `stdout:` and non-zero `exit:`.

## Files changed
- compiler/own/cap.ax
- compiler/own/init.ax
- tests/run/cap_owner_access/interleaved_owner_access.ax
- tests/run/cap_owner_access/returned_and_closure_ranges.ax
- tests/ui/cap_owner_access/access_after_last_use_ok.ax
- tests/ui/cap_owner_access/closure_write_while_reader_live.ax
- tests/ui/cap_owner_access/compound_assign_while_mut_view.ax
- tests/ui/cap_owner_access/destination_and_pointer_reads_ok.ax
- tests/ui/cap_owner_access/disjoint_fields_ok.ax
- tests/ui/cap_owner_access/index_write_unknown_overlap.ax
- tests/ui/cap_owner_access/move_after_last_use_ok.ax
- tests/ui/cap_owner_access/move_let_while_mut_view.ax
- tests/ui/cap_owner_access/move_while_closure_result_live.ax
- tests/ui/cap_owner_access/move_while_closure_view_live.ax
- tests/ui/cap_owner_access/move_while_field_view.ax
- tests/ui/cap_owner_access/nested_closure_write_while_reader_live.ax
- tests/ui/cap_owner_access/read_while_mut_view.ax
- tests/ui/cap_owner_access/read_while_returned_mut_view.ax
- tests/ui/cap_owner_access/read_while_views_ok.ax
- tests/ui/cap_owner_access/reborrow_after_last_use_ok.ax
- tests/ui/cap_owner_access/reborrow_chain_write.ax
- tests/ui/cap_owner_access/reborrow_field_read_while_mut_view.ax
- tests/ui/cap_owner_access/two_phase_call_arg_read_ok.ax
- tests/ui/cap_owner_access/two_phase_move_in_arg.ax
- tests/ui/cap_owner_access/two_phase_named_local_read.ax
- tests/ui/cap_owner_access/two_phase_returned_view_arg_read.ax
- tests/ui/cap_owner_access/two_phase_write_in_arg.ax
- tests/ui/cap_owner_access/write_after_raw_pointer_ok.ax
- tests/ui/cap_owner_access/write_while_mut_view.ax
- tests/ui/cap_owner_access/write_while_view.ax

## Tests
All builds and tests ran inside the clean snapshot `build-snap-T514h/` using the stage-2/3 fixed-point compiler `build-snap-T514h/build/axiomc.exe` (`sha256=81d486bb7dc871360e89232df2fa847f26b9018377f09780bd3c8f4fec261289`). No pre-existing test verdict changed.

| Command / Group | Result |
|---|---|
| `python tools/build_axiomc.py --root build-snap-T514h --out build-snap-T514h/build --stage 3` | **FIXED-POINT (O1) OK** (`axiomc2_O1 == axiomc3_O1`, 11171328 bytes), **STAGE0-GUARD OK** (6/6 byte-identical) |
| `axtest.py --no-cache -j 4 --filter cap_owner_access` | **29/29 PASS** (`FAIL 0`, `WEAK-NATIVE 0`) |
| `axtest.py -j 4 --smoke` | **56/56 PASS** (`FAIL 0`, `WEAK-NATIVE 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter ui/cap/` | **5/5 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter run/cap/` | **6/6 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter ui/cap_return_view/` | **29/29 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter run/cap_return_view/` | **12/12 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter ui/own/` | **11/11 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter run/own/` | **9/9 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter ui/slice/` | **4/4 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter run/slice/` | **36/36 PASS** (`FAIL 0`, `WEAK-NATIVE 16` pre-existing) |
| `axtest.py --exclude-requires axiom0-internal --filter perf/own_scaling` | **13/13 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter selfhost/own/` | **4/4 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter selfhost/cap/` | **4/4 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter selfhost/own_mir_verify/` | **6/6 PASS** (`FAIL 0`) |
| `axtest.py --exclude-requires axiom0-internal --filter std/` | **777/777 PASS** (`FAIL 0`, `WEAK-NATIVE 0`) |
| `python build-snap-T514h/tools/archcheck.py` | **0 violations** (270 files scanned) |
| `python .claude/skills/axiom-tasks/scripts/harness_check.py` | **HARNESS OK** |
| `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514h` | **OK** (27 files listed, 0 unlisted, 0 out-of-path) |

## Spec deviations
none

## Follow-ups
- (Pre-existing, noted in earlier report) `own_cap_check` keeps the capability of a named `view`/`mut_view` local active for the rest of the function even after its last use or block end (`{ let m = mut_view(a); *m = 7u32 } let r = view(a);` reports `AX_CAP_CONFLICT_READ`), contradicting AXS-CAP-009. Untouched in T514h; suggest triaging separately or folding into T514o.

## Round 1 (Fix for QA Round 0 F1)
- **Root cause**: In `compiler/own/cap.ax` (`cap_fast_visit_stmt`, `MIR_RVALUE_REF`), a local reborrow (`let p = view(*m)`, `let p = mut_view(*m)`, `let p = view(m.x)`, `let p = view(*h.v)`) stored `(*m)` directly in `p`'s capability slot without resolving through `m`'s active owner capabilities. Once intermediate `m` had no later syntactic use, `OwnCapFacts` treated `m` as dead and `capa_check` missed the live reborrow `p` into the originating owner.
- **Fix**:
  - In `compiler/own/cap.ax` (`cap_fast_visit_stmt`, `MIR_RVALUE_REF`, owner-access run `fctx.acc != 0`): when `stmt.rvalue.place` has projections with a non-raw dereference (`has_deref && !is_raw` via `capa_place_type`) and its base local has active capabilities (`cap_fast_any_active`), populate `dst`'s capability slots from all active capabilities of `base_s` via `capa_push_cap` (preserving `CAP_VK_RETURNED` from inner capabilities and applying the reborrow's `view_kind`), following `cap_fast_push_root`'s owner-resolution pattern so chained and loop reborrows keep slot width bounded.
- **Regression tests**:
  - Kept all 6 QA round-0 tests intact; all 3 previously failing F1 tests (`qa_reborrow_write_while_view.ax`, `qa_reborrow_move_while_view.ax`, `qa_reborrow_read_while_mut_view.ax`) and all 3 ADR-0061 boundary tests pass.
  - Added 3 additional UI tests in `tests/ui/cap_owner_access/`: `reborrow_chain_write.ax` (chained `m -> p -> q` write conflict), `reborrow_field_read_while_mut_view.ax` (mutable field reborrow `mut_view(m.x)` read conflict), and `reborrow_after_last_use_ok.ax` (positive write after reborrow last use).
- **Round 1 verification** (inside clean snapshot `build-snap-T514h/`, compiler `sha256=8364398bf6561d71622024484105aa1503925c83ae4841521ab741addf3d841f`, 11175936 bytes):
  - `python tools/build_axiomc.py --root build-snap-T514h --out build-snap-T514h/build --stage 3`: **FIXED-POINT (O1) OK** (`axiomc2_O1 == axiomc3_O1`), **STAGE0-GUARD OK** (6/6 byte-identical)
  - `axtest.py --no-cache -j 4 --filter cap_owner_access`: **38/38 PASS** (`FAIL 0`, `WEAK-NATIVE 0`)
  - `axtest.py --exclude-requires axiom0-internal -j 4 --filter ui/cap/ --filter run/cap/ --filter cap_return_view --filter selfhost/own/ --filter selfhost/cap/ --filter selfhost/own_mir_verify/ --filter perf/own_scaling`: **147/147 PASS** (`FAIL 0`, `WEAK-NATIVE 0`)
  - `axtest.py --exclude-requires axiom0-internal -j 4 --filter std/`: **777/777 PASS** (`FAIL 0`, `WEAK-NATIVE 0`)
  - `axtest.py -j 4 --smoke`: **56/56 PASS** (`FAIL 0`, `WEAK-NATIVE 0`)
  - `python build-snap-T514h/tools/archcheck.py`: **0 violations** (270 files scanned)
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: **HARNESS OK**
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514h`: **OK** (0 REFUSED)

STATUS: COMPLETE round=1
