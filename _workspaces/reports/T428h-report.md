# T428h Report — drop flags of `async fn` locals kept across `.await`

## Summary
Implements SPEC-33 AXS-ASY-043 item 7 (last bullet) and AXS-ASY-044 item 2: the drop flags of a local that is live
across a suspension point are part of the state. A local moved out (wholly, conditionally, partially, enum payload) or
never initialized before an `.await` is no longer dropped after the resumption nor by the cancellation glue.

### Design (decided here; for the architect to fold into an ADR if wanted)
- **Which locals** (`compiler/mir/async_lower.ax`, step 2c): a live-across local whose type needs drop keeps its flags
  in the state when it is *not definitely initialized* at some suspension point where it is live (new
  `async_local_must_init_at`, the AND-meet counterpart of `async_local_maybe_init_at`), or when it is partially moved
  anywhere in the body (it has per-leaf flags, SPEC-12 AXS-DROP-003; counted by the new
  `mir_drop_sub_leaf_counts` in `drop.ax`, which runs the elaborator's own leaf collection on the pre-lowering body).
  Every other local keeps poll-frame flags re-armed by the restore — exact, because it is wholly and definitely
  initialized at each suspension where it is live. So the layout (and `inspect --emit=async-layout` sizes) of
  existing `async fn`s that never move a live local before an `.await` is unchanged.
- **Where**: consecutive state fields appended after the sub-future fields (existing field indices unchanged): the
  whole-local flag (`bool`), then for a partially moved local its init flag and one flag per leaf (`u8`), in the
  elaborator's leaf order.
- **Contract lowering → elaboration**: one marker per such local in the dispatch block,
  `StorageLive(slot)` with place `(*_1).value_field.flag_field.leaf_count` (4 projections; the in-place markers of
  ADR-0050 have 2). `mir_drop_elaborate` removes the markers first, then:
  - the save/restore moves of the slot (`(*_1).V = move slot`, `slot = move (*_1).V`) no longer clear/arm its flags;
  - the flags are initialized to false once, at the start of the state-0 block (the dispatch prolog still
    initializes the poll-frame flag locals, so `verify_mir_drop_flags`' bb0-init rule holds);
  - after expansion, `drop_coalesce_inplace` rewrites every use of those flag locals to their state field (bb0 prolog
    excepted), exactly like in-place locals.
  If the elaborator's flags for a slot do not match the marker (no whole flag, different leaf count) the slot falls
  back to poll-frame flags (defensive; does not occur by construction).
- **Cancellation glue** (`drop_expand_coroutine`): each per-state field array now carries, after the field list,
  `(first flag field, leaf count)` per live local (`variant_field_counts` still covers the field list only). A local
  with a whole flag only is dropped under `switchInt((*self).flag)`; a partially moved local is dropped under its init
  flag, expanded down to the leaves (struct/tuple fields in declaration order, enums through a discriminant switch —
  the order `drop_expand_aggregate_fields` / `drop_expand_enum_variants` use), each leaf under its own state flag
  (`drop_coro_sub_glue`, `drop_sub_leaves_of`, `drop_coro_flag_test_bb`).
- `drop_collect_sub_flags` now also marks the awaited operand of a `Suspend` terminator (`x.f.await` moves `x.f`),
  matching the save statement of the lowered `poll` body; elaborated bodies never contain `Suspend`.

## Tests (`tests/run/async/drop_flags_across_await/`, `modes: interp native`, exact `// stdout:`)
- `whole_move.ax` — conditional whole move, borrowed (in place) and unborrowed (saved), `c` true/false, each also cancelled while suspended.
- `partial_move.ax` — tuple field moved conditionally / unconditionally, saved and in place, each also cancelled.
- `deferred_init.ax` — `let g: Guard;` initialized on one branch, both branches, saved and in place, each also cancelled.
- `loop_reinit.ax` — move in iteration 1, re-initialization by assignment every iteration, saved and in place;
  cancelled at three different suspensions (holding / not holding the guard).
- `enum_partial_move.ax` — enum payload partially moved by `match` (the local itself and an enum nested in a tuple),
  exercising the enum switch of the cancellation glue; each also cancelled.

### Fail on HEAD (3bf8e18, `_workspaces/T428h_head_tests.log`, `_head_tests2/3.log`), interp, native and native-O1
- `whole_move.ax`: `bor1 eat d1 after d1 =1` (double drop) — expected `bor1 eat d1 after =1`.
- `partial_move.ax`: `tup1 eat d3 after d3 d4` — expected `tup1 eat d3 after d4`.
- `deferred_init.ax`: `bor0 after d0 =0` (interp), `d206568485931122` (native), `d1441272` (native-O1): an
  uninitialized guard dropped — expected `bor0 after =0`.
- `loop_reinit.ax`: `[1] eat d20 d20 [2]` — the re-initializing assignment drops the moved-out guard again.
- `enum_partial_move.ax`: `duo1 eat d1 after d1 d2` — expected `duo1 eat d1 after d2`.

### Pass with the change (snapshot `build-snap-T428h`, `_workspaces/T428h_own_tests.log`)
15/15 (5 files x interp, native, native-O1), WEAK-NATIVE 0.

## Verification (snapshot `build-snap-T428h`, HEAD 3bf8e18 + this change set)
- `python tools/build_axiomc.py --out build --root . --stage 2` (`_workspaces/T428h_build.log`): STAGE1 OK,
  `FIXED-POINT (O1) OK` sha256 `95246e7904ebe5ec…`, STAGE0-GUARD OK.
- Required suites `run/async mir/async std/async conformance/p11 run/drop inspect/async` (`_workspaces/T428h_suites.log`):
  `TOTAL 710 PASS 710 FAIL 0`, WEAK-NATIVE 0.
- `python tools/taskgate.py --task T428h --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`
  (`_workspaces/T428h_taskgate.log`, `_workspaces/artifacts/taskgate-T428h.json`; includes the selfhost groups embedding
  `compiler.mir.drop` / `compiler.mir.async_lower`): own 15/15, affected 390/394 (2 SKIP), smoke 56/56,
  `TOTAL 448 PASS 444 FAIL 2 SKIP 2`, archcheck clean (252 files, 0 violations), smoke-check OK.
  `TASKGATE exit=1` only for two ids outside the baseline, neither caused by this change:
  - `selfhost/own_mir_verify/bundles_current.test`: the pre-existing empty bundle on HEAD (defect 2 below).
  - `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`: re-run alone in the same snapshot with the same compiler,
    `--no-cache`: PASS interp, native, native-O1 (3/3) — a load-related flake of the 2 x 35-min gate run.

## Pre-existing defects found (not changed here)
1. Oracle: an `async fn` called with a negative integer literal argument (`block_on(f(-1i64))`, `f` loops over an
   `.await`) panics `polling a completed Future state machine` in the interpreter only (native is correct); with
   `5i64` it works. Identical on HEAD. The test uses `99i64` as "never hang"; 
   Minimal: `async fn f(h: i64) -> i64 { let mut i = 0i64; while i < 1i64 { let _ = nap(false).await; i = i + 1i64; } i }`
   and `block_on(f(-1i64))`.
2. Harness: HEAD 3bf8e18 committed `tests/selfhost/own_mir_verify/qa_own_mir_diff_native.ax` as an empty file, so
   `gen_own_mir_verify_tests.py` fails in every snapshot (`could not locate const CASE_DATA …`), before and after this
   change ("BUNDLES FAILED" line of `taskctl snapshot`). Not a T428h file.

## Spec deviations
None. SPEC-33 AXS-ASY-044 item 2 ("Rather than storing a separate boolean drop flag per local variable when the state
tag already determines initialization") is kept: flags are stored only for locals whose initialization the state tag
does not determine.

## Files changed
- compiler/mir/async_lower.ax
- compiler/mir/drop.ax
- tests/run/async/drop_flags_across_await/whole_move.ax
- tests/run/async/drop_flags_across_await/partial_move.ax
- tests/run/async/drop_flags_across_await/deferred_init.ax
- tests/run/async/drop_flags_across_await/loop_reinit.ax
- tests/run/async/drop_flags_across_await/enum_partial_move.ax
- _workspaces/reports/T428h-report.md

STATUS: COMPLETE round=0
