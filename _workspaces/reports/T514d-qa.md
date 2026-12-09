# T514d QA — returned views (AXS-CAP-010), `fn(mut_view<T>)` verify, `AX_CAP_DMA_ACTIVE_CONFLICT`

## Round 0

Gate model: Opus. Snapshot `build-snap-T514d` (HEAD ef09f78d + the T514d change set; the five changed compiler files
are byte-identical to the main tree; `compiler/driver/pipeline.ax` differs only because T514a edits it in the main
tree, and the snapshot correctly uses the HEAD version).

### Change set
`taskctl.py changes T514d`: 26 stage lines, no `REFUSED`. All edits are under `paths:`.
`tests/selfhost/generated-files.txt` shows as modified in the snapshot. That is the harness manifest header
(ADR-0054 D2), not a task edit.

### Build
`python tools/build_axiomc.py --out build` inside the snapshot (seeded from cache `738f56c7…`):
`STAGE1 OK`, `SEED-A OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`,
`FIXED-POINT (O1) OK` with sha256 `769ecedb33840a73…` (B==C), `STAGE0-GUARD OK` on 6 smoke programs including
Xin chào thế giới, `BUILD-AXIOMC OK`. The log has 0 warnings (`build-snap-T514d-qa-build.log`).

### Acceptance criteria
1. `tests/ui/cap_return_view/` covers every AXS-CAP-010 row of the SPEC-11 matrix, each pinned to its code:
   - two roots: `sig_two_roots`;
   - no root: `sig_no_root`;
   - `mut_view` from a `view` root: `sig_mut_from_view_root`;
   - view of a local (`bad2`): `callee_view_of_local`;
   - caller conflict: `caller_conflict_read` and `caller_conflict_mut`;
   - outlives at the caller: `caller_outlives_owner`;
   - DMA read and write: `dma_read_while_active` and `dma_write_while_active`.

   All of them pass. PASS.
2. `tests/run/cap_return_view/` covers field and array accessors, the chained `o.inner().first()`, a generic
   `impl<T> Vec2<T>`, two modules, and an owner that observes a write through a returned `mut_view`. Each test checks
   exact `stdout:` and a non-zero `exit:` in interp, native and native-O1. PASS.
3. `fn_ptr_mut_view_param.ax` makes a direct call through a `fn(mut_view<u32>)` value and passes the value to
   another function. It passes in interp, native and native-O1 with `stdout: 15` and `exit: 15`. PASS.
4. Fixed point: see Build. PASS.
5. The report exists and its `## Files changed` matches `taskctl changes`. PASS.

### Test scope (inside the snapshot, `-j 2`)
`taskgate.py --task T514d …` printed nothing for 100 minutes, and the axtest child was then killed (exit 143,
`taskgate: axtest produced no JSON document`). The machine was shared with the T514a gate. I killed my own process
tree and ran the scope directly, as the gate request allows.

How the affected set was derived:
- the groups the coordinator named;
- every non-selfhost test that pins `AX_TYPE_STORED_VIEW_ESCAPE`, `AX_CAP_OUTLIVES_OWNER` or
  `AX_CAP_CONFLICT_MUT|READ`, or that declares a `-> view<` / `-> mut_view<` return. This picks up `ui/slice`,
  `ui/security_profiles`, `ui/unsafe`, `ui/concurrency`, `run/slice`, `run/parity`, `perf/own_scaling`,
  `conformance/{stress,p11,p13,p15}`, `ui/closure`, `ui/simd`, `std/tensor_matrix`, `run/refactor_engine` and
  `ui/assign_immutable_index`;
- `run/diag_code_names`, because `compiler/diag/code.ax` changed.

| Run | Command (inside the snapshot) | Result |
|---|---|---|
| Own and QA tests | `axtest --no-cache -j 2 cap_return_view std/freestanding_core/ui_dma` | TOTAL 43, 40 PASS, 3 FAIL: the 3 failures are QA probes of pre-existing gaps (Follow-ups) and are not kept. WEAK-NATIVE 0 |
| Affected, non-selfhost (202 ids) | `axtest --no-cache -j 2 --id-file ../build-snap-T514d-qa-ids-ns.txt --baseline …` | TOTAL 331 PASS 331 FAIL 0, BASELINE OK. WEAK-NATIVE 2 = `run/slice/coerce.ax` [native, native-O1]: pre-existing, not touched by this task |
| Selfhost groups `own`, `cap`, `own_mir_verify`, `verify`, `diag` (14 ids) | `axtest --no-cache -j 2 --id-file ../build-snap-T514d-qa-ids-sh.txt` | TOTAL 31 PASS 31 FAIL 0 |
| Smoke | `axtest -j 2 --smoke --seed 51404` | TOTAL 57 PASS 57 FAIL 0, BASELINE OK. Includes `run/str/hello.ax` (Xin chào), the ui compile-fail test `ui/typeck/type_return.ax`, and `diff/002-arithmetic.ax`. WEAK-NATIVE 3 (`fuzz/qa_seed_test`, `opt/qa_dce_run`): pre-existing, untouched |
| archcheck | `python tools/archcheck.py` | 270 files, 0 violations |

No id fails outside the baseline.

### Native-evidence check (4a)
Every touched run test checks an exact `stdout:` and a non-zero `exit:`. Spot-proof: in the snapshot only, I changed
the `stdout:` of `run/cap_return_view/qa_indexed_mut_view_loop.ax` from `… 8 ` to `… 9 ` and ran
`axtest --no-cache run/cap_return_view/qa_indexed`. The result was TOTAL 3 FAIL 3: interp, native and native-O1 all
show the byte diff `38` vs `39`. I then restored the file and confirmed it matches the original.

### Adversarial soundness tests (kept)
Each test was also run with a near-HEAD compiler (cache `axiomc2_O1_175786547db56cf1`, whose own/cap/verify sources
are identical to HEAD). At HEAD every one of these programs failed with the old blanket `AX_TYPE_STORED_VIEW_ESCAPE`
or with a missing diagnostic. With T514d:

| Test | Attack | Code |
|---|---|---|
| `qa_callee_generic_identity_local` | view of a local laundered through generic `id<T>` | `AX_CAP_OUTLIVES_OWNER` (OK) |
| `qa_callee_option_of_local` | `Option.Some(view(local))` returned | `AX_CAP_OUTLIVES_OWNER` (OK) |
| `qa_callee_root_copy_local` | view of a by-value copy of `self.n` | `AX_CAP_OUTLIVES_OWNER` (OK) |
| `qa_closure_view_of_local` | closure returns a view of its own local | `AX_CAP_OUTLIVES_OWNER` (OK) |
| `qa_caller_generic_identity_conflict` | `id(view(a))` alive, then `mut_view(a)` | `AX_CAP_CONFLICT_MUT` (OK) |
| `qa_caller_two_mut_returns` | two live `b.first()` `mut_view`s | `AX_CAP_CONFLICT_MUT` (OK) |
| `qa_caller_mut_return_while_view_live` | returned `mut_view` taken while `view(b)` is still used | `AX_CAP_CONFLICT_MUT` (OK) |
| `qa_caller_read_owner_while_mut_return` | `view(b)` while a copy of a returned `mut_view` is used | `AX_CAP_CONFLICT_READ` (OK) |
| `qa_caller_stored_in_struct_conflict` | returned `mut_view` stored in a struct field, then `view(b)` | `AX_CAP_CONFLICT_READ` (OK) |
| `qa_caller_loop_carried_mut` | returned `mut_view` carried across loop iterations | `AX_CAP_CONFLICT_MUT` (OK) |
| `qa_caller_drop_owner` | `drop(b)` while a returned view is used | `AX_CAP_OUTLIVES_OWNER` (OK) |
| `qa_caller_move_assign_owner` | `let c = b` while a returned `mut_view` is used | `AX_CAP_OUTLIVES_OWNER` (OK) |
| `qa_caller_fnptr_outlives` | outlives through a `fn(view<Buf>) -> view<u32>` value | `AX_CAP_OUTLIVES_OWNER` (OK) |
| `qa_caller_mut_dead_then_view_ok` | positive: returned `mut_view` is dead before `view(b)` | no diagnostic (OK) |
| `run/…/qa_indexed_mut_view_loop` | returned `mut_view` chosen by an index parameter and written in a loop; owner then read through a returned `view` | interp, native, native-O1: `stdout` + `exit 20` |

### Findings
None caused by the task. The three probes that failed (below) fail the same way at HEAD. Each comes from a gap in the
spec or in the existing checker, not from a regression.

### Spec and diagnostics check
- `AX_CAP_DMA_ACTIVE_CONFLICT` = 324 is in `compiler/diag/code.ax` with a name and a default message. It matches
  `spec/diagnostics.md:637`. DMA matching is by canonical path `std.core.dma.{DmaBuffer,DmaTransfer}`, as ADR-0058 D5
  requires. Any other move stays `AX_MOVE_USE_AFTER_MOVE` (own test `dma_other_move_stays_use_after_move`).
- The signature rule in `session.ax` follows AXS-CAP-010: `self` receiver first, otherwise exactly one view-containing
  parameter, and a `mut_view` return needs a `mut_view` root. Duplicate reports on impl methods are removed.
- The verifier now compares `TY_FN` types structurally: same safety, ABI and features, and recursively compatible
  parameter and result types. `fn(view)` and `fn(mut_view)` stay distinct because the view kinds differ.
- No `BOOTSTRAP-SHORTCUT`; no `bootstrap/axiom0` changes; no edits to shared files.

### Missing `--explain` entry for code 324: acceptable as a follow-up
The explain registry is curated: 39 entries out of 324 codes. Many codes have no entry, and an entry is not part of
the Acceptance list. The code does have its name and default message. Adding an entry would require editing three
probe pins outside `paths:` (`tests/run/diag_ux2/diag_ux2_probe.ax.in:472`, `tests/run/diag_ux2/qa_t497_probe.ax.in`,
`tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in`). The implementer correctly declined to
edit them. Not a FAIL. The architect should file a small task that owns the explain registry and those three pins.

### Notes (not FAILs)
- `own_fn_returned_view_root` returns parameter 1 for any fn type with more than one view parameter whose first
  parameter is a direct view, on the assumption that it is a receiver. This holds for named fns, because the
  definition-site check already rejected the other shapes. It is wrong for generic instances; see Follow-up 1.
- After `xfer.wait_complete()`, a use of the old `DmaBuffer` binding is still reported as
  `AX_CAP_DMA_ACTIVE_CONFLICT`, although the transfer is over. The diagnostic is still an error, so this is only a
  wording issue.
- `cap_local_used_from` runs a CFG walk for every conflict candidate that carries `CAP_VK_RETURNED`. This could cost
  time on large bodies. `perf/own_scaling` passed.

### Follow-ups (architect)
1. **Spec gap: a generic fn instantiated with views escapes AXS-CAP-010.** The repro is accepted at HEAD and with
   T514d, and it dangles at run time:
   ```
   fn pick<T>(a: T, b: T) -> T { b }
   fn main() -> i32 {
       let x = 1u32
       let mut keep: view<u32> = view(x)
       { let y = 2u32
         keep = pick(view(x), view(y)) }   // expected AX_CAP_OUTLIVES_OWNER, nothing reported
       return *keep as i32
   }
   ```
   The generic definition has no view in its signature, so the root rule never applies. At the caller, the instance
   type `(view<u32>, view<u32>) -> view<u32>` gets root = parameter 1 by the receiver heuristic. Needed: an ADR rule
   (for example, apply the root rule to the instance signature, or treat every view argument as a root) and a task.
2. **Pre-existing gap: closures that return views are not tracked at the caller.** The repro is accepted at HEAD and
   with T514d:
   ```
   let f = |b: mut_view<u32>| -> mut_view<u32> { b }
   let mut x = 1u32
   let m = f(mut_view(x))
   let r = view(x)        // expected AX_CAP_CONFLICT_READ
   *m = 2u32
   ```
   AXS-CAP-010 does not mention closures. Closure calls are not `TY_FN`, so no root gets marked.
3. **Pre-existing gap: a direct read or write of the owner while a `mut_view` is live is not checked.** This happens
   for a plain `let m = mut_view(a); a = 9u32; *m = 7u32` at HEAD too, so it is not specific to returned views.
   Only `&`/`&mut` (`MIR_RVALUE_REF`) are checked against the active capabilities. This conflicts with AXS-CAP-002/003
   (exclusive `mut_view`). Needs a task in the capability checker.
4. Explain entry for `AX_CAP_DMA_ACTIVE_CONFLICT` plus the three probe pins (39 to 40); see above.
5. `taskgate.py` ran for 100 minutes with no output and was killed with exit 143 under shared load. Consider streaming
   progress or a per-phase timeout. This is a tooling issue, not a task finding.

## Files changed
- tests/ui/cap_return_view/qa_callee_generic_identity_local.ax
- tests/ui/cap_return_view/qa_callee_option_of_local.ax
- tests/ui/cap_return_view/qa_callee_root_copy_local.ax
- tests/ui/cap_return_view/qa_closure_view_of_local.ax
- tests/ui/cap_return_view/qa_caller_generic_identity_conflict.ax
- tests/ui/cap_return_view/qa_caller_two_mut_returns.ax
- tests/ui/cap_return_view/qa_caller_mut_return_while_view_live.ax
- tests/ui/cap_return_view/qa_caller_read_owner_while_mut_return.ax
- tests/ui/cap_return_view/qa_caller_stored_in_struct_conflict.ax
- tests/ui/cap_return_view/qa_caller_loop_carried_mut.ax
- tests/ui/cap_return_view/qa_caller_drop_owner.ax
- tests/ui/cap_return_view/qa_caller_move_assign_owner.ax
- tests/ui/cap_return_view/qa_caller_fnptr_outlives.ax
- tests/ui/cap_return_view/qa_caller_mut_dead_then_view_ok.ax
- tests/run/cap_return_view/qa_indexed_mut_view_loop.ax

VERDICT: PASS round=0
