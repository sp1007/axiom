# T501d QA gate

## Round 0

Snapshot `build-snap-T501d` (HEAD 5b7e129 + T501d change set; `build/axiomc2.exe` present, bundles regenerated). The main tree was not built or tested.
The five task files (`compiler/interp/interp.ax`, `compiler/interp/value.ax`, the three tests) are byte-identical (`cmp`) between the main tree and the snapshot.

### Checks performed

1. **Change set** (`taskctl.py changes T501d`): stages the report, the two `locks:` files and the three `paths:` tests. There is no `REFUSED` line, and no file outside the task's `paths:`/`locks:`. Bundles are not listed.
2. **Code review of the diff.**
   - `InterpCtx.fn_placed` / `_count` / `_cap` is an arena array of `(addr, symbol)` pairs, zero-initialised in `interp_ctx_init`.
   - `interp_bind_item_placements` gets a second pass over `HIR_ITEM_FN` items with a hidden `addr_src` function. It runs `eval_call` once per function and records `(A, symbol)`. The first record per address wins, and `A == 0` is not recorded.
   - `interp_fn_code_addr` and `interp_fn_from_code_addr` consult the table first and otherwise take the unchanged constant-placement or synthetic `.text` path.
   - Constant placements and ordinary functions: with `fn_placed_count == 0` both lookups fall through to the old code. The plain function-pointer identity checks in the existing tests (`plain=1,1`, `pl as usize == fn_addr(foo)`) still pass, and so do the 477 + 1010 tests below.
3. **Acceptance criteria**
   - `static_addr_fn_ptr_identity.ax` has no `xfail:`, uses `modes: interp native` and has an exact `stdout:`. PASS in interp, native and native-O1 (taskgate `own`: 9/9 results PASS).
   - `static_addr_fn_ptr_call.ax` and `req_owner_008_dynamic_addr_fn.ax` assert `(p as usize) == static_addr(S) + off` and a call through the pointer. They PASS in all three legs. The "not part of the contract" comments are removed.
   - `tests/run/unsafe`, `conformance/p13`, `conformance/p11`: see the run below.
4. **Native evidence (4a).**
   - Every touched or added test compares `stdout:` exactly, so there is no exit-0-only test. `WEAK-NATIVE: 0` in the task's own and changed tests.
   - Mutation proof, in the snapshot only and restored (`cmp` against the main tree OK). In `static_addr_fn_ptr_call.ax` I changed `static_addr(ANCHOR) + 0x40usize` to `+ 0x48usize`. Command: `axtest ... --no-cache -j 1 static_addr_fn_ptr_call`. Result: FAIL in interp, native and native-O1 (`static_rel=0,0,105` vs expected `1,1,105`), so the new identity and pointer assertions are live in all three legs.
   - By hand: the touched tests print the same bytes in interp and native, which is what `stdout:` in `modes: interp native` enforces.
5. **Boundary cross-check (my own test).**
   - Added `tests/run/unsafe/addr_native/dynamic_fn/qa_t501d_ptr_roundtrip.ax` (`modes: interp native`, exact stdout). It covers:
     - two `static_addr(S)+off` functions with distinct pointer values and each call reaching its own function;
     - pointers stored in a struct and passed to a callee;
     - a `fn_addr(foo)+off` function next to them;
     - a chain `fn_addr(prev)+off` of placed functions, also as pointer values and calls;
     - an ordinary function pointer, which is not placed.
   - PASS in interp, native and native-O1.
   - Probe 1: a forward reference `@addr(fn_addr(later) + 0x40)` to a `static_addr`-based `later` is rejected at compile time with `AX_CONST_OVERFLOW` (odd code). `typeck` is not in T501d's change set, so this is pre-existing. See follow-up F2.
   - Probe 2 (see note N1): an address expression that overflows `usize`. Not added to the tree because it exposes a divergence.
6. **Spec check.**
   - SPEC-50 AXS-UNS-024/025 are satisfied for the valid-program cases. AXS-UNS-025 rule 1 holds for the pointer value, and the oracle matches native.
   - No new diagnostics. No `BOOTSTRAP-SHORTCUT`. No C changed, so the R7 scope check does not apply.
   - Shared-file check: only the two locked files and the task's own tests were edited.
7. **taskgate** (inside the snapshot): `python tools/taskgate.py --task T501d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T501d.json`.
   - Exit 0, `TOTAL 1010 PASS 1010 FAIL 0 SKIP 0 XFAIL 0`, failing ids none, `BASELINE OK`.
   - `archcheck`: 252 files, 0 violations. Smoke-check OK.
   - `WEAK-NATIVE: 13 in the run; 0 in the task's own/changed tests`.
   - Cache: 143 hits, 20 verification samples, mismatch none.
   - Parts: own 3 ids / 9 results, affected 414 ids, smoke 34 ids, 448 ids after dedup.
   - Affected-set derivation: the `compiler/interp` map row gives `tests/conformance/p11`, `tests/run/async`, `run/unsafe` and the selfhost interp, interp_opt, driver and obj_link_driver groups, plus the changed test files. `UNMATCHED` is none. The only no-op is the report file.
   - Smoke seed 422416230, always-included cases ran (`run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`), one test per top-level group.
8. **Explicit groups requested by the orchestrator** (the taskgate selected only a subset of them): `axtest --gate -j 2 --baseline ... run/unsafe/ conformance/p13/ conformance/p11/ selfhost/interp/ selfhost/interp_opt/`.
   - `TOTAL 477 PASS 477 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, `WEAK-NATIVE 0`, exit 0.
   - This includes `selfhost/interp/bundles_current.test`, `selfhost/interp/qa_interp_all.ax` and `selfhost/interp_opt/*`. The driver and obj_link_driver `bundles_current` tests also ran inside the taskgate.
9. **`no_typed_load_of_fresh_alloc.test`.** PASS in the explicit group run and alone (`--no-cache -j 1`), so the impl's timeout claim (timeout under load only) is consistent. It is not in `baseline-failures.txt` and no longer fails.
10. **Dynamic fn whose address expression panics.**
    - Observed in the snapshot with `@addr(static_addr(ANCHOR) + 0xFFFF_FFFF_FFFF_FFF0) unsafe fn bad()`. The panic is deterministic: `panic: arithmetic overflow`, exit 101.
    - It is raised in the module initialiser, before `main`. For a used fn, `main`'s earlier `print("before\n")` is therefore not printed in interp, while native prints it and panics at the use site. For an unused fn, interp panics and native runs normally. See note N1.
    - A zero address is not recorded. A duplicate address keeps the first entry. A failure inside the pass aborts like a failed static bind.

### Findings

None blocking.

### Notes and follow-ups (for the architect)

- **N1 (oracle/native divergence, erroneous programs only).**
  - The oracle now evaluates every dynamic `@addr(E) fn` expression eagerly at module initialisation. Native evaluates it lazily at the use site, so a panicking `E` (for example `usize` overflow) differs observably.
  - Repro: a `static_addr(ANCHOR) + 0xFFFF_FFFF_FFFF_FFF0` placed fn that is never used. Interp exits 101 and native exits 0 with its output. If it is used after a `print`, interp prints nothing and native prints the line before panicking.
  - It affects only programs whose placement expression already panics. SPEC-50 AXS-UNS-024 rule 2 sanctions module-initialiser evaluation for statics but does not say when a fn address expression is evaluated.
  - Suggested architect action: pin the rule for fns (eager or lazy) in SPEC-50, or make the oracle swallow and defer the failure to first use. I did not turn this into a FAIL because both sides panic identically, the program was erroneous anyway, and the report documents the eager choice.
  - Not committed as a test, since it would fail.
- **F2 (pre-existing, `typeck`).** `@addr(fn_addr(later) + 0x40)` where `later` is `@addr(static_addr(S) + off)` is rejected with `AX_CONST_OVERFLOW` at the attribute. The code and position look wrong. Either the chain should be accepted, as the `fn_addr(foo)`-based chains are, or the diagnostic should be a placement error.
- **N3.** The pair table is scanned linearly in `interp_fn_code_addr`. It is empty in ordinary programs, so this is a performance non-issue.
- Housekeeping: the temporary logs `_qa_T501d_taskgate.log` and `_qa_T501d_groups.log` in the repo root are removed. No HEAD worktrees were created and no `axiomc2` or python test processes remain.

### Files changed

- tests/run/unsafe/addr_native/dynamic_fn/qa_t501d_ptr_roundtrip.ax
- _workspaces/reports/T501d-qa.md

VERDICT: PASS round=0

## Round 1 (rebase)

Reason: `taskctl accept T501d` returned REGATE because HEAD moved to b22f7ef0 (T501c recursive `@addr`/`@at` layout check in `compiler/types/typeck.ax`, SPEC-50) plus regenerated selfhost bundles. This round checks only that T501d composes with T501c. No functional re-review was done. All commands ran inside `build-snap-T501d` (HEAD b22f7ef0 + T501d change set, bundles regenerated). Nothing was built in the repo root.

1. **Build** (`python tools/build_axiomc.py --out build`, 20m35s).
   - Stage 1 was rebuilt (`typeck.ax` changed), then seed-A, stage 2 and stage 3.
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == f646e4754c93d6f5...` and `STAGE0-GUARD OK` (6 smoke programs, including Xin chào thế giới).
   - `BUILD-AXIOMC OK`. No warnings or failures.
2. **taskgate** (`python tools/taskgate.py --task T501d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T501d.json`).
   - Exit 0, `axtest: TOTAL 1007 PASS 1007 FAIL 0 SKIP 0 XFAIL 0`, `Failing ids: none`, `BASELINE OK`.
   - `archcheck: clean (252 files scanned, 0 violations)`. `UNMATCHED: none`. `WEAK-NATIVE: 13 in the run; 0 in the task's own/changed tests`.
   - Cache: CACHED 0, miss 134, uncacheable 315, mismatch none (fresh run; no cached results used).
   - Parts: own 3 ids / 9 results, affected 414 ids / 953 results, smoke 35 ids / 54 results, 449 ids after dedup. Wall time 2948 s.
   - Affected-set derivation: the `compiler/interp` map row (`tests/conformance/p11`, `tests/run/async`, `tests/run/unsafe`, selfhost interp, interp_opt, driver and obj_link_driver, `std/async`, `ui/async`) plus the changed test files. The only no-op files are the two report files. Smoke seed 296242952, with the always-included cases (`run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`).
3. **Explicit groups requested for the rebase** (`python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --gate -j 2 --baseline _workspaces/baseline-failures.txt run/unsafe/ ui/unsafe/ conformance/p13/ conformance/p11/ selfhost/interp/ selfhost/interp_opt/ selfhost/types/ selfhost/typeck/ bundles_current`).
   - Exit 0, `TOTAL 552 PASS 552 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, `WEAK-NATIVE 0`.
   - Group sizes: run/unsafe 235, ui/unsafe 34, conformance/p13 45, conformance/p11 186, selfhost/interp 4, interp_opt 7, types 7, typeck 4, bundles_current 34 (with overlaps).
   - Cache: 55 hits (VERIFY-SAMPLE 20 of 55 re-run fresh, no mismatch), 69 miss, 177 uncacheable.
4. **xfail removal composes with T501c.** `static_addr_fn_ptr_identity.ax` has no `xfail` directive in the snapshot. It ran as `[interp]`, `[native]` and `[native-O1]` and PASSED in both runs above, together with `static_addr_fn_ptr_call.ax`, `req_owner_008_dynamic_addr_fn.ax` and my `qa_t501d_ptr_roundtrip.ax`. These are the 3 own ids / 9 results, all PASS. The T501c recursive layout check does not reject any of the T501d tests.
5. **Housekeeping.** No temporary worktrees or logs were created in the repo (my logs were in the session scratchpad). The `build-snap-T501d` worktree belongs to the orchestrator and was left in place. None of the `axiomc`/`python` processes still on the machine were started by this gate. Nothing was committed or pushed, and `docs/` was not touched.

### Findings

None. No failing ids in either run, so none outside `_workspaces/baseline-failures.txt`.

### Notes

N1 (eager vs lazy evaluation of a panicking dynamic `@addr` fn expression) and F2 from round 0 are unchanged and still open for the architect.

### Files changed

- _workspaces/reports/T501d-qa.md

VERDICT: PASS round=1
