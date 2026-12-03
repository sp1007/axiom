# T501b QA — oracle binds item-scope dynamic `@addr` statics at module initialisation (invalid_fixed_addr)

## Round 0

Gate model: sonnet. Everything built/tested inside `build-snap-T501b/` (HEAD b1018c2 + T501b's change set; `build/axiomc2.exe` there). The main tree was neither built nor tested.

### Checks and evidence

1. `taskctl.py changes T501b`: stages exactly `_workspaces/reports/T501b-report.md`, `compiler/interp/interp.ax`, `compiler/interp/value.ax`, `tests/run/unsafe/oracle_ub/item_dynamic_addr_{inside,outside}_object.ax`; no REFUSED line (the only "ignored line" is the `STATUS:` line of the report). `cmp` of the 4 files main tree vs snapshot: identical. `bootstrap/axiom0` untouched (axiom0 freeze OK).
2. Snapshot content: `compiler/interp/{interp,value}.ax` carry the change; the 7 selfhost bundles regenerated from them are present (working-tree changes in the snapshot, i.e. selected by taskgate as changed tests). `axiomc2.exe` (12:14) is newer than the sources (11:58).
3. `python tools/taskgate.py --task T501b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2` (inside the snapshot, cache enabled with verification sampling, 3206 s):

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 2 | 4 | 4 | 0 | 0 | 0 | 0 |
| affected | 407 | 936 | 935 | 0 | 0 | 1 | 133 |
| smoke | 35 | 56 | 56 | 0 | 0 | 0 | 13 |
| total (dedup) | 441 | 989 | 988 | 0 | 0 | 1 | 143 |

   Derivation (printed by taskgate): `compiler/interp` map row -> `tests/conformance/p11`, `tests/run/async`, `tests/run/unsafe`, `tests/std/async`, `tests/ui/async`, ... plus grep-derived ids; selfhost groups driver / interp / interp_opt / obj_link_driver (all four `bundles_current.test` and the 7 changed `qa_*` bundle tests, incl. the 6 ids the engineer's gate had deferred) all PASS. UNMATCHED: none; UNRESOLVED / MAP-NOTE / DEFERRED: none. Cache: mismatch none, rejected {}, 20 of 89 hits re-verified fresh. Baseline OK, failing ids none, archcheck 252 files / 0 violations, smoke-check OK, `WEAK-NATIVE: 0 in the task's own/changed tests` (13 elsewhere, unchanged tests). Final line `TOTAL 989 PASS 988 FAIL 0 SKIP 0 XFAIL 1`; the XFAIL is a pre-existing tracked entry.
4. Extra, no cache (`axtest --no-cache -j 2 conformance/p13 run/unsafe`): `TOTAL 275 PASS 274 FAIL 0 SKIP 0 XFAIL 1` (p13 E13.1 suite + whole `run/unsafe` incl. `oracle_ub`, `addr_native`, `fnptr_coercion`), `WEAK-NATIVE 0`.
5. Acceptance criteria:
   - `item_dynamic_addr_outside_object.ax` (interp-only oracle-UB test, exit 125, stderr contains `AX_UNSAFE_INTERP_UB` + `invalid fixed address`): PASS. My pin test (below) proves `data.ub_kind = "invalid_fixed_addr"` and that `main` never ran (empty stdout).
   - `item_dynamic_addr_inside_object.ax`: PASS in interp, native and native-O1 with exact `stdout:`.
   - existing `run/unsafe/oracle_ub`, `addr_native`, `conformance/p11`: PASS (steps 3 and 4).
6. **Native-evidence (4a):** the inside-object test's native legs compare an exact `stdout: 20 7 1 1 21\n`. Spot proof in the snapshot only: changed the expectation to `... 22` -> `FAIL ... [interp]`, `FAIL ... [native]`, `FAIL ... [native-O1]` each "stdout differs at byte 10 (… actual 1 1 21)"; restored and `cmp`-verified. Same kind of mutation on my `qa_item_dynamic_addr_misaligned.ax` (offset `+1` -> `+8`) gives `FAIL [interp]: exit code 0, expected 125`, so the empty `stdout:` / `exit:` directives are live. The outside-object test is interp-only with an accepted reason (`oracle-only check`, same as the other `oracle_ub` UB tests); native behaviour is unchanged and out of scope. The t134 canaries are inside the full suite parts the gate selected (smoke `selfhost/intrinsics/qa_unreachable_abort.ax` PASS).
7. **Scrutiny points from the request**
   - *Bind runs once, cannot run twice or be skipped.* `interp_bind_item_placements` is called from `eval_call_into` guarded by `!ctx.is_comptime && ctx.call_depth == 0 && !ctx.item_placements_bound`, and the flag is set to true before the call, so the nested `eval_call(src)` for the hidden address function cannot re-enter it and any later depth-0 entry (`axiomc test` functions, scheduler) skips it. Entry points: `interp_run_with_ctx` and `session_run_interp_with_args` (`compiler/interp_opt/session.ax`) both reach `eval_call_into`, verified by the engineer and by the passing `run --interp` tests (selfhost `qa_driver_full_interp`, `qa_interp_opt_interp` pass). Comptime/const-eval uses its own context (`interp.ax:9238`, `session.ax:611` set `is_comptime = true`), which is skipped by the guard; a failing bind returns before `main` runs (exit 125, "main reached" absent). Thread program: the bind runs before the `program_uses_host_threads` branch, so the hidden address function itself goes through `sched_run_main`, then `main` does again; my threads test (interp + native + O1) passes with exact stdout, so this is benign.
   - *Valid out-of-object address now mapped at bind time.* Matches AXS-UNS-025 item 2 (the oracle maps every `@addr(A)` region `[A, A+size)` on demand in `FixedAddrMap`; an unmapped valid address previously failed with `invalid provenance` at first access, now it is mapped like the block-scope form). ADR-0001 / AXS-UNS-024 rule 3 (verify `A != 0` and alignment when the address is bound) is what the bind enforces. Consistent with the block-scope path (`interp_check_int_to_ptr` slot_bind branch).
   - *Refactored helper has no behaviour change.* Read the diff: `interp_addr_is_known` is the previous alloc / host-bytes / fixed-region scan verbatim, with `partial_fixed` returned through a `mut_view<bool>`; `interp_check_int_to_ptr` computes `known`/`partial_fixed` through it and keeps all later logic. Covered by `run/unsafe/oracle_ub/ub_forged_*`, `ub_fixed_addr_*`, `roundtrip_*`, p11/p13 (all PASS).
8. Spec/scope: no new diagnostic code (`INTERP_MSG_UB_INVALID_FIXED_ADDR` existed); no `bootstrap/axiom0` change; files edited are the task's `locks:` (`interp.ax`, `value.ax`) and `paths:`; no shared-file edits (axtest.py, CMake, pipeline.c...). No `BOOTSTRAP-SHORTCUT`.

### Adversarial tests added (boundary cross-check, step 5)

All in `tests/run/unsafe/oracle_ub/`, copied by hand into the snapshot (see Notes), all PASS (`axtest --no-cache -j 2`, 13 results):
- `qa_item_dynamic_addr_misaligned.ax` — `u32` overlay at `static_addr(BUF)+1` (inside a live object, misaligned): `invalid_fixed_addr` at bind, exit 125, empty stdout (interp only, oracle-only check).
- `qa_item_dynamic_addr_null.ax` — address evaluating to 0: same.
- `qa_item_dynamic_addr_chain.ax` — overlay whose expression is `static_addr(FIRST) + 4` (overlay on overlay): interp + native + native-O1, exact stdout.
- `qa_item_dynamic_addr_threads.ax` — thread spawn/join + item overlay written by the spawned thread: interp + native + native-O1, exact stdout (covers the `sched_run_main` path).
- `pin_item_dynamic_addr_invalid_fixed_addr.test` — `run --interp --json` on the outside-object test: exit 125, empty stdout, `"code":"AX_UNSAFE_INTERP_UB"`, `"data":{"ub_kind":"invalid_fixed_addr"}`.

Manual probes (not committed): forward reference (`EARLY` expression uses `static_addr(LATE)` declared later) yields the right value in interp and run, so bind order is not observable.

### Findings

None blocking.

### Notes / Follow-ups (not FAIL)

- N1 (spec nuance): the bind accepts an overlay that *starts* inside a live object but extends past its end (probe: `[3]u32` BUF with `u64` overlay at `+8`; bind passes, the first access reports `out-of-bounds pointer access`). This is the same as the block-scope form and the `int_to_ptr` path (`known && !partial_fixed`), and AXS-UNS-024 rule 3 only requires non-zero + alignment at bind, so it is consistent; the architect may want to say in SPEC-50 whether an overhanging overlay must be `invalid_fixed_addr` at bind.
- N2 (harness): `taskctl snapshot` skips lock-only files, so a refresh would drop the hand-copied `compiler/interp/{interp,value}.ax` from the snapshot. For that reason I did not re-run `taskctl.py snapshot T501b` after adding tests; I copied my 5 tests into the snapshot by hand and ran them there. `taskctl accept` regenerates the bundles from HEAD + the change set and `--check`s them itself (the 4 `bundles_current.test` PASS here with the engineer's hand-regenerated bundles).
- N3 (hygiene): the engineer's `item_dynamic_addr_outside_object.ax` only matches the message text; the `ub_kind` and "main not run" are pinned by my `.test` above.
- N4 (architect, from the engineer report): `session_run_interp_with_args` duplicates the interp entry instead of calling `interp_run_with_ctx`; the hook in `eval_call_into` covers both for now.

### Files changed
- tests/run/unsafe/oracle_ub/qa_item_dynamic_addr_misaligned.ax
- tests/run/unsafe/oracle_ub/qa_item_dynamic_addr_null.ax
- tests/run/unsafe/oracle_ub/qa_item_dynamic_addr_chain.ax
- tests/run/unsafe/oracle_ub/qa_item_dynamic_addr_threads.ax
- tests/run/unsafe/oracle_ub/pin_item_dynamic_addr_invalid_fixed_addr.test
- _workspaces/reports/T501b-qa.md

VERDICT: PASS round=0
