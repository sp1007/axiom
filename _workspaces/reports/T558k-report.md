# T558k report

## Summary
`build` now repeats the move/initialisation check on each concrete instance (ADR-0067 D1), so a default trait body that moves a droppable value twice is refused
with `AX_MOVE_USE_AFTER_MOVE`; the compiler of HEAD builds it and drops the value twice.

- `compiler/driver/pipeline.ax`: the one hunk of `pipe_build_item_body` was already in the main tree; `git diff` showed only it (12 added lines). Only the task id
  in its comment was changed to T558k.
- Tests: `tests/ui/instance_move_check` (refusals: `-O1`, `--low-memory`, a generic default method with `T = R`, a droppable value that is only a member of a
  tuple local, and the same program under `run`; the `build`
  tests also fail when an output file is left) and `tests/run/instance_move_check` (valid default bodies and generic default methods, one `drop` line per value;
  `i32` used twice; `T: Copy` with `T = i32` used twice, built at O0 and O1 and executed). No test depends on the `Copy` rules of T558a.
- Snapshot `build-snap-T558k`: HEAD `7791b60e` + this change set, later refreshed on `73b10203` (T799a, tests and reports only), and after the
  gate on `6aaccf8f` (T798, T799c: tools and tests only) for the added tuple test;
  `git diff HEAD --stat -- compiler/own compiler/types compiler/traits compiler/mir std` is empty there.

## Measured

### Fixed point
`python tools/build_axiomc.py --out build` in the snapshot: exit 0, `FIXED-POINT (O1) OK` (sha256 `f1c2eea0414016d9...`, 12958720 bytes), `STAGE0-GUARD OK`.

### Own tests
`python tools/axtest.py --compiler <c> --no-cache -j 2 instance_move_check`, with the tuple test:
- new compiler: `TOTAL 16 PASS 16 FAIL 0 SKIP 0`.
- compiler of HEAD (`build-snap-T799a/build/axiomc2.exe`, compiler sources equal HEAD): `TOTAL 16 PASS 12 FAIL 4`; exactly the four `build` refusal tests fail
  (exit 0, the program builds). Built by hand, those programs drop `R` twice.

### Task gate
`python tools/taskgate.py --task T558k --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir <scratch>\gc
--json-out _workspaces/artifacts/taskgate-T558k.json` in the snapshot: exit 0, `TOTAL 224 PASS 224 FAIL 0 SKIP 0 XFAIL 0` (131 ids), `BASELINE OK`, archcheck
0 violations, no WEAK-NATIVE in the task's tests, `MEMGATE PASS` (`b2_json_fmt_O1` arenas +1.9 %, so the T799b exception was not needed). Two ids are
deferred to the periodic full run (`selfhost/obj_link_driver/qa_obj_link_driver_{diff,smoke}.ax`). The gate ran before `tuple_member_twice_build_err` was added;
that test has been run with the own tests only.

### Self-build CPU time
**The cost of the check, measured directly: 1.2 ms of CPU per self-build** (about 0.0002 %). A copy of the snapshot's `axiomc_bundle.ax` in the scratchpad got
`monotonic_ns` around the two calls of the hunk and one line per instance; the new compiler built it and that build compiled the unchanged bundle at `-O1`
(its output has the sha256 of the fixed point).
- 74 instance bodies are checked (60 with a monomorphization symbol, 14 synthesized), 230 locals in total, at most 9 per body.
- 74 distinct (symbol, file) pairs: no instance is checked twice.
- `session_mark_body_copy_locals` 0.2 ms, `own_check_init_only` 1.0 ms; the slowest body takes 0.07 ms.
No skip was added: there is nothing measurable to save, and every skip would need its own soundness argument.

**Whole-run comparisons are noisier than the 2 % limit on this machine** (other builds and gates ran beside them):
| Measurement (same bundle, `-O1`) | new | HEAD |
|---|---|---|
| 4 runs, order HEAD, new, new, HEAD (`GetProcessTimes`) | 736.2, 756.2 s | 674.1, 684.3 s (new +9.2 % min, +9.9 % mean) |
| `--time-passes`, back to back, new first: typeck / own / build | 602.6 / 40.5 / 84.4 s | 606.8 / 44.5 / 91.4 s (new about 2 % less) |
| `--time-passes`: `time-build: mir_build`, which contains the hunk | 8.0 s | 8.7 s |

`typeck`, the same source in every run, took 512.6 s (instrumented run), 602.6 s and 606.8 s. So the +9 % of the first series is taken to be load drift
(both new runs were in the middle of the series); the direct measurement does not depend on load in that way.

### Programs `build` accepted before and refuses now
Sweep: `build -O0` of every `.ax`/`.ax.in` with `fn main` and every `axiom.toml` directory under `tests/` (without `tests/selfhost`) and `examples/`, 3792 programs,
new compiler; each refused one (934) rebuilt with HEAD's compiler and compared by exit code and diagnostic codes. Only two differ, both refusal fixtures of this task.
`compiler/` and the std it uses build (fixed point).

Programs outside the repository, from probes:
| Program | HEAD build | HEAD run | new build |
|---|---|---|---|
| `_workspaces/parked/T558a-round2/probes/limit_default_body_closure.ax` (closure passes a bare `T: Copy`, called twice) | builds | `AX_MOVE_USE_AFTER_MOVE` | `AX_MOVE_USE_AFTER_MOVE` (known, ADR-0067 D6, T599) |
| default body moves `u.v` of `H<R>` twice, or `H<T>` with `T = R` | builds, drops twice | refuses | refuses |

No program was found that `run` accepts and the new `build` refuses.

## Spec deviations
none

## Follow-ups
- `build` accepts, `run` refuses (already at HEAD, unchanged here): a default method `go<T>(t: T)` with `T = i32` that uses `t` twice, also as `u.v` of `H<T>`, also
  `default_body_bare_param_ok.ax` (`T: Copy`). `build` checks the substituted instance (`i32` is `Copy`), `run` does not. Without a `Copy` bound the program should
  be refused by both (T591); with the bound both should accept (T599).
- A default method of a generic trait (`trait G<T> { fn go(self: view<Self>, u: H<T>) {...} } impl G<i32> for S {}`) does not type-check at the call:
  `AX_TYPE_MISMATCH`, at HEAD too.

## Files changed
- compiler/driver/pipeline.ax
- tests/ui/instance_move_check/default_body_twice_build_err.test
- tests/ui/instance_move_check/default_body_twice_low_memory_err.test
- tests/ui/instance_move_check/default_body_twice_run_err.test
- tests/ui/instance_move_check/generic_method_twice_build_err.test
- tests/ui/instance_move_check/tuple_member_twice_build_err.test
- tests/ui/instance_move_check/fixtures/default_body_twice.ax.in
- tests/ui/instance_move_check/fixtures/generic_method_twice.ax.in
- tests/ui/instance_move_check/fixtures/tuple_member_twice.ax.in
- tests/run/instance_move_check/default_bodies.ax
- tests/run/instance_move_check/generic_instances.ax
- tests/run/instance_move_check/copy_instance_twice.ax
- tests/run/instance_move_check/copy_param_twice_build_O0.test
- tests/run/instance_move_check/copy_param_twice_build_O1.test
- tests/run/instance_move_check/fixtures/copy_param_twice.ax.in

STATUS: COMPLETE round=0
