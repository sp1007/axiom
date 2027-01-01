# T408a report round 2

## What changed
- `interp_classify_thread_fn` no longer reads the function name. Simulated
  threads are requested explicitly by the test file: `@oracle_thread(n)`
  (n in 0..14) marks a litmus thread body, `@oracle_seed` / `@oracle_join`
  mark the seed/join stubs (the two 15-character names `oracle_set_seed` /
  `oracle_join_all` are gone as a rule; the stub functions keep their names
  but only the attribute matters). Ordinary functions run in call order
  whatever they are called, in `axiomc run`, comptime and the scheduler path.
- All `e11_2_atomics` litmus thread bodies and seed/join stubs carry the
  attributes with the same thread ids the name rule gave them.
- New test `tests/run/interp_call_order/names_are_not_threads.ax`: every
  prefix of the old rule (`thread`, `worker`, `producer`, `consumer`,
  `writer`, `reader`, `t0`, `t1`, `t7_`), one argument, results, recursion,
  calls in a loop and in a closure, interp + native.

## Other name-based behaviour found (survey)
- `compiler/interp/exec/intrinsics.ax`: core intrinsic names
  (`assert`, `unreachable`, `panic`, saturating/rotate/zeros/ones/swap/
  reverse ops, `catch_unwind`/`resume_unwind`) — only reached when the
  function carries `@intrinsic` or `@lang(...)` (`func_has_intrinsic_attr`),
  i.e. std items by attribute, not user functions by name. Fine.
- `compiler/interp/oracle.ax`: host intrinsic names (`thread_spawn`, aio_*,
  heap_*, env/fs/time) — same `@intrinsic`/`@lang` gate. Fine.
- `compiler/interp/exec/stmt.ax`: interior-mutable wrapper struct names
  (`UnsafeCell*`, `Atomic*`, `Volatile*`, `Mmio*`) recognised by type name
  prefix (BOOTSTRAP-SHORTCUT T505, until lang items). This is a type name,
  not a function name; a user struct named `AtomicFoo` would be treated as
  interior-mutable by the capture checker. Not changed here (outside the
  thread rule); listed for the architect.
- `compiler/interp_opt`, `compiler/types`, `compiler/mir`, `compiler/own`:
  no thread/name-prefix behaviour found (grep for the old prefixes and
  name-equality helpers).

## Verification (snapshot build-snap-T408a, Linux, -j 2)
- Stage-2 compiler built from the snapshot (SEED-A OK, STAGE2 OK);
  stage-3/fixed-point not finished (build timed out under parallel load).
- `names.ax` interp: `head body tail sum 3`; `race.ax` interp: `3`, exit 0.
- Targeted `e11_2_atomics interp_call_order` --no-cache: TOTAL 35 PASS 35
  FAIL 0 SKIP 0, WEAK-NATIVE 0. Planted races in e11_2 still reported
  (oracle_race_* pass with exit 125 expectation).
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 1.
- `axiom0_parse_check --root build-snap-T408a`: OK.
- Renaming test (200 fuzz_native programs, mix_ renamed to old-rule
  prefixes, interp output compared): not finished — timed out at 850s under
  parallel load before printing a count. Not verified.
- Full run/ui/conformance: not run (QA gate).

## Round 1
Paths extended with `tests/run/concurrency/atomics_oracle`; all thread
bodies there now carry `@oracle_thread(n)` with the same ids the name rule
gave them, and the seed/join stubs carry `@oracle_seed`/`@oracle_join`.
No expectation was weakened. Verification (snapshot build-snap-T408a,
stage-2 compiler, Linux -j 2): targeted `e11_2_atomics interp_call_order
atomics_oracle` --no-cache TOTAL 47 PASS 47 FAIL 0 SKIP 0 WEAK-NATIVE 0
(planted races still reported); smoke TOTAL 56 PASS 51 FAIL 0 SKIP 5
windows-only; `axiom0_parse_check` OK. Not verified: renaming fuzz 200,
full run/ui/conformance, fixed-point (QA gate / parallel load).

## Files changed
- compiler/interp/exec/sched.ax
- tests/conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax
- tests/conformance/p11/e11_2_atomics/litmus_cas_retry_and_aba.ax
- tests/conformance/p11/e11_2_atomics/litmus_lb_and_coherence.ax
- tests/conformance/p11/e11_2_atomics/litmus_mp_acquire_release_and_fences.ax
- tests/conformance/p11/e11_2_atomics/litmus_rmw_counter_wrapping_and_spinlock.ax
- tests/conformance/p11/e11_2_atomics/litmus_sb_seq_cst.ax
- tests/conformance/p11/e11_2_atomics/oracle_race_mixed_atomic_ordinary_ub.ax
- tests/conformance/p11/e11_2_atomics/oracle_race_mp_relaxed_ub.ax
- tests/conformance/p11/e11_2_atomics/qa_signed_cas_const_ptr_and_sb_relaxed.ax
- tests/conformance/p11/e11_2_atomics/qa_struct_subword_atomic_ptrs_litmus.ax
- tests/run/interp_call_order/names_are_not_threads.ax
- tests/run/concurrency/atomics_oracle/atomics_oracle_litmus.ax
- tests/run/concurrency/atomics_oracle/qa_oracle_coherence_and_seed.ax
- tests/run/concurrency/atomics_oracle/race_mixed_atomic_ordinary.ax
- tests/run/concurrency/atomics_oracle/race_ordinary_unsync.ax
- tests/run/unsafe/oracle_ub/qa_ub_data_race.ax
- _workspaces/reports/T408a-report.md

## Round 2
Paths extended with `tests/run/unsafe/oracle_ub`; `qa_ub_data_race.ax`
thread bodies now carry `@oracle_thread(0)`/`@oracle_thread(1)`, no
expectation weakened (exit 125 race still reported). Verification
(snapshot build-snap-T408a, Linux -j 2, stage-3 compiler):
targeted `e11_2_atomics interp_call_order atomics_oracle oracle_ub`
--no-cache TOTAL 212 PASS 196 FAIL 0 SKIP 16 windows-only WEAK-NATIVE 0;
smoke TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only; archcheck 534 clean;
`axiom0_parse_check` OK; renaming fuzz: 200 fuzz_native programs
(seeds 1..200), function names renamed to old-rule prefixes
(writer_/reader_/worker_/thread_/producer_/consumer_/t1_/t0_), interp
output/exit/stderr identical to neutral names, 0 diffs;
FIXED-POINT (O1) OK sha256 cafaf74800d11c60 (axiomc2 == axiomc3,
--low-memory stage 3). Not verified: full run/ui/conformance (QA gate),
Windows leg / `axiom0 build` bundle (CI decides).

STATUS: COMPLETE round=2
