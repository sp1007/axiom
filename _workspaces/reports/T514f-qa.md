# T514f QA — returned-view call-site roots for generic instances and fn values

## Round 0

### Build (snapshot `build-snap-T514f`, HEAD c9948013 + T514f change set)
- `python tools/build_axiomc.py --root . --out build` (inside the snapshot, log `build-snap-T514f-qa-build.log`):
  `FIXED-POINT (O1) OK` sha256 b3da12e04b9ccbff… (same as the implementer's build), `STAGE0-GUARD OK` (6 smoke
  programs incl. Xin chào thế giới), `BUILD-AXIOMC OK`, exit 0. axiom0 unchanged (no `bootstrap/` edit).
- `taskctl.py changes T514f`: 13 entries staged, no `REFUSED` line. `tests/selfhost/generated-files.txt` differs in
  the snapshot but is a bundle-regeneration product, not part of the change set (not staged).
- `python tools/archcheck.py`: 270 files, 0 violations.

### Taskgate (affected-set rule: taskgate change-set derivation; `compiler/own` map -> `tests/ui/own`,
`tests/run/own`, `tests/verify/own`, selfhost groups incl. `own`, `own_mir_verify`, `cap`; smoke seed 4137003802)
`python tools/taskgate.py --task T514f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514f.json`
(log `build-snap-T514f-qa-taskgate.log`, wall 7878 s)

| part | ids | results | PASS | FAIL | SKIP |
|---|---|---|---|---|---|
| own | 23 | 29 | 26 | 3 | 0 |
| affected | 170 | 307 | 303 | 3 | 1 |
| smoke | 36 | 57 | 57 | 0 | 0 |
| total (dedup) | 205 | 363 | 359 | 3 | 1 |

- Groups: selfhost 108 ids (own 2, own_mir_verify 3, cap 2, …) 0 failing; ui 33 (3 failing, all QA-added); run 8;
  verify 10; conformance 17; one smoke id for each other group. SKIP 1 = `selfhost/drop/drop_oracle.test`
  (requires axiom0-internal). UNMATCHED none, cache mismatch none, WEAK-NATIVE 0 in own/changed tests (15 in
  pre-existing tests).
- The 3 failures are exactly the QA adversarial tests F1–F3 below (not in the baseline; they are caused by the task
  or are in its scope).
- The taskgate affected set did **not** include the acceptance dirs `ui/cap_return_view`, `run/cap_return_view`,
  `ui/cap`, `run/cap`, `ui/closure`. I ran them separately:
  `axtest --compiler build/axiomc2.exe --id-file build-snap-T514f-qa-accdirs.txt -j 2 --no-cache --baseline ...`
  (48 ids): **TOTAL 60 PASS 60 FAIL 0**, BASELINE OK, WEAK-NATIVE 0.

### Native evidence (4a)
- Task run tests `generic_pick_id_views` (exit 31) and `generic_impl_vec2_of_views` (exit 20) check exact `stdout:`
  and a non-zero `exit:` in interp, native and native-O1; PASS.
- Mutation: in the snapshot, `qa_valid_shapes.ax` expectation `f=7` -> `f=8`:
  `axtest --filter run/cap_return_view_generic/qa_valid_shapes --no-cache` -> FAIL in [interp], [native],
  [native-O1] ("stdout differs at byte 22"); restored (byte-identical with the main tree, `cmp` OK) -> 3/3 PASS.

### Acceptance criteria
| criterion | result |
|---|---|
| ui tests (canonical repro, fn value, second root conflict, non-generic method rule 1 accepted) | PASS (8 implementer tests) |
| run tests generic `pick`/`id`, `impl<T> Vec2<T>` with `T = view<u32>`, 3 modes, exact stdout + non-zero exit | PASS |
| acceptance dirs + selfhost `own`, `cap`, `own_mir_verify` unchanged | PASS (60/60 + selfhost 0 failing) |
| `build_axiomc.py` FIXED-POINT (O1) OK | PASS |
| report with exact `## Files changed` | PASS |
| **soundness goal** (a generic instance / fn value can no longer launder a view past its owner) | **FAIL**, F1–F3 |

### Adversarial tests (all with the snapshot compiler)
Caught correctly: several type params (`pick3<A, B, C>`), generic calling generic, generic struct `W<T>` wrapping a
view, `Option<T>` of a view, returned tuple `(T, u32)`, recursion swapping view args, generic impl method returning
`T`, fn value with two `mut_view` params (second root conflict), fn pointer copied out of a struct field into a local.
Valid programs still accepted (`qa_valid_shapes.ax`, run, 3 modes): rule-1 non-generic method with a dying non-root
arg, generic struct/Option/tuple wrappers, recursion, a generic rule-1 fn whose `T` is a dying non-view value.
Method values (`Buf.sel` as a fn value) are not supported by the front end (`AX_TYPE_UNKNOWN_FIELD`), so not testable.

### Findings

**F1 (MAJOR, regression introduced by T514f) — callee/caller root sets disagree for generic fns with a declared
view return.** `tests/ui/cap_return_view_generic/qa_generic_method_trait_param_outlives.ax`:
```
impl K { fn f<T: Get>(self: view<K>, t: view<T>) -> view<u32> { t.get() } }
...  { let s = S { n: 2u32 }; keep = k.f(view(s)) }   // keep outlives s
```
- Expected `AX_CAP_OUTLIVES_OWNER`; actual: accepted (the interp run returns 42 from the dead `s`).
- HEAD (cached compiler with the HEAD `compiler/own`, `axiomc2_O1_45f02e900362588b`) rejects it at the callee:
  "returned view is not derived from the root parameter".
- Cause: `compiler/own/init.ax:1831` (`own_body_returned_view_roots`) makes *every* parameter whose declared type
  mentions a type parameter a ROOT. The caller, `rv_call_roots` (`init.ax:1747`), adds those parameters only when the
  declared *return* type mentions a type parameter. Here the return is `view<u32>`, so the caller borrows only `self`,
  while the callee lets `t` flow into the result through a trait method.
- Fix: the two sets must be identical. Either
  (a) in rule 1 at the caller, add every parameter whose declared type mentions a type parameter and whose instantiated
  type has a view, without the `rv_type_has_param(d_ret_v)` condition; or
  (b) on the callee side, make such parameters ROOT only under the same condition the caller uses (otherwise FOREIGN,
  as at HEAD).

**F2 (MAJOR) — more than `CAP_MAX_WIDTH` (8) roots silently drops a root.**
`tests/ui/cap_return_view_generic/qa_nine_roots_outlives.ax`: `pick9<T>(a..i: T) -> T { h }` called with
`view(y)` as the 8th of 9 view arguments, `y` dying. Expected `AX_CAP_OUTLIVES_OWNER`; actual: accepted.
- `compiler/own/cap.ax:2114` caps the width at 8, and `cap.ax:1994` (`cap_fast_push_root`) overwrites the last slot,
  so the 8th root's capability is lost.
- Nested multi-root results and aggregates can reach the cap the same way. The report says "not reached by any
  test", but the overflow is unsound by construction.
- Fix: size the width to the real maximum, or treat overflow conservatively (for example keep every root's owner
  through an overflow list, or report the call). Never drop a root.

**F3 (MINOR–MAJOR, in scope: rule 3 function values) — a call through a fn pointer in a struct field has no roots.**
`tests/ui/cap_return_view_generic/qa_fn_field_call_outlives.ax`: `keep = (ops.f)(view(x), view(y))` with `y`
dying is accepted. The same pointer copied into a local first is caught (`qa_fn_field_copied_outlives.ax`).
- `compiler/own/init.ax:1774` (`rv_operand_fn_type`) returns 0 for a projected callee place, so `rv_call_roots` sees
  no fn type.
- Fix: compute the type of the projected place, or treat an unknown callee type whose call result contains a view as
  rule 3 over the argument types.

### Judgement on the implementer's extra rule (rule 1 + type-param params when the return mentions a type param)
- It is sound in direction: it only adds roots. Without it, ADR-0059 rule 1 as written would launder `t` in
  `first_and<T>(a: view<u32>, t: T) -> (view<u32>, T)` with `T = view<u32>`. It is consistent with ADR-0059's
  parametricity argument.
- It is **incomplete**: the callee side applies the broader condition (any type-param parameter), so a type-param
  parameter can still reach a `view<u32>` return through a trait bound (F1).
- The consistent rule is: for a generic fn item, root set = declared single root ∪ {params whose declared type
  mentions a type parameter and whose instantiated type has a view}, on both sides, regardless of the return type.
- It is a semantic extension of AXS-CAP-010 rule 1 that the spec does not state. Architect follow-up: amend SPEC-11
  AXS-CAP-010 / ADR-0059 D1 rule 1 so it says this.

### Follow-ups (pre-existing, not caused by T514f; for the architect)
1. A projected call destination is never rooted: `h.v = first(view(y))` (non-generic, rule 1) and
   `h.v = pick(view(x), view(y))` are accepted at HEAD and with T514f.
   - Cause: `own_mark_returned_view_calls` / `cap_call_root_local_at` skip `destination.proj_count != 0`.
   - Probe: scratch `a11_proj_dest.ax`, `a11b_proj_dest_nongeneric.ax`.
2. An aggregate of several views holds only the last capability at width 1. `let t = (view(y), view(x)); keep = t`
   (or `keep = id(t)`) with `y` dying is accepted at HEAD and with T514f. A multi-capability aggregate should also
   widen the slots.
3. `tools/affected_map.txt`: the `compiler/own` row does not select `tests/ui/cap*`, `tests/run/cap*`,
   `tests/ui/closure`, all of which observe `compiler/own/cap.ax`. Add them.
4. Method values (`Type.method` as a fn value) are unsupported. When they land, add a rule-3 test.

## Files changed
- tests/ui/cap_return_view_generic/qa_generic_method_trait_param_outlives.ax
- tests/ui/cap_return_view_generic/qa_nine_roots_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_field_call_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_field_copied_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_value_mut_conflict_read.ax
- tests/ui/cap_return_view_generic/qa_generic_calls_generic_outlives.ax
- tests/ui/cap_return_view_generic/qa_generic_method_outlives.ax
- tests/ui/cap_return_view_generic/qa_generic_struct_wrap_outlives.ax
- tests/ui/cap_return_view_generic/qa_option_of_view_outlives.ax
- tests/ui/cap_return_view_generic/qa_recursion_outlives.ax
- tests/ui/cap_return_view_generic/qa_three_type_params_outlives.ax
- tests/ui/cap_return_view_generic/qa_tuple_ret_outlives.ax
- tests/run/cap_return_view_generic/qa_valid_shapes.ax

VERDICT: FAIL round=0

## Round 1

### Build (snapshot `build-snap-T514f`, refreshed: HEAD c9948013 + the fix-round change set)
- The snapshot's `compiler/own/init.ax` and `cap.ax` are byte-identical to the main tree.
- `python tools/build_axiomc.py --root . --out build`, log `build-snap-T514f-qa-build-r1.log`:
  - `FIXED-POINT (O1) OK` sha256 da10f3c77bebfc5d… (the same as the implementer's build).
  - `STAGE0-GUARD OK` (incl. Xin chào thế giới), `BUILD-AXIOMC OK`, exit 0.
- archcheck: 270 files, 0 violations.

### Earlier findings
| finding | fix (`T514f-report.md` §Fix round 1) | regression test | result |
|---|---|---|---|
| F1: callee and caller root sets disagree | `rv_call_roots` rule 1 now adds every type-parameter param whose instantiated type has a view, whatever the return type; same set as the callee | `qa_generic_method_trait_param_outlives` | PASS (`AX_CAP_OUTLIVES_OWNER`) |
| F2: overflow past 8 roots dropped a root | `cap_fast_push_root` dedups and sets `overflowed`; `own_cap_check` reruns without reporting at double width, up to `ref_count` | `qa_nine_roots_outlives` | PASS |
| F3: fn pointer in a struct field had no roots | `rv_term_call_roots`: a projected callee place gives rule-3 roots from the argument operand types | `qa_fn_field_call_outlives` | PASS |

- Code review of F2:
  - The capability copy is shallow (`mir_copy_place` shares `projs`), so dedup by (local, proj_count, projs
    pointer) is exact for copies of one `Ref`.
  - Each distinct entry comes from a whole-local `Ref` of this body, so `ref_count` slots are an upper bound.
  - At `last` the reporting pass runs.
  - The reruns stop reporting until the final width, so diagnostics are not duplicated.
- The rule-1 change is the consistent rule I proposed in round 0. The spec amendment is still the architect
  follow-up.

### New escape attempts (round 1), all in the snapshot compiler
- `qa_r1_twelve_roots_outlives`: 12 view roots, the dying owner is the 10th. Result: `AX_CAP_OUTLIVES_OWNER`.
- `qa_r1_nested_accumulate_outlives`: a chain of 10 `pick` calls accumulating 10 distinct owners, the dying `y` added
  last. Result: `AX_CAP_OUTLIVES_OWNER`.
- `qa_r1_ten_mut_roots_conflict_read`: 10 `mut_view` roots, then a read of the 10th owner while the result lives.
  Result: `AX_CAP_CONFLICT_READ`.
- `qa_r1_nested_field_fnptr_outlives`: `(o.inner.f)(..)`, a fn pointer in a nested struct field. Result:
  `AX_CAP_OUTLIVES_OWNER`.
- `qa_r1_tuple_fnptr_outlives`: `(t.1)(..)`, a fn pointer in a tuple. Result: `AX_CAP_OUTLIVES_OWNER`.
- `qa_r1_array_fnptr_outlives`: `(arr[1])(..)` with `arr: [2]fn(..)`, a fn pointer in an array. Result:
  `AX_CAP_OUTLIVES_OWNER`.
- `qa_r1_many_roots_valid` (run): 10 roots, a 9-deep accumulating chain and a nested-field fn pointer, every owner
  alive.
  - Stays accepted, with exact stdout and exit 26 in interp, native and native-O1.
  - Mutation in the snapshot: `field=7` -> `field=6` FAILs in all 3 modes ("stdout differs at byte 20").
  - Restored, `cmp` identical with the main tree, 3/3 PASS.

### Taskgate (same command and affected-set rule as round 0, `--json-out _workspaces/artifacts/taskgate-T514f-r1.json`;
log `build-snap-T514f-qa-taskgate-r1.log`, wall 6942 s, smoke seed 3898455658)
| part | ids | results | PASS | FAIL | SKIP |
|---|---|---|---|---|---|
| own | 30 | 38 | 38 | 0 | 0 |
| affected | 177 | 316 | 315 | 0 | 1 |
| smoke | 35 | 56 | 56 | 0 | 0 |
| total (dedup) | 211 | 371 | 370 | 0 | 1 |

- Groups:
  - ui 38 and run 9: the task's tests and all 20 QA tests. My round-0 tests and `qa_valid_shapes` pass in 3 modes.
  - selfhost 108 ids, including `own`, `own_mir_verify` and `cap`.
  - verify 10 (`verify/own/*` plus one smoke id).
  - 1 smoke id for each other group.
  - All groups have 0 failing.
- SKIP 1 = `selfhost/drop/drop_oracle.test` (axiom0-internal).
- BASELINE OK, unmatched none, cache mismatch none, WEAK-NATIVE 0 in the task's own/changed tests.
- `compiler/own_mir_verify/session.ax` is unchanged, so no further `verify/*` derivation applies.
- Acceptance dirs (`ui/cap_return_view`, `run/cap_return_view`, `ui/cap`, `run/cap`, `ui/closure`, 48 ids,
  `--no-cache`): **TOTAL 60 PASS 60 FAIL 0**, BASELINE OK, WEAK-NATIVE 0.
- `taskctl changes T514f`: the only REFUSED entries were the 7 round-1 QA tests, before they were listed below.

### Scope and spec
- Edits are only under `compiler/own` and the task's test dirs.
- No new diagnostic codes.
- No `bootstrap/axiom0` change.
- No shared file touched.

### Follow-ups (carried over from round 0; none blocks this task)
1. Architect: amend SPEC-11 AXS-CAP-010 / ADR-0059 D1 rule 1 with the type-parameter-param roots (F1 rule).
2. Pre-existing: a projected call destination (`h.v = f(..)`) is never rooted.
3. Pre-existing: an aggregate of several views keeps only the last capability (`let t = (view(y), view(x)); keep = t`).
4. `tools/affected_map.txt`: the `compiler/own` row should also select `tests/ui/cap*`, `tests/run/cap*` and
   `tests/ui/closure`.
5. Method values are unsupported; when they land, add a rule-3 test.

## Files changed
- tests/ui/cap_return_view_generic/qa_generic_method_trait_param_outlives.ax
- tests/ui/cap_return_view_generic/qa_nine_roots_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_field_call_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_field_copied_outlives.ax
- tests/ui/cap_return_view_generic/qa_fn_value_mut_conflict_read.ax
- tests/ui/cap_return_view_generic/qa_generic_calls_generic_outlives.ax
- tests/ui/cap_return_view_generic/qa_generic_method_outlives.ax
- tests/ui/cap_return_view_generic/qa_generic_struct_wrap_outlives.ax
- tests/ui/cap_return_view_generic/qa_option_of_view_outlives.ax
- tests/ui/cap_return_view_generic/qa_recursion_outlives.ax
- tests/ui/cap_return_view_generic/qa_three_type_params_outlives.ax
- tests/ui/cap_return_view_generic/qa_tuple_ret_outlives.ax
- tests/run/cap_return_view_generic/qa_valid_shapes.ax
- tests/ui/cap_return_view_generic/qa_r1_twelve_roots_outlives.ax
- tests/ui/cap_return_view_generic/qa_r1_nested_accumulate_outlives.ax
- tests/ui/cap_return_view_generic/qa_r1_ten_mut_roots_conflict_read.ax
- tests/ui/cap_return_view_generic/qa_r1_nested_field_fnptr_outlives.ax
- tests/ui/cap_return_view_generic/qa_r1_tuple_fnptr_outlives.ax
- tests/ui/cap_return_view_generic/qa_r1_array_fnptr_outlives.ax
- tests/run/cap_return_view_generic/qa_r1_many_roots_valid.ax

VERDICT: PASS round=1
