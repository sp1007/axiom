# T514h QA — Round 0

## Round 0

### Summary
- `taskctl.py changes T514h` (before QA tests): **OK** (exit 0; 27 files staged, 0 REFUSED).
- `harness_check.py`: **HARNESS OK** (exit 0).
- `python tools/build_axiomc.py --root build-snap-T514h --out build-snap-T514h/build --stage 3`: **FIXED-POINT (O1) OK** (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == 81d486bb7dc871360e89232df2fa847f26b9018377f09780bd3c8f4fec261289`, 11171328 bytes).
- `taskgate.py` in `build-snap-T514h/` (before QA tests): **PASS** (`TOTAL 318 PASS 318 FAIL 0 SKIP 0 XFAIL 0`, exit 0; `WEAK-NATIVE: 0` in own/changed tests; `archcheck: 270 files scanned, 0 violations`; `BASELINE OK`; `Cache: CACHED 44, miss 141, uncacheable 34, stored 141, mismatch none`).
- Native-evidence spot-proof (`tests/run/cap_owner_access/interleaved_owner_access.ax` mutated `// exit: 133` -> `// exit: 134` in snapshot only, run with `--no-cache`): **PROVEN** (`TOTAL 3 PASS 0 FAIL 3` across `[interp]`, `[native]`, `[native-O1]`, each reporting `exit code 133, expected 134`; restored immediately).
- Adversarial audit (AXS-CAP-011 / ADR-0059 D3 / ADR-0061):
  - All ADR-0061 two-phase call-argument boundaries passed (`qa_two_phase_view_in_arg.ax`, `qa_two_phase_ret_then_read.ax`, `qa_named_direct_call_arg.ax`, plus compound-assign in arg, block-returned named local, index local read, switch read, and move into closure environment).
  - **1 FAIL finding (F1)**: direct local reborrows (`let p = view(*m)`, `let p = mut_view(*m)`, `let p = view(m.x)`) silently bypass `own_cap_check_access` (READ, WRITE, and MOVE checks) once the intermediate view `m` has no later syntactic use.

### Taskgate summary (`build-snap-T514h`)
Command:
```
python tools/taskgate.py --task T514h --compiler build/axiomc2.exe --build-dir build --cache-dir build/.axtest-cache --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514h.json
```
- Planned: 227 ids (own 25, affected 191, smoke 36; deduplicated), 13 under `selfhost/`
- Smoke: `seed=1433555205`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 33 group picks
- Cache: `CACHED 44, miss 141, uncacheable 34, stored 141, dep_source exact, verification sample seed=1076258733 n=20 of 52 hits, mismatch none`
- WEAK-NATIVE: `30 in the run; 0 in the task's own/changed tests`
- Baseline: `BASELINE OK`, `Failing ids: none`
- archcheck: `clean (exit 0) archcheck: 270 files scanned, 0 violations`
- axtest: `TOTAL 318 PASS 318 FAIL 0 SKIP 0 XFAIL 0` (exit 0)

### Findings

#### F1 (FAIL) — Local reborrows (`view(*m)` / `mut_view(*m)` / `view(m.x)`) bypass AXS-CAP-011 / AXS-CAP-004 owner access checks when intermediate view `m` has no later use
- **Location**: `compiler/own/cap.ax:1722-1734` (`cap_fast_visit_stmt`, `MIR_RVALUE_REF`) and `compiler/own/cap.ax:2638-2663` (`capa_check`).
- **Expected**: When `m = mut_view(a)` (or `mut_view(s)`) is reborrowed into `p = view(*m)` / `mut_view(*m)` / `view(m.x)` and `p` is still live, direct owner accesses to `a` / `s` must conflict:
  1. Write `a = 9u32` while `p = view(*m)` is live → `AX_CAP_CONFLICT_MUT` (`tests/ui/cap_owner_access/qa_reborrow_write_while_view.ax`).
  2. Move `consume(s)` while `p = view(m.x)` is live → `AX_CAP_OUTLIVES_OWNER` (`tests/ui/cap_owner_access/qa_reborrow_move_while_view.ax`).
  3. Read `let y = a` while `p = mut_view(*m)` is live → `AX_CAP_CONFLICT_READ` (`tests/ui/cap_owner_access/qa_reborrow_read_while_mut_view.ax`).
- **Actual**: All three compile with exit code 0 (0 errors, 0 warnings).
- **Root cause**:
  1. In `cap_fast_visit_stmt` (`MIR_RVALUE_REF`, lines 1722-1734), `p = &(*m)` stores `(*dst_cap).place = (*m)` (base local `m`), without resolving the `MIR_PROJ_DEREF` chain back to `m`'s originating owner place (unlike `cap_fast_push_root` at lines 2067-2085, which already follows `MIR_PROJ_DEREF` chains for call roots).
  2. In `capa_check` (lines 2638-2663), the loop only checks active slots with `(*ci).place.local.v == target_l` (so it only inspects `m`, not `p`), and then checks `own_cap_live_at` / `capa_live_after` on `holder_v` (`m`). Because `m` has no syntactic use after `let p = view(*m)`, `OwnCapFacts` reports `m` as dead even though `p` (reborrowed from `*m`) is live and dereferenced after the conflicting write/move/read.
- **Repro**:
  - `build-snap-T514h/build/axiomc2.exe check tests/ui/cap_owner_access/qa_reborrow_write_while_view.ax` → exit 0 (expected `AX_CAP_CONFLICT_MUT`).
  - `build-snap-T514h/build/axiomc2.exe check tests/ui/cap_owner_access/qa_reborrow_move_while_view.ax` → exit 0 (expected `AX_CAP_OUTLIVES_OWNER`).
  - `build-snap-T514h/build/axiomc2.exe check tests/ui/cap_owner_access/qa_reborrow_read_while_mut_view.ax` → exit 0 (expected `AX_CAP_CONFLICT_READ`).

## Files changed
- tests/ui/cap_owner_access/qa_named_direct_call_arg.ax
- tests/ui/cap_owner_access/qa_r1_reborrow_returned_two_phase.ax
- tests/ui/cap_owner_access/qa_r1_reborrow_returned_view_write.ax
- tests/ui/cap_owner_access/qa_r1_reborrow_struct_holder.ax
- tests/ui/cap_owner_access/qa_reborrow_move_while_view.ax
- tests/ui/cap_owner_access/qa_reborrow_read_while_mut_view.ax
- tests/ui/cap_owner_access/qa_reborrow_write_while_view.ax
- tests/ui/cap_owner_access/qa_two_phase_ret_then_read.ax
- tests/ui/cap_owner_access/qa_two_phase_view_in_arg.ax

## Snapshot re-test with QA tests
Refreshed `build-snap-T514h` (`taskctl.py snapshot T514h`, 35 changed files, bundles regenerated) and ran:
```
python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --filter cap_owner_access
```
Result: `TOTAL 35 PASS 32 FAIL 3 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- The 3 ADR-0061 QA boundary tests (`qa_two_phase_view_in_arg.ax`, `qa_two_phase_ret_then_read.ax`, `qa_named_direct_call_arg.ax`) PASS.
- The 3 F1 reborrow regression tests (`qa_reborrow_write_while_view.ax`, `qa_reborrow_move_while_view.ax`, `qa_reborrow_read_while_mut_view.ax`) FAIL with missing expected diagnostics.

VERDICT: FAIL round=0

## Round 1

### Summary
- `taskctl.py changes T514h`: **OK** (exit 0; 0 REFUSED; 36 files before Round 1 QA tests, 39 files after adding 3 Round 1 QA tests).
- `harness_check.py`: **HARNESS OK** (exit 0).
- Snapshot stage-3 compiler in `build-snap-T514h/build/`: verified all compiler sources are older than `axiomc2.exe` and `sha256(axiomc2.exe) == sha256(axiomc3.exe) == sha256(axiomc2_O1.exe) == sha256(axiomc3_O1.exe) == 8364398bf6561d71622024484105aa1503925c83ae4841521ab741addf3d841f` (11,175,936 bytes).
- `taskgate.py` in `build-snap-T514h/`: **PASS** (`TOTAL 324 PASS 324 FAIL 0 SKIP 0 XFAIL 0`, exit 0; `WEAK-NATIVE: 0` in own/changed tests; `archcheck: 270 files scanned, 0 violations`; `BASELINE OK`; `Failing ids: none`).
- Native-evidence spot-proof (`tests/run/cap_owner_access/returned_and_closure_ranges.ax` mutated `// exit: 47` -> `// exit: 48` in snapshot only, run with `--no-cache`): **PROVEN** (`TOTAL 3 PASS 0 FAIL 3` across `[interp]`, `[native]`, `[native-O1]`, each reporting `exit code 47, expected 48`; restored immediately).
- **Round 0 F1 verification**: FIXED cleanly in `compiler/own/cap.ax:1728-1768` (`cap_fast_visit_stmt`, `MIR_RVALUE_REF`, owner-access run). When a non-raw deref reborrow is created from a local with active capabilities, `dst` inherits the originating owner places via `capa_push_cap` (staged through `fctx.scratch` so self-reborrows in loops are safe), preserving `CAP_VK_RETURNED` and applying the reborrow's `view_kind`.
  - All 3 Round 0 F1 regression tests (`qa_reborrow_write_while_view.ax`, `qa_reborrow_move_while_view.ax`, `qa_reborrow_read_while_mut_view.ax`) and all 3 engineer Round 1 tests (`reborrow_chain_write.ax`, `reborrow_field_read_while_mut_view.ax`, `reborrow_after_last_use_ok.ax`) PASS.
  - 12/12 adversarial Round 1 probes passed (reborrow from returned view write/read/two-phase boundary, struct holder `*h.v`, intermediate `m` reassigned to `b`, disjoint field reborrow positive, whole-struct field reborrow other-field negative, `view(*m)` downgrade with dead vs live `m`, chained `m -> p -> q` field move, loop self-reborrow `m = mut_view(*m)`, and non-returned two-phase reborrow `bump(mut_view(*m), a)`).
  - Added 3 permanent QA regression tests under `tests/ui/cap_owner_access/` (listed in `## Files changed` above): `qa_r1_reborrow_returned_view_write.ax`, `qa_r1_reborrow_returned_two_phase.ax`, `qa_r1_reborrow_struct_holder.ax`.

### Taskgate summary (`build-snap-T514h`, Round 1)
Command:
```
python tools/taskgate.py --task T514h --compiler build/axiomc2.exe --build-dir build --cache-dir ../_workspaces/artifacts/axtest-cache --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514h-r1.json
```
- Planned: 235 ids (own 34, affected 200, smoke 35; deduplicated), 13 under `selfhost/`
- Smoke: `seed=3970535767`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 32 group picks
- Cache: `CACHED 0, miss 199, uncacheable 36, stored 199, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
- WEAK-NATIVE: `30 in the run; 0 in the task's own/changed tests`
- Baseline: `BASELINE OK`, `Failing ids: none`
- archcheck: `clean (exit 0) archcheck: 270 files scanned, 0 violations`
- smoke-check (`tests/smoke.list`): `OK; est. worst-case draw 30 s`
- axtest: `TOTAL 324 PASS 324 FAIL 0 SKIP 0 XFAIL 0` (exit 0)

### Snapshot re-test with Round 1 QA tests
Refreshed `build-snap-T514h` (`python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T514h`: HEAD `7793ff3` + 41 changed files, 47 bundle generators / 163 files regenerated cleanly) and ran:
```
python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --filter cap_owner_access
```
Result: `TOTAL 41 PASS 41 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).

### Findings
None.

VERDICT: PASS round=1
