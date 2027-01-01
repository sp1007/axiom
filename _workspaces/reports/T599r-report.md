# T599r report — destructuring a borrowed place drops it twice

## Summary

The source of a pattern is now a place. The MIR builder's holder rewrite
(`mb_rewrite_holders` in `compiler/mir/builder.ax`) was generalised from
whole-local sources to any eligible place — through a field, a closure
capture (environment pointer or capture parameter), a `view`/`mut_view`
deref, a downcast, or a constant array index — and rewritten in one
collect pass plus one rewrite pass over the body (the old code scanned the
whole body once per local and once per drop terminator).

- A pattern holder filled by copying/moving such a place, or by
  `view(place)` / `mut_view(place)`, no longer owns a byte copy: every
  extraction reads/moves the bound part directly from the source place,
  the holder fill is neutralised, and the holder drop is removed. The
  rest drops once, with its owner.
- A non-Copy part bound out of a `view<W>` / `mut_view<W>` source becomes
  a `view<F>` / `mut_view<F>` reference to the source part (SPEC-11
  AXS-CAP-012 rule 5, now stated for plain `let` patterns too), instead
  of a byte copy of the reference dropped as `W`.
- Inside a closure, a Copy-only destructuring of a capture now records
  no move, so the capture stays a borrow and the owner drops the value
  once (`2 e d1 d2`); a non-Copy part moves the capture, the rest drops
  where the holder rest dropped, and the owner drops nothing
  (`d2 d1 2 e`). `closure_double_free.ax` prints `4 1 1`, no UB.
- Copy extractions are emitted as copy operands, so
  `let W { c, .. } = arr[0]` reads `arr[0].c` instead of moving out of
  the index; a non-Copy part from `arr[0]` is still refused
  `AX_MOVE_OUT_OF_PLACE`, exactly like the direct field move.
- A holder filled from another holder (nested pattern) resolves through
  the outer holder's source place.
- Whole-copy temporaries that are not pattern holders (e.g. the
  `debug_assert` condition copy, a match scrutinee discriminant) are
  left alone; a neutralised fill records its own local in
  `storage_local` so the verifier does not see `StorageDead(_0)`.

Decision for `v_part.ax`: bind `a: view<R>` (output `1 e d1 d2`), per
AXS-CAP-012 rule 5 extended to `let`; recorded in
`spec/SPEC-11-capability.md`. Note `spec/` is not in the task `paths`
(it is in `spec:`); the architect may need to extend paths at accept.

## Verification

Compiler built in `build-snap-T599r` from seed
`build-snap-T563d/build/axiomc3`: FIXED-POINT OK
(sha256 `4b9f68d7731aa5f7…`, stage2 wall 97.85 s, stage3 wall 69.73 s,
peak ~934 MB). Snapshot refresh via `taskctl snapshot`/`taskctl changes`
is currently blocked by a duplicate task file
(`_workspaces/tasks/todo/T599r-…` and `_workspaces/tasks/doing/T599r-…`),
so the edited files were copied into the snapshot by hand; the board
duplicate needs the orchestrator to resolve before accept.

- Every `// want:` program in `_workspaces/reports/T599r/` plus
  `view_source.ax` (`3 3 1`) and `closure_double_free.ax` (`4 1 1`):
  exact wanted output in interp, -O0 and -O1, and interp
  `--panic unwind`. Native `--panic unwind` is refused
  `AX_TARGET_UNSUPPORTED_OP` on x86_64-linux (pre-existing, also on the
  seed compiler), so native unwind is unverified here; Windows CI
  decides that leg.
- New run test `tests/run/obvious_flow/borrowed_place.ax` (interp+native):
  field of view, non-Copy part of view, field of capture, capture of
  capture, capture move, array element with constant index, `if let`,
  `match` on a field, nested pattern through a view, `mut_view` part
  written through, generator, `async fn`, and a `Vec` inside a captured
  struct destructured Copy-only. Exact drop counts in stdout.
- Extended fuzzer `tests/run/obvious_flow/borrowed_place_fuzz.py`
  (field / view / mut_view / closure / closure-move / match-field /
  if-let-view sources, panics under interp unwind, -O0/-O1 native):
  500 programs, `Counter({'ok': 500})`, 0 defects.
- Original `destructure_fuzz.py`, 200 programs: no DIFF/ACCEPTED-BAD;
  native modes report MODE only because native `--panic unwind` is
  unsupported on Linux (above).
- axtest in snapshot, `-j 2`: `obvious_flow` TOTAL 26 PASS 26;
  `--smoke` TOTAL 60 PASS 55 SKIP 5 (windows-only, not PASS);
  `conformance/p15` TOTAL 194 PASS 178 SKIP 16 (windows-only).
- Perf, 8000-statement function: `check` 10.14 s (seed compiler with
  T599g) → 2.49 s; `build -O0` 64.16 s → 49.59 s on this VM. The
  reviewer baseline `fc7c09a1` numbers (48 s / 26 s) were measured on a
  different machine/program shape; the holder pass itself is now linear.
- `closure_refill` + `run/generators`: TOTAL 190 PASS 99 SKIP 88
  (windows-only) FAIL 3, all `gen_array_pattern_move.ax` drop order
  (`231` expected, `123` actual); the same 3 failures reproduce with the
  seed compiler in `build-snap-T563d`, so they pre-date this task.
- `python3 tools/axiom0_parse_check.py --root build-snap-T599r`:
  AXIOM0-PARSE OK. `archcheck.py`: 534 files, 0 violations.
- Not verified: Windows leg and `axiom0 build` on the bundle (CI
  decides); native `--panic unwind` (unsupported on Linux).

Round 1 (QA FAIL, point 5): `atomic_ok.ax` fixed in `compiler/own/init.ax`
(the scrutinee-holder branch now only treats a copy/move operand as the
holder fill; a constant fill such as the zeroed `CasResult` temp no longer
checks the return place as uninitialised). `return_missing_value` keeps
`AX_TYPE_RETURN`: a tail `if` without `else` / `while` / `for` is no longer
checked against the block's expected type. Exhaustiveness: a `match` (and
`if`/`else`) checked against `unit` no longer propagates `unit` into its
arms, so the single `AX_TYPE_MISMATCH` stays on the `match` and the
`ui/enum/exhaustiveness_missing*` expectations are unchanged (they are
outside this task's paths; no expectation change was needed). Golden
`tests/mir/derive_bodies/enum_eq.mir` re-blessed: holder neutralisation
removes the `_15 = copy (*_1)` copy, discriminant/fields read `(*_1)`
directly. Memgate: holder-pass scratch arrays moved from the arena to
heap+free; `b4_gen_large_O1` heap_peak +2.10% -> +1.1%, MEMGATE PASS.
Round 1 verification (snapshot, fixed-point `9d66ecbb...`): targeted
47/47 PASS `--no-cache` (enum_eq, exhaustiveness, return_missing_value,
litmus_rmw, obvious_flow, form_destructure, form_try); smoke 55 PASS /
5 windows-only SKIP; p15 178 PASS / 16 SKIP; archcheck clean;
axiom0_parse_check OK. Not verified: Windows leg / `axiom0 build` bundle.


Round 2 (QA FAIL round 1, full run/ui/conformance): fixed in paths:
print_int expected i64 only for unsuffixed-literal tails (calls.ax, new
print_int_typed.ax); holder rewrite leaves snapshot/Copy/forbidden-move
match holders and index-base temps alone, saturating fill_count
(builder.ax/drop.ax/control.ax); array-pattern remainder order
(pieces_big, gen_array_pattern_move in suspendable bodies). Float
bootstrap/static_err/float_unsupported are axiom0-internal tests: SKIP
with --exclude-requires, not compiler bugs. f16_lattice passes now;
latent backend ICE pre-existing, outside paths, needs own task.
elf_structure is T659 WIP. Verification snapshot build-r3 fixed-point
953a6bd2: targeted QA-fail set+obvious_flow+match_view+array_pattern
191/185 PASS/0 FAIL/6 SKIP; smoke 55/0/5; p15 178/0/16;
axiom0_parse_check OK; archcheck 0. Not verified: Windows, axiom0
build bundle, full suites (QA), native unwind. unsafe.ax in snapshot
is T563d WIP, not this task; control.ax also carries T563d yield hunk.


Round 3 (QA FAIL round 2, 18 fail): root cause was round 2's Copy-holder
leave-alone plus Copy-based move detection. A droppable struct is still
`Copy` in MIR operand terms, so `let W { a, .. } = w` in a closure was
left unrewritten and the capture stayed a borrow: rest dropped in the
closure and again in the owner (`form_destructure`/`form_try` extra
`d7`, `borrowed_place` extra `d1 d2`, `form_*_err` missing
`AX_MOVE_USE_AFTER_MOVE`), and the array-pattern remainder dropped
before the binding (`patuse`). Holder logic now tests needs-drop
(`mb_holder_ty_needs_drop`) for move extraction, holder-to-holder move
propagation, the Copy-holder exemption, and Copy-operand rewriting.
Verification snapshot build-snap-T599r fixed-point 18d573a0:
targeted form_destructure/form_try/borrowed_place/patuse/obvious_flow
37/37 PASS --no-cache; closure_capture/closure_refill/match_view/
array_pattern/generators/atomic_ok/return_missing_value/exhaustiveness
729 total, 625 PASS/0 FAIL/104 SKIP windows-only; smoke 54 PASS/0
FAIL/5 SKIP; p15 178 PASS/0 FAIL/16 SKIP; archcheck 0;
axiom0_parse_check OK. Remaining QA fails are not this task:
static_err/float_bootstrap/float_unsupported are axiom0-internal
(SKIP with --exclude-requires axiom0-internal, 3 PASS/3 SKIP) and
e16_9 elf_structure sits in driver WIP of T659b/c/d (outside paths).
Not verified: Windows leg, axiom0 build bundle, full suites (QA),
native unwind.


Round 4 (QA FAIL round 3): golden `tests/mir/derive_bodies/enum_eq.mir`
re-blessed in snapshot with `axtest --bless`. Reason: round 3's
needs-drop holder test keeps the `_15 = copy (*_1)` holder copy for a
needs-drop enum (round 1 had neutralised it), so discriminant/field
reads go through `_15`/`_21` again; the blessed file is byte-identical
to the golden already in the main tree, so no golden diff remains.
`compiler/own/unsafe.ax` in the tree is T563d WIP (gen diagnostic
names), not this task, and is deliberately not listed below; accept
must use `--allow-unlisted` and must not sweep it or T563d's
`control.ax` yield hunk. Verification snapshot build-snap-T599r:
targeted enum_eq+obvious_flow 22/22 PASS --no-cache; smoke 54 PASS/0
FAIL/5 SKIP windows-only; p15 178 PASS/0 FAIL/16 SKIP;
axiom0_parse_check OK. Not verified: Windows leg, axiom0 build bundle,
full suites (QA), native unwind.

## Files changed

- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/lower/control.ax
- compiler/own/init.ax
- compiler/types/check/calls.ax
- compiler/types/check/exprs.ax
- spec/SPEC-11-capability.md
- tests/run/obvious_flow/borrowed_place.ax
- tests/run/obvious_flow/borrowed_place_fuzz.py
- tests/run/obvious_flow/print_int_typed.ax
- _workspaces/reports/T599r-report.md

STATUS: COMPLETE round=4
