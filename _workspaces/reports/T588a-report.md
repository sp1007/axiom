# T588a report — E14.6: writes through read-only places and guards

## Summary

All three programs from the task are now rejected, with the specified codes:

- Guard overwrites the matched place while a binding is used in the arm
  (`match *p { E.A(q) if clr(mut_view(*p)) => q.x, _ => 0 }`, and the owned-scrutinee
  form): `AX_CAP_CONFLICT_MUT` at the `mut_view` in the guard, help
  "move it out first: `let r = q`".
- `fn f(p: view<K>) { p.r.set(7) }` with `set(self: mut_view<Self>, ..)`: 
  `AX_TYPE_ASSIGN_IMMUTABLE` at the receiver, help
  "declare the parameter as `mut_view<K>` to write through it".
- `let r = R { x: 1 }; let c = || r.set(7); c()`: `AX_TYPE_ASSIGN_IMMUTABLE` at the
  receiver inside the closure, help
  "declare it `let mut r` (or `mut r` in a pattern) to write through it".

## Design

### Method receiver (type checking)

`check_expr_method_call` (`compiler/types/check/calls.ax`) now checks the automatic
`mut_view` of a receiver exactly as a written `mut_view(place)` is checked, when the
self parameter is `mut_view<Self>` with a non-view `Self` and the receiver is not
already a `view`/`mut_view` value. The walk (`tc_check_receiver_mutable` /
`tc_check_place_mutable` in `compiler/types/check/exprs.ax`, shared with assignment
targets and written `mut_view(place)`) rejects:

- a field, tuple field, index element, or dereference traversed through a read-only
  `view` level (including a view stored in a struct field, an element of a
  `view<[R]>` slice, and `self.r` under `self: view<Self>`);
- a whole place or projection rooted in an immutable binding (let, parameter,
  pattern binding, or a variable captured by a closure — the closure body is checked
  with the outer binding state, so no capture-mode change was needed).

Still allowed: receiver already `mut_view`, field/index through `mut_view` levels
only, a stored `mut_view` field, a `mut` root, a temporary receiver
(`make_r().set(7)`), and raw-pointer places (unsafe rules unchanged). A generic
receiver `x: T` with `T: Setter` is now `AX_TYPE_ASSIGN_IMMUTABLE` at type checking
instead of the previous MIR-verifier `AX_VERIFY_TYPE_MISMATCH`; `x: mut_view<T>`
stays valid. No `std` body and no compiler body outside `paths:` broke the rule:
the self-build is clean with no `std` change.

The diagnostic carries the replacement (REQ-OWNER-014): `mut_view<K>` naming the
pointee type for a view level, `let mut r` / `mut r` naming the root binding.

### Guard (MIR lowering + capability check)

A pattern binding is live from the start of its guard to its last use in the arm.
`mb_pat_register_guard_places_ex` (`compiler/mir/lower/patterns.ax`) now takes a
shared-view holder of every binding's payload before the guard runs — for owned
scrutinees, places behind `mut_view`, and Copy payloads, not only in-place bindings
behind a `view` as T588 left it. A `mut` binding keeps reading/writing its payload
place in the guard (alias entry) and additionally registers its holder under the
symbol with the top bit set, so guard lookup still finds the alias.

On the guard-success edge, `mb_emit_guard_holder_uses` copies the holder once for
every binding the arm body (or `let ... else` rest) actually uses
(`MOVE_SCAN_ANY`, reads included, closure captures included). That copy is the use
that keeps the holder's capability live across the guard, so the existing capability
check reports a guard write to, or `mut_view` of, an overlapping part of the matched
place as `AX_CAP_CONFLICT_MUT` (SPEC-11 AXS-CAP-011, AXS-CAP-012 rule 4). A binding
the arm does not use gets no copy: a guard that writes the matched place stays
allowed and later arms read the place as it is then (run test `unused99`). A guard
that only reads, or writes a disjoint field (`h.n = 5`, `mut_view(h.n)`), stays
allowed. Moving guards keep the T588 snapshot behaviour and diagnostics
(`AX_MOVE_USE_AFTER_MOVE` for a Copy payload overwritten in the guard is unchanged):
no holder is taken when the guard moves a binding.

Overwriting the whole droppable scrutinee in the guard (`e = E.B(99)`) is
`AX_CAP_OUTLIVES_OWNER`, the existing AXS-CAP-004 drop taxonomy for dropping the old
payload under a live view; a field write (`h.e = E.B(99)`) and every `mut_view`
form are `AX_CAP_CONFLICT_MUT`. Both are pinned in the UI test.

### Existing test updates

`tests/ui/match_view/change_through_view.ax`: `q.set(..)` forms are now reported by
type checking as `AX_TYPE_ASSIGN_IMMUTABLE` (the binding is not `mut`), so the
annotations changed; the written `mut_view(q)` case moved to
`change_through_view_mut_view.ax` because type-check errors elsewhere in a file
suppress the capability check for that file. It stays `AX_CAP_CONFLICT_MUT` with the
T588 help; `change_through_view_help.test` points at the new file.

## Tests

- `tests/ui/read_only_writes/guard_overwrites_matched_place.ax`: behind `mut_view`,
  owned, direct field write, whole overwrite, `mut` binding, mixed Copy/non-Copy,
  nested place, nested OR pattern, binding used only in an arm closure — exact code
  and line each.
- `tests/ui/read_only_writes/receiver_through_view.ax`: field/index/tuple/stored
  view, whole immutable binding and its fields/index/tuple, closure capture, generic
  `mut_view<Self>` receiver, `self: view<Self>` field, slice element — exact code
  and line each. `receiver_help.test` pins both help forms.
- `tests/run/read_only_writes/valid_counterparts.ax` (interp, native, native-O1,
  exact stdout with drops, `0 WEAK-NATIVE`): receiver through `mut_view`, index,
  tuple field, stored `mut_view`; closure over `let mut`; generic `mut_view<T>`;
  temporary receiver; guard that only reads; guard that writes a disjoint field;
  guard that writes the matched place with the binding unused, later arm reads 99.

## Verification (impl, Linux, `-j2`)

- `python3 tools/build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`
  sha256 `47515e6f9e2168ec…` (8011008 bytes), peak RSS about 859 MB. Two earlier
  attempts timed out waiting for RAM on the shared VM; no source change resulted.
- Targeted: `axtest.py -j2 read_only_writes match_view` — TOTAL 70 PASS 70 FAIL 0,
  `WEAK-NATIVE 0`.
- Affected groups: `ui/cap ui/assign_immutable ui/closure` 275/275;
  `run/closure run/trait run/generic run/match` 574 pass, 0 fail, 12 windows-only
  skip; `run/cap ui/trait async_guard run/closure_capture` 401 pass, 14 skip, and
  1 fail: `ui/trait_default_own/closure_in_default_err.ax` missing
  `AX_MOVE_USE_AFTER_MOVE`. That failure is pre-existing at HEAD: architect commit
  `f713c90f` opened T558v for exactly this diagnostic, and no code path changed here
  is reachable from that program (no method receiver, no match guard). It is not in
  `_workspaces/baseline-failures.txt`; QA should treat it as the known T558v item,
  not a T588a regression.
- Smoke: `axtest.py -j2 --smoke` — 51 pass, 0 fail, 5 windows-only skip.
- `python3 tools/archcheck.py` — 511 files scanned, 0 violations.
- Snapshot `build-snap-T588a` created at HEAD `f713c90f` + the 11 changed files
  below, bundles regenerated, for the QA gate (full taskgate, memgate, and
  `STAGE0-GUARD` are QA-stage checks; new pointer bindings are annotated or
  cast-typed for axiom0).

## Files changed

- compiler/mir/lower/control.ax
- compiler/mir/lower/patterns.ax
- compiler/types/check/calls.ax
- compiler/types/check/exprs.ax
- tests/run/read_only_writes/valid_counterparts.ax
- tests/ui/match_view/change_through_view.ax
- tests/ui/match_view/change_through_view_help.test
- tests/ui/match_view/change_through_view_mut_view.ax
- tests/ui/read_only_writes/guard_overwrites_matched_place.ax
- tests/ui/read_only_writes/receiver_help.test
- tests/ui/read_only_writes/receiver_through_view.ax
- tests/mir/derive_bodies/enum_eq.mir

## Round 1 (QA FAIL fix)

QA round 0 failed only on `mir/derive_bodies/enum_eq.ax [mir]`: golden 3896 -> 4076
bytes. Confirmed intended, not a no-guard regression: the derived enum `eq` body is a
match whose payload comparisons run in the guard (`compiler/syntax/derive.ax` dg_arm
with guard; derive_ops note "a payload binding of a match guard is a view"). With
`cap_holder`, Copy payload bindings are now also read in the guard through the
shared-view holder taken before the guard (`_17 = &((_15 as variant#1)).0`, guard reads
`copy (*_17)`), uniformly with non-Copy bindings; that holder is what makes a guard
write conflict when the arm uses the binding. Golden blessed with the snapshot
compiler and reviewed: only holder locals, reads through them, and renumbering.
Targeted `enum_eq read_only_writes match_view`: 71/71 PASS. Smoke 56 pass 0 fail
5 skip. Archcheck 511 files 0 violations.

STATUS: COMPLETE round=1
