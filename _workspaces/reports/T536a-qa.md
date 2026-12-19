# T536a QA

## Round 0

Gate run in `build-snap-T536a` (HEAD 768f6cb4 plus the T536a change set and the QA tests below). The compiler under test is `build-snap-T536a/build/axiomc2.exe`, sha256 d1ecc02a... The HEAD reference compiler was built separately (see below).

### Change set (`taskctl.py changes T536a`)
- Staged: `compiler/mir/async_lower.ax`, `compiler/mir/drop.ax`, 6 engineer tests, the report and the task file.
- One REFUSED line: `compiler/interp/interp.ax`. The orchestrator marked it as known. `git diff compiler/interp/interp.ax` shows only T557 reflect work: 2 `use compiler.interp.exec.reflect.*` lines and a `@reflect_intrinsic` dispatch in `eval_call_into`. None of it relates to async or drop. The snapshot does not contain the file (`skip 1 unlisted changed file ... locks only`), and every test below passes without it. Not a finding. Accept with `--allow-unlisted`.
- No other REFUSED line. The task does not edit any shared file (`tools/axtest.py`, CMake, CI, `diag/codes.def`, `driver/pipeline.*`). There are no new diagnostics. Nothing under `bootstrap/`.

### Build / fixed point
- `python tools/build_axiomc.py --out build` re-run in the snapshot: every stage was REUSED against the input manifests, `BUILD-AXIOMC OK` sha256 d1ecc02adc9c65e5. The engineer's log (`_workspaces/T536a_build2.log`) shows `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == d1ecc02a...` [seeded B==C], `STAGE0-GUARD OK`. The snapshot sources are byte-identical to the main-tree `async_lower.ax` and `drop.ax` (`cmp`).

### Per-task gate (`tools/taskgate.py`)
Command: `python tools/taskgate.py --task T536a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T536a.json`, exit 0.
- 506 ids planned (own 11, affected 472, smoke 36), 18 under selfhost/. Result `TOTAL 955 PASS 953 FAIL 0 SKIP 2 XFAIL 0`. The 2 SKIPs are `requires axiom0-internal` (`mir/build/ice_unhandled.test`, `selfhost/drop/drop_oracle.test`).
- Affected-set derivation: `map compiler/mir -> tests/mir, tests/selfhost/{mir,drop}, tests/conformance/p13/e13_1_unsafe_ffi_addr, run/drop, run/unsafe, run/closure, verify/drop, verify/own`, plus a generator check of every bundle that embeds `compiler.mir.drop`. Unmatched changed files: none. UNRESOLVED: none. 18 heavy selfhost ids DEFERRED to the periodic full run (listed in the JSON). Cache: miss 202, stored 188, mismatch none.
- Groups: mir 169, run 191, selfhost 18 (`selfhost/mir/qa_mir_builder_and_drop.ax`, `qa_mir_text_roundtrip.ax`, `selfhost/drop/qa_drop_all.ax`, `qa_hermetic_prelude_invariants.test`, all `bundles_current`), verify 29, ui 31, conformance 28, std 12, plus smoke.
- Smoke seed 42550642, 36 ids, one per top-level group. Includes `run/str/hello.ax` (Xin chào thế giới), the compile-fail test `ui/typeck/type_unknown.ax` and the diff test `diff/002-arithmetic.ax`.
- `archcheck: 279 files scanned, 0 violations`. smoke-check OK.
- `MEMGATE PASS` (corpus small, milestone M0): b1_hello_O0/O1 +0.0 %, b2_json_fmt_O1 arenas +0.9 % / rss +0.8 %, b3 +0.0 %, b4 +0.0 %.
- `BASELINE OK`, failing ids: none. WEAK-NATIVE 0 in the task's own/changed tests (19 in the run, none of them task tests).

### Extra affected groups (required by the orchestrator, not derived by taskgate)
The taskgate map selects none of `std/async/**` (except the own tests), `run/async*`, `run/catch_unwind*`, `conformance/p11/e11_4_async`, `e11_5_executors` or `conformance/p13/e13_5_panic_unwinding`. I ran them separately, after refreshing the snapshot with all QA tests:
`python tools/axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --filter std/async/ --filter run/async --filter run/catch_unwind --filter conformance/p13/e13_5_panic_unwinding --filter conformance/p11/e11_5_executors --filter conformance/p11/e11_4_async --json`
-> `TOTAL 739 PASS 739 FAIL 0 SKIP 0 XFAIL 0`, WEAK-NATIVE 0, BASELINE OK. Counts:

| group | results |
|---|---|
| e11_4_async | 36 |
| e11_5_executors | 28 |
| e13_5_panic_unwinding | 74 |
| run/async/** | 262 total, incl. drop_flags_across_await 18, await_operand_drop 18, oracle_cancel_drop 46 |
| run/async_guard_across_await | 15 |
| run/catch_unwind_{box,host_intrinsic,threads} | 116 |
| std/async/** | 238, incl. panic_after_await 36 and panic_capture 12 |

### Acceptance criteria
1. Repro and neighbours: all 6 engineer tests pass in interp, native and native-O1 with exact `// stdout:` (exit 0 is implied by the default), WEAK-NATIVE 0.
   - Negative control: every one of the 11 test files fails at HEAD. With a HEAD-built compiler (below), `std/async/panic_after_await/` gives `TOTAL 33 PASS 2 FAIL 31`. The 2 HEAD passes are the native legs of `qa_subfuture_poll_panics`: native already treated the placeholder as resume, while interp printed `msg=entered unreachable code`, which matches the report's root cause 2. `qa_repoll_after_panic` fails at HEAD too, 3/3.
   - Mutation proof, in the snapshot only: I swapped `drop after-await` and `drop across-await` in the `// stdout:` of `async_fn_panic_after_await.ax` and ran `axtest.py --compiler build/axiomc2.exe -j 2 --no-cache --filter std/async/panic_after_await/async_fn_panic_after_await`. Result `TOTAL 3 PASS 0 FAIL 3`: interp, native and native-O1 all report `stdout differs at byte 59`. The file was restored and `cmp` confirms it matches the main tree.
2. `tests/std/async/**`, `tests/run/async*`, e13_5 and the selfhost groups that bundle `compiler/mir` pass: see the tables above.
3. Gate scope: done, failing ids ⊆ baseline (none), FIXED-POINT (O1) OK.
4. The report has a root cause and an exact `## Files changed`. The engineer's file list is accurate; the QA tests are listed below.

### Design review (both sides of the seam)
- Cleanup chain in a lowered `poll` (`drop.ax` step 4b, `!body.async_lowered` removed): the chain is wired to every call, assert or drop whose unwind edge is 0. The tag is `STATE_PANICKED` in every block that runs original code: it is set at `bb_unpack_0` and at `bb_ready_k` (`async_lower.ax` §8.4 step 3) before the restored code runs. So the chain drops the frame locals and the future's drop glue drops nothing afterwards. Proven by every test's tail: no extra `drop` after `worker=panicked`.
- Sub-future poll (`bb_poll_k`): its unwind edge is the builder's placeholder, now `MIR_CLEANUP_RESUME` (marked only if `is_cleanup && kind == UNREACHABLE`). Step 4b leaves non-zero edges alone, so the frame chain is never entered while the live locals sit in the state. `drop_async_is_subfuture_poll` is defensive only, as the report says. There is no double drop: the per-state glue drops the sub-future and the live locals once (`qa_subfuture_poll_panics`: `fuse drop` once, `drop held`, `drop first`). In the nested case the inner state machine drops its own locals first, through its own unwind, and is then in `STATE_PANICKED` (`nested_async_fn_panic`).
- `bb_ready_k` drop of a completed sub-future: `drop_unwind` is now 0, so step 4b sends it to the chain. The live locals have already been restored there and the tag is PANICKED. Checked by `qa_subfuture_drop_panics`: the sub-future's `Drop` panics, `held` is dropped exactly once, and the payload is `bomb`.
- Suspend path: the saves (`(*_1).f = move _v`), the tag store and the `goto bb_poll_k` are plain statements, so no unwind edge lies between saving a local and the RESUME-marked call. `bb_pend_k` returns with no call.
- Drop flags of conditionally moved locals:
  - A state-kept flag that is moved on the taken path is not dropped again (`qa_cond_moved_taken` `maybe`). The not-taken case is covered by the engineer's `moved_out_before_await`.
  - A poll-frame flag after the await (`late`, moved) is not dropped again.
  - `bb_invalid` (assert "polling a completed Future state machine") is now also wired to the chain. Re-polling a future in `STATE_PANICKED` or `STATE_RETURNED` panics again without dropping anything, including the state-kept-flag local (`qa_repoll_after_panic`, manual polls under `catch_unwind`).
- Locals with drop glue that are never read after the await are still kept across it and dropped once, in reverse declaration order (`qa_unused_after_await`). A per-iteration local in a loop with an await is dropped once per iteration and once by the unwind (`qa_loop_await_panic`).
- Abort mode (`--panic abort`), comparing binaries: I built a HEAD reference compiler from a clean worktree of 768f6cb4 (`build-head-T536a`). Its bundle was compiled by the snapshot axiomc2 with `build axiomc_bundle_head.ax -O1 --stack-reserve 67108864`, rc 0. I then compiled 46 async programs with both compilers at `--panic abort` -O0 and -O1: all of e11_4_async, all of e11_5_executors, the first 15 of run/async and the 11 panic_after_await tests.
  - 73 builds are byte-identical, 18 are compile-fail ui tests that fail on both compilers, and 1 differs: `box_across_await.ax` -O0.
  - That difference is pre-existing non-determinism, not T536a. Six repeated builds with each compiler produce the same two variants (`ed735096...` and `0bc82225...`, `.text` 0x27ba6 vs 0x27b96) from HEAD and from T536a alike. Run outputs are identical (stdout `boxed 7\nresumed\n`, exit 101).
  - Abort-mode behaviour is also covered by the 739-run above (e11_5 and run/async default to abort; `qa_sched_abort_mode_*` passed).
- Spec: matches SPEC-34 AXS-EXEC-007 item 2 and SPEC-54 drop-on-unwind (reverse declaration order, exactly once, the future ends in `STATE_PANICKED`). No silent semantic choice: the sub-future-panic order (outer glue after inner unwind) is documented in the report and in the test comments. No BOOTSTRAP-SHORTCUT.

### Findings
None that block. Notes:
- N1 (style): `drop_async_is_subfuture_poll` is dead code while the builder always creates a placeholder. The report says so, and it is acceptable as a guard.

### Follow-ups (for the architect; none caused by T536a)
- F1, pre-existing: native codegen is non-deterministic. `axiomc2 build --panic abort -O0 tests/std/async/panic_after_await/box_across_await.ax` gives two different `.exe` files across identical runs, with `.text` sizes 0x27ba6 and 0x27b96. This happens with the HEAD compiler too. It violates the determinism rule; it probably comes from hash or address ordering in a backend or MIR pass. Repro: build the file 6 times and compare sha256.
- F2, taskgate affected map: for changes to `compiler/mir/async_lower.ax` and `compiler/mir/drop.ax`, `tools/affected_map.txt` selects no async or catch_unwind runtime tests (`std/async`, `run/async*`, `run/catch_unwind*`, `conformance/p11/e11_4_async`, `e11_5_executors`, `conformance/p13/e13_5_panic_unwinding`). They had to be run by hand. Suggest adding `compiler/mir/async_lower -> run/async, std/async, conformance/p11` and `compiler/mir/drop -> run/catch_unwind, conformance/p13/e13_5_panic_unwinding` rows.

## Files changed
- tests/std/async/panic_after_await/qa_cond_moved_taken.ax
- tests/std/async/panic_after_await/qa_loop_await_panic.ax
- tests/std/async/panic_after_await/qa_subfuture_drop_panics.ax
- tests/std/async/panic_after_await/qa_subfuture_poll_panics.ax
- tests/std/async/panic_after_await/qa_unused_after_await.ax
- tests/std/async/panic_after_await/qa_repoll_after_panic.ax
- _workspaces/reports/T536a-qa.md

VERDICT: PASS round=0
