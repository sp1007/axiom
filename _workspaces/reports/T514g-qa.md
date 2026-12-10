# T514g QA — closures returning views keep argument and captured owners borrowed at the call site

## Round 0

### Setup
- `taskctl.py changes T514g`: 16 files staged, no `REFUSED`. I re-ran it after adding the QA tests: 25 files, no `REFUSED`.
- Snapshot `build-snap-T514g` is HEAD `b69bb06a` plus the change set. The three compiler files are byte-identical to
  the main tree (`cmp`). `taskctl snapshot T514g` after the QA tests: bundles regenerated (47 generators, 163 files),
  no BUNDLES FAILED.
- Build, inside the snapshot: `python tools/build_axiomc.py --root . --out build`.
  - Seeded from the cache entry `axiomc2_O1_4695defb2bf59207` (the HEAD base compiler).
  - `FIXED-POINT (O1) OK` (seeded B==C, sha256 `126a8a62…`).
  - `STAGE0-GUARD OK` on 6 smoke programs, Xin chào thế giới included.
  - `BUILD-AXIOMC OK`.
  - The sha differs from the implementer's `bdff74c2…` because the implementer built on `3737aad`; this snapshot
    includes T473d. Log: `build-snap-T514g-qa-build.log`.
- Base comparator: the HEAD compiler without T514g, `_workspaces/artifacts/compiler-cache/axiomc2_O1_4695defb2bf59207.exe`.
  I copied it to the scratchpad and ran it with the same snapshot std/tests.

### Gate run (taskgate)
`python tools/taskgate.py --task T514g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514g.json`.
I ran it inside the snapshot, after adding the QA tests. Log: `build-snap-T514g-qa-taskgate.log`.

| part | ids | results | PASS | FAIL |
|---|---|---|---|---|
| own | 21 | 23 | 21 | 2 |
| affected | 172 | 227 | 225 | 2 |
| smoke (seed 3108714124, 36 ids, one per group + hello/ui/diff) | 36 | 59 | 59 | 0 |
| **total (dedup)** | 207 | 285 | 283 | 2 |

**Affected-set derivation.** These are the `tools/affected_map.txt` rows for `compiler/own` and
`compiler/own_mir_verify`. They cover:
- `ui/cap*` (including `cap_return_view`, `cap_return_view_generic` and `cap_return_view_closure`);
- `run/cap*`, `ui/closure`, `ui/own`, `run/own`;
- `verify/**` (including `verify/own`) and the `conformance` ids;
- the selfhost groups `own`, `cap`, `own_mir_verify` (`bundles_current` + `qa_own_init`, `qa_own_cap`,
  `qa_own_mir_diff_interp`, `qa_own_mir_diff_native`), `verify`, `backend`, `driver`, `interp`, `interp_opt`,
  `obj_link_driver` and `opt` bundles.

13 heavy selfhost ids were DEFERRED to the periodic full run, as listed in JSON `affected.deferred`. UNMATCHED: none.
`CACHE-MISMATCH`: none (`CACHED 0`).

**Gaps and extra runs:**
- `tests/run/closure` is not in the affected map, although the task's acceptance names it. I ran it separately:
  `axtest --filter run/closure/ -j 2 --no-cache` gave **TOTAL 27 PASS 27**. Its WEAK-NATIVE 18 are all pre-existing
  tests that this task does not touch.
- archcheck: 270 files, 0 violations.
- WEAK-NATIVE among the task's own/changed tests: 0.

**Failing ids**, both outside the baseline: `ui/cap_return_view_closure/qagate_nested_mut_capture_conflict_read.ax` and
`ui/cap_return_view_closure/qagate_nested_mut_capture_conflict_mut.ax`. These are QA adversarial tests. The task
caused the failure: the base compiler gives the expected diagnostic (see F1).

All of the implementer's 11 ui tests and the run test pass. Every pre-existing test in `ui/cap_return_view_generic`,
`run/cap_return_view_generic`, `ui/closure`, `ui/cap`, `run/cap` and `verify/own` passes.

### Native evidence (4a)
- `run/cap_return_view_closure/closure_views_into_fields.ax` has an exact `stdout:` and `exit: 38`, and runs in
  interp, native and native-O1.
- Mutation, done in the snapshot only: `exit: 38` → `exit: 39`. All 3 modes FAIL ("exit code 38, expected 39"). After
  restoring, the file is byte-identical to the main tree (`cmp`), and the re-run gives PASS 3/3.

### Adversarial tests (step 5)
I wrote them first in the scratchpad. Each was run with both the snapshot compiler (T514g) and the base compiler.

| Probe | T514g | Base | Kept as |
|---|---|---|---|
| Closure stored, loop runs, called later; result outlives the captured `s` | OUTLIVES ✔ | accepted ✘ | `qagate_stored_closure_called_later_outlives` |
| Closure capturing `x` by mut_view returns `mut_view(x)`; `view(x)` while result live | CONFLICT_READ ✔ | ✔ | `qagate_mut_capture_result_conflict_read` |
| Closure in an array, `(fs[0])()` | OUTLIVES ✔ | accepted ✘ | `qagate_array_of_closures_outlives` |
| Recursion: generic `rec<F: Fn>` recurses, then calls the closure (T514f generic roots + A1) | OUTLIVES ✔ | accepted ✘ | `qagate_recursive_generic_closure_outlives` |
| Closure captures a `view` *value* by copy and returns it | OUTLIVES ✔ | accepted ✘ | `qagate_copy_captured_view_outlives` |
| Env-view closure returning a param-derived view; all owners outlive it (positive) | accepted ✔ | false OUTLIVES at the definition | `qagate_env_view_param_result_ok` |
| Nested closures sharing a by-view capture + `view(s.y)` (positive) | accepted ✔ | accepted | `qagate_nested_view_capture_ok` |
| **Nested `g` re-captures the outer's mut_view `x`; `view(x)` while `g` is still to be called** | **accepted ✘** | CONFLICT_READ ✔ | `qagate_nested_mut_capture_conflict_read` (**F1**) |
| **Same, with a second `mut_view(x)`** | **accepted ✘** | CONFLICT_MUT ✔ | `qagate_nested_mut_capture_conflict_mut` (**F1**) |
| Owner moved (`consume(s)`) while the closure result / the closure is live | accepted | accepted | not kept: pre-existing, same as a plain `let r = view(s.x); consume(s); *r` (Follow-up 3) |
| Closure in a `Vec` (`vec_push` + `vec_pop`) | accepted | accepted | not kept: pre-existing, identical for `Vec<view<u32>>` (Follow-up 4) |
| Closure returned from a fn (`-> fn() -> view<u32>`) | rejected (`AX_CONC_ESCAPING_VIEW` + `AX_TYPE_MISMATCH`) | same | not kept: a capturing closure cannot be returned, so there is no escape path |
| Generic `apply2(f, a, b)` with two view params | `AX_TYPE_STORED_VIEW_ESCAPE` at the generic definition (single-root rule for named fns) | same | not kept: correct per AXS-CAP-010 |

### Findings

**F1 — soundness regression: `cap_ref_is_reborrow` drops the exclusive borrow of a nested by-`mut_view` re-capture.**
- Where: `compiler/own/cap.ax` `cap_fast_visit_stmt`, the new `cap_ref_is_reborrow` branch, and
  `compiler/own/init.ax` `rv_ref_prov`.
- Repro: `tests/ui/cap_return_view_closure/qagate_nested_mut_capture_conflict_read.ax`:
  ```
  let mut x = 1u32
  let mut outer = || -> u32 {
      x = x + 1u32
      let mut g = || { x = x + 10u32 }
      let r = view(x) //~ ERROR AX_CAP_CONFLICT_READ
      g()
      *r
  }
  ```
- Expected: `AX_CAP_CONFLICT_READ`. The base compiler reports it, and so does the top-level form in `tests/ui/closure`.
- Actual: accepted (`"diagnostics":[]`). The `mut_view(x)` variant (`..._conflict_mut.ax`) is accepted the same way.
- Cause: the MIR builder lowers `g`'s capture as `_d = &mut _v`, where `_v` is the outer closure's mut_view capture
  parameter. The workaround turns this statement into a *copy* of `_v`'s capabilities. `_d` and the later
  `view(*_v)` then hold the same root capability, so the checker sees no conflict. Previously `_d` was a mut borrow
  of `_v`, and the read through `_v` conflicted with it.
- Effect: two live aliases of `x` (one exclusive), accepted. This is exactly the kind of hole the task is meant to
  close.

**Verdict on the workaround.**
- For *shared* re-captures, the reborrow reading is sound. The equal-type test `typeof _d == typeof _v` only fires
  for a capture parameter re-captured by an inner closure: `ClosureCapture.ty` is `view<T>` of the symbol type, and
  the interner never collapses `view<view<T>>`. So it cannot misfire on a user `view(v)`.
- For `MIR_BORROW_MUT`, it must not be a plain copy. The fix: model it as a fresh exclusive reborrow of `*_v` that
  conflicts with other uses through `_v` while `_d` is live, like `&mut (*_v)`. A simpler alternative: apply the
  copy only when `borrow_kind == MIR_BORROW_SHARED`, and keep the base path for `MIR_BORROW_MUT`. The implementer
  must then check that `qa_nested_closure_outlives` and the outer-body false positive still behave.
- The real fix belongs in `compiler/mir`, and it should be a follow-up regardless (Follow-up 1): the quirk is a
  runtime bug as well, not only a typing quirk.

### Notes (not findings)
- Conservatism: an env-view closure roots its captured owners even when the result derives only from a parameter,
  and `(h.f)()` / `(fs[0])()` root the whole holder. Both are documented and only add borrows. The array case is
  covered by the projected-callee path.
- `session.ax`: the closure exemption is a guard only, with no verdict change (closure items have no HIR return
  type). This is consistent with ADR-0059 D2.
- The closure-symbol range `[0x40000000, 0x50000000)` is hard-coded in two files (`init.ax` `rv_sym_is_closure`,
  `session.ax`). It would be better as a shared constant from typeck. Style note.

### Follow-ups (for the architect)
1. **Pre-existing runtime miscompile of nested closure captures (`compiler/mir/builder.ax` ~line 16000).**
   - Cause: a by-view/mut_view capture whose source is the enclosing closure's capture parameter is emitted as
     `_d = &_v`, with `_d` typed `view<T>`. So `_d` points at the *slot holding the pointer*, not at the data.
   - Repros (scratchpad; base and T514g compilers both wrong, interp and native):
     - `struct S{x,y}; let s = S{x:3,y:40}; let outer = || -> u32 { let inner = || -> u32 { s.x + s.y }; inner() }; return outer()`.
       Expected exit 43. Got: native 0, interp 64, base native 160 — garbage, and it differs between builds.
     - `let mut x = 1u32; let mut outer = || -> u32 { x = x + 1u32; let mut g = || { x = x + 10u32 }; g(); x }; return outer()`.
       Expected 12. Got 0 in both modes.
   - Fix: emit `&(*_v)` (or copy `_v`). The `cap_ref_is_reborrow` / `rv_ref_prov` special cases can then be removed.
     This needs a P0/P1 fix task owned by axiom-semantics under `compiler/mir`.
   - Also suspicious: `let mut outer = || { let mut g = || { x = x + 10u32 }; g() }; outer(); return x` gives 1. The
     outer closure seems to capture `x` by copy when only a nested closure mutates it (typeck
     `scan_expr_captures`). Please confirm whether this is intended.
2. F1 must be fixed in T514g round 1 (see the verdict on the workaround).
3. Pre-existing: moving an owner while a view of it is live is accepted (`let r = view(s.x); let n = consume(s); *r`),
   and the same holds through closures. This is either in T514h's scope (owner access while a capability is live,
   AXS-CAP-011) or needs its own task.
4. Pre-existing: views pushed into a `Vec` through `vec_push(mut_view(v), view(s.x))` and popped later escape their
   owner, both plain and as closures. Containers filled through a `mut_view` parameter do not carry capabilities.
   This needs an ADR or task (stored views through `mut_view` params).
5. The `tools/affected_map.txt` row for `compiler/own` lacks `tests/run/closure`, although `ui/closure` is mapped.
   The row should be added.

### Files changed in round 0 (superseded by the final list below)
- tests/ui/cap_return_view_closure/qagate_stored_closure_called_later_outlives.ax
- tests/ui/cap_return_view_closure/qagate_mut_capture_result_conflict_read.ax
- tests/ui/cap_return_view_closure/qagate_array_of_closures_outlives.ax
- tests/ui/cap_return_view_closure/qagate_recursive_generic_closure_outlives.ax
- tests/ui/cap_return_view_closure/qagate_copy_captured_view_outlives.ax
- tests/ui/cap_return_view_closure/qagate_nested_mut_capture_conflict_read.ax
- tests/ui/cap_return_view_closure/qagate_nested_mut_capture_conflict_mut.ax
- tests/ui/cap_return_view_closure/qagate_nested_view_capture_ok.ax
- tests/ui/cap_return_view_closure/qagate_env_view_param_result_ok.ax

VERDICT: FAIL round=0

## Round 1

### Setup
- I re-read the implementer's "## Fix round 1" and the `compiler/own/cap.ax` diff.
  - Shared re-capture (`cap_ref_is_reborrow`, now `borrow_kind != MUT`) still copies `_v`'s capabilities.
  - The new `cap_ref_is_mut_recapture` gives `_d` one `MIR_VIEW_MUT` capability on the place `(*_v)`, through a
    per-run `[Deref]` projection (`FastCapCtx.deref_proj`).
  - `cap_fast_run` has a single exit. `deref_proj` is freed together with `all_caps` / `scratch`, so no capability
    referencing it outlives the run.
- The three compiler files in `build-snap-T514g` are byte-identical to the main tree. Snapshot: HEAD `b69bb06` + 33
  changed files after my round-1 tests; bundles regenerated (47 generators, 163 files), no BUNDLES FAILED.
- Build inside the snapshot: `python tools/build_axiomc.py --root . --out build`.
  - `FIXED-POINT (O1) OK` (seeded B==C, sha256 `54471de3…`, the same as the implementer's).
  - `STAGE0-GUARD OK` (incl. Xin chào thế giới), `BUILD-AXIOMC OK`.
  - Log: `build-snap-T514g-qa-build-r1.log`.

### Round 0 finding
- **F1 fixed.** `qagate_nested_mut_capture_conflict_read` (`AX_CAP_CONFLICT_READ`) and
  `qagate_nested_mut_capture_conflict_mut` (`AX_CAP_CONFLICT_MUT`) pass unchanged.
- The implementer's new regression test `nested_mut_recapture_returned_ok` passes (no false `AX_CAP_OUTLIVES_OWNER`).

### Gate run (taskgate)
Command: `python tools/taskgate.py --task T514g --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514g-r1.json`, run inside the snapshot.
Log: `build-snap-T514g-qa-taskgate-r1.log`.

| part | ids | results | PASS | FAIL |
|---|---|---|---|---|
| own (task tests + all `qagate_*`, incl. round 1) | 28 | 30 | 30 | 0 |
| affected | 179 | 234 | 234 | 0 |
| smoke (seed 3302939096, one per group + hello/ui/diff) | 36 | 59 | 59 | 0 |
| **total (dedup)** | 214 | 292 | 292 | 0 |

- **Affected-set derivation.** Same rule as round 0: the `tools/affected_map.txt` rows for `compiler/own` and
  `compiler/own_mir_verify`. They cover:
  - `ui/cap*` and `run/cap*` (including all `cap_return_view*`), `ui/closure`, `ui/own`, `run/own`, `verify/**`
    (including `verify/own`), and the conformance ids;
  - the selfhost groups `own`, `cap`, `own_mir_verify` (`bundles_current` + `qa_own_init` / `qa_own_cap` /
    `qa_own_mir_diff_interp` / `qa_own_mir_diff_native`) and the `bundles_current` of the dependent groups.
- 13 heavy selfhost ids were DEFERRED to the periodic full run. UNMATCHED: none. CACHE-MISMATCH: none.
- Results: BASELINE OK, failing ids none, archcheck clean (270 files, 0 violations). WEAK-NATIVE: 0 in the task's
  own/changed tests; the 15 in the run are pre-existing.
- `tests/run/closure`, which is not in the affected map, I ran separately: `axtest --filter run/closure/ -j 2
  --no-cache` gave **TOTAL 27 PASS 27**. Its WEAK-NATIVE 18 are pre-existing and untouched.

### Native evidence (4a)
- `run/cap_return_view_closure/closure_views_into_fields.ax` is unchanged since round 0: exact `stdout:` and
  `exit: 38`.
- Mutation in the snapshot, `exit: 38` → `39`, with the round-1 compiler: interp, native and native-O1 all FAIL
  ("exit code 38, expected 39").
- After restoring, the file is byte-identical to the main tree (`cmp`) and passes 3/3.

### Escape attempts against the mutable-re-capture rule
I ran each probe with both the round-1 compiler and the base HEAD compiler (`axiomc2_O1_4695defb2bf59207`).

| Probe | Round 1 | Base | Kept as |
|---|---|---|---|
| 3-level nesting, each level re-captures `x` mutably; `view(x)` in the middle body while `inner` is live | CONFLICT_READ ✔ | ✔ | `qagate_r1_deep_nest_middle_conflict_read` |
| 3-level nesting; second `mut_view(x)` in the outer body while `middle` (re-captures mutably) is live | CONFLICT_MUT ✔ | ✔ | `qagate_r1_deep_nest_outer_conflict_mut` |
| Mut re-capture of `s` (inner writes `s.x`), then `view(s.y)` of the disjoint field while inner is live | CONFLICT_READ ✔ (captures are per variable; the top-level analog gives the same) | ✔ | `qagate_r1_mut_recapture_disjoint_field_conflict_read` |
| Outer returns its nested closure's `mut_view(s.x)`; the caller reads `s` while the result is live | CONFLICT_READ ✔ | ✔ | `qagate_r1_returned_mut_then_caller_read` |
| Inside a closure: nested closure's returned `mut_view(x)` and a direct `mut_view(x)` both live | CONFLICT_MUT ✔ | ✔ | `qagate_r1_two_live_mut_results_conflict_mut` |
| Outer returns a nested mut re-capture's `mut_view` into `s`; the result outlives `s` | OUTLIVES ✔ | accepted ✘ | `qagate_r1_returned_mut_outlives` |
| Re-capture inside a `while` loop, `view(x)` while `g` is live | CONFLICT_READ ✔, plus an extra CONFLICT_MUT at the `let mut g` line | same | not kept (see note) |
| Re-capture inside a loop, `view(x)` only after `g()` (valid) | false CONFLICT_MUT + CONFLICT_READ | same | not kept (see note) |

**Loop note (pre-existing; not a finding against T514g).** A `mut_view`-capturing closure declared inside a loop
body is rejected as a conflict with itself, and so is any `view` of the owner after it is called. The top-level form,
with no nesting, gives the same diagnostics with both the base and the round-1 compiler:
```
while i < 3u32 { let mut g = || { x = x + 10u32 }; g(); let r = view(x); acc = acc + *r; i = i + 1u32 }
```
The closure local seems to keep its capability across the back edge. This is conservative (a false positive) and
unrelated to the re-capture rule. I did not add the probes to the tree, because pinning the false positive would
cement it (Follow-up 6).

### Findings
None. The mutable re-capture is now an exclusive reborrow of `*_v`. It conflicts with every overlapping access in the
enclosing closure body at 2 and 3 nesting levels, and its result keeps the caller's owner borrowed and bounded by the
owner's scope. Shared re-captures behave as in round 0.

### Follow-ups (round 0 list still applies; new)
6. Pre-existing false positive: a `mut_view`-capturing closure declared inside a loop body gives `AX_CAP_CONFLICT_MUT`
   at its own declaration, plus `AX_CAP_CONFLICT_READ` on a later `view` of the owner, even after the closure's last
   call. The repro is the `while` loop shown above. Base and T514g behave identically. Suspect: the closure local's
   capability is not killed at end of scope / on reassignment across the back edge. Owner: `compiler/own` (cap
   liveness).
7. Round 0 Follow-up 1 (MIR builder `&_v` for nested re-captures, a runtime miscompile) remains the real fix. Once it
   lands, `cap_ref_is_reborrow` and `cap_ref_is_mut_recapture` should be deleted, with the `qagate_*nested*` /
   `qagate_r1_*` tests as their guard.

## Files changed
- tests/ui/cap_return_view_closure/qagate_stored_closure_called_later_outlives.ax
- tests/ui/cap_return_view_closure/qagate_mut_capture_result_conflict_read.ax
- tests/ui/cap_return_view_closure/qagate_array_of_closures_outlives.ax
- tests/ui/cap_return_view_closure/qagate_recursive_generic_closure_outlives.ax
- tests/ui/cap_return_view_closure/qagate_copy_captured_view_outlives.ax
- tests/ui/cap_return_view_closure/qagate_nested_mut_capture_conflict_read.ax
- tests/ui/cap_return_view_closure/qagate_nested_mut_capture_conflict_mut.ax
- tests/ui/cap_return_view_closure/qagate_nested_view_capture_ok.ax
- tests/ui/cap_return_view_closure/qagate_env_view_param_result_ok.ax
- tests/ui/cap_return_view_closure/qagate_r1_deep_nest_middle_conflict_read.ax
- tests/ui/cap_return_view_closure/qagate_r1_deep_nest_outer_conflict_mut.ax
- tests/ui/cap_return_view_closure/qagate_r1_mut_recapture_disjoint_field_conflict_read.ax
- tests/ui/cap_return_view_closure/qagate_r1_returned_mut_then_caller_read.ax
- tests/ui/cap_return_view_closure/qagate_r1_two_live_mut_results_conflict_mut.ax
- tests/ui/cap_return_view_closure/qagate_r1_returned_mut_outlives.ax

VERDICT: PASS round=1
