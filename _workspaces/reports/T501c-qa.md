# T501c QA — recursive `@addr`/`@at` defined-layout check (ADR-0053 D1) + SPEC-50 text (D1, D2)

## Round 0

### Checks performed

1. **Report / change set.** Report last line `STATUS: COMPLETE round=0`. `taskctl.py changes T501c` prints only `stage` lines (report, `compiler/types/typeck.ax`, `spec/SPEC-50-unsafe-ub-ffi.md`, the two engineer tests) and no `REFUSED`. `build-snap-T501c` `typeck.ax` and SPEC-50 are byte-identical to the main-tree copies (`diff`), and `build_axiomc.py --out build` in the snapshot answers `REUSED` for axiom0/axiomc1/axiomc2 (the engineer's binaries match the current sources).
2. **Negative test fails on a compiler built WITHOUT the change** (the engineer did not check this). I made a detached worktree at HEAD `8cfa2445` (`git worktree add build-base-T501c HEAD`, removed afterwards) and built its stage-1 compiler (`python tools/build_axiomc.py --out build --stage 1`, 270 s, `axiomc1.exe`). Results with that HEAD compiler:
   - `axtest --compiler <HEAD axiomc1> --filter addr_layout_recursive`: `addr_layout_recursive_negative.ax` FAIL (`missing diagnostics: ERROR AX_UNSAFE_INVALID_AT_LAYOUT at line 46; 49; 52; 55; 58; 61; 64; 70; 71`, i.e. all 9 sites), positive PASS x3 (interp/native/native-O1). `TOTAL 4 PASS 3 FAIL 1`.
   - The same file with the snapshot's axiomc1 reports 9 `AX_UNSAFE_INVALID_AT_LAYOUT`. So the negative test genuinely depends on the change and the positive test is a no-over-rejection guard.
   - My three new negative tests (below) also FAIL on the HEAD compiler (`missing diagnostics ... line 21;22;...`, `stderr does not contain (Outer2.o.p: Pair)`...).
3. **taskgate** (inside the snapshot, `--no-cache` because typeck is the touched module, `-j 2`): `python tools/taskgate.py --task T501c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --no-cache --json-out _workspaces/artifacts/taskgate-T501c.json` -> `TASKGATE T501c exit=0`, wall 3882 s. Totals `TOTAL 188 PASS 187 FAIL 0 SKIP 1 XFAIL 0` (own 2 ids / 4 results PASS; affected 90 ids / 135 results, 134 PASS 1 SKIP; smoke 35 ids / 56 results PASS). Derivation: change set = typeck.ax + SPEC-50 + 2 tests + 20 bundle test files regenerated in the snapshot; rules used: `map compiler/types -> tests/typeck, tests/ui/typeck, selfhost/types`, `generator check of a bundle embedding compiler.types.typeck` (every `selfhost/*/bundles_current.test` and the `qa_*` bundle tests that changed), `changed test file`, `exact dependency` for the own tests. `UNMATCHED`/`UNRESOLVED`/`MAP-NOTE`/`DEFERRED`: none. Spec/report files selected nothing (no-op). Cache line: `CACHED 0, miss 58, uncacheable 64, stored 55, mismatch none`. Baseline OK, failing ids none, archcheck `252 files scanned, 0 violations`, smoke-check OK. WEAK-NATIVE: 3 in the run, 0 in the task's own/changed tests. The 1 SKIP is not named in the JSON the tool keeps (not an own test; the own/affected selfhost and typeck groups all PASS); noted for the architect (taskgate does not print the id of a SKIP).
   - Selfhost groups required by the request: `selfhost/types` (3 ids), `selfhost/typeck`, `selfhost/typeck_traits`, plus every bundle containing typeck.ax (backend, driver, drop, interp_opt, lir, mir, obj_link_driver, opt, own_mir_verify, traits, verify): all PASS.
4. **Groups the taskgate does not select** (the acceptance names tests in `ui/unsafe`, `run/unsafe`, and the request names `conformance/p13`): `axtest --no-cache -j 2 --filter ui/unsafe --filter run/unsafe --filter mir/unsafe --filter conformance/p13` -> `TOTAL 319 PASS 317 FAIL 1 SKIP 0 XFAIL 1`. The single FAIL is my deliberately failing finding test F1 (below); the XFAIL is the pre-existing one. `ui/unsafe/addr_align_layout`, `run/unsafe/addr_native`, `run/unsafe/oracle_ub` PASS unchanged (acceptance criterion 2); `conformance/p13` all PASS; no fallout.
5. **Native evidence (4a).** The positive run test is `modes: interp native` with exact `stdout: 7 11 21 33 1 12\n`; it ran in interp, native and native-O1 and the runner compares interp-vs-native exit code and stdout. Spot proof (snapshot only): changed the directive to `... 1 13`, `axtest --filter addr_layout_recursive_positive` -> `TOTAL 3 PASS 0 FAIL 3` including `[native]` and `[native-O1]` (`expected: 33 1 13\n ... actual: 33 1 12\n`); restored and `diff`ed against the main-tree file (identical). My `qa_t501c_accepted_shapes.ax` also has an exact `stdout:` in all three modes. WEAK-NATIVE 0 for the task's tests.
6. **Spec text vs ADR-0053** (`git diff HEAD -- spec/SPEC-50-unsafe-ub-ffi.md`, +4 lines). D1 recursive rule and examples, D2 (implementation-defined shadow, never observable through `static_addr`/`addr_of`/`address_of`, addresses differing only in bit 44 may share storage natively, programs must not rely on it) match the ADR decision text. Beyond the ADR (see N1): (a) the grammar of the message suffix and the new diagnostic data key `data.field_path`; (b) "(the oracle keeps them apart)"; (c) "other `@repr(...)`" items in the allowed set (that is what the pre-existing code accepted, the ADR names only C/transparent). New diagnostic code: none; no `diag/codes` edit needed.
7. **Recursion scrutiny** (probes in the scratchpad, all against the snapshot `axiomc2.exe check`):
   - Cycles through pointers: `@repr(C) struct Self1 { next: *mut Self1, p: Pair }` terminates and reports `(Self1.p: Pair)`; a self-referential `Node { next: *mut Node, v: u32 }` is accepted (test `qa_t501c_accepted_shapes.ax`). Pointers are not looked through (`pointer to Pair` accepted).
   - Generic instantiation: `GWrap<Pair>` -> `(GWrap.v: Pair)`, `CWrapG<GPair<u32>>` -> `(CWrapG.v: GPair)`, `GWrap<GPair<u8>>` rejected; `GWrap<u32>`, `CWrapG<GWrap<u64>>`, `[2][3]GWrap<u16>`, `(GWrap<u32>, ())` accepted.
   - Zero-sized fields: `struct Zst { z: (), p: Pair }` rejected (`Zst.p: Pair`), `((), Pair)` rejected (`tuple.1: Pair`), `WithZ { z: Unit, v: u64 }` accepted.
   - Enums: default enum with payload nested in a struct rejected (`HoldsE.e: EPay`), `@repr(C)` struct holding a default payload enum rejected (`CHoldsE.e: EPay1`), `@repr(u8) enum { X(Pair) }` rejected (`RE.X.0: Pair`), fieldless default enum in a newtype accepted.
   - Nested arrays: `[2][3]Pair` -> `(array[][]: Pair)`; `[2][3]GWrap<u16>` accepted.
   - Message buffer: 256-byte arena buffer, `tc_lp_push_byte` is bounded by `cap`; `total = base.len + path.len + 4` matches the bytes written (`" ("`, path, `")"`, NUL) — no overflow.
   - Performance: the check is neither memoised nor visited-set bounded (see F2).
   - Depth bound: see F1.

### Findings

**F1 (FAIL) — fail-open depth bound contradicts the spec text this task wrote ("at any depth").** `compiler/types/typeck.ax` `tc_type_has_defined_layout`: `if depth > 32u32 { return true; }` (unchanged line, now reached through struct/tuple/enum recursion, previously only through arrays). A chain of 32 or more single-field default-representation wrappers around a default two-field `Pair` is silently ACCEPTED, while SPEC-50 AXS-UNS-024 rule 3 (new text, `ADR-0053 D1`) says the types are "all rejected, at any depth". Repro (generated `deep.ax`): `struct W0 { v: Pair }`, `struct Wi { v: W(i-1) }`, `@addr(0x4000_0000) unsafe static mut X: W<n>;` -> `check` reports 1 error for n = 20 and 31, 0 errors for n = 32, 33, 40. Expected: reject (fail closed) or, if a bound is kept, a diagnostic at the bound and the spec stating the bound. Regression test (fails now, must pass after the fix): `tests/ui/unsafe/addr_layout_recursive/qa_t501c_deep_wrapper_negative.ax` (40 wrappers; `missing diagnostics: ERROR AX_UNSAFE_INVALID_AT_LAYOUT at line 175`). Fix hint: return `false` at the bound (and record the path/word), or lift the bound far above any realistic nesting and reject on exhaustion; a per-`TypeId` memo would also fix F2.

### Notes / Follow-ups (not FAIL)

- **F2 / N0 (performance, architect).** The recursion visits every field of the expanded type tree: work is proportional to the number of leaf fields of the type, not to the number of distinct types. A shared-subtype `@repr(C)` chain `L_i { a: L_{i-1}, b: L_{i-1} }` (so 2^n leaves) takes `check`: n=10 0.18 s, n=16 0.53 s, n=20 6.2 s (baseline without the `@addr` use: 0.10 s); roughly x2 per level, so n=30 would run for hours. The HEAD check returned immediately for `@repr(C)`. A type of 2^20 leaves is an 8 MB overlay, so this is pathological, not a gate failure; a `TypeId`-keyed "defined" memo per check (or per `TypeckCtx`) makes it linear. Recommend folding into the F1 fix.
- **N1 (spec vs ADR, architect).** SPEC-50 rule 3 now fixes the message-suffix grammar and a new diagnostic data key `data.field_path` (implemented as `fre_make_str_data_entry(... "field_path" ...)`); ADR-0053 D1 only says the message "names the offending field path". Either add one line to ADR-0053 ("`data.field_path` carries the same text") or drop the key and the grammar from the spec. Also, the `ui` test kind cannot assert message text, so the engineer's negative test does not pin the path at all; my `.test` manifest does (below).
- **N2 (parser quirk, reproduced; for the architect, not fixed).** The engineer's quirk comes from the **stage-0 C parser** (`axiom0.exe`, which compiles `compiler/**/*.ax` into stage 1), not from the self-hosted compiler: `axiomc1/axiomc2 check` accepts all of these. Minimal repro (scratchpad `quirk.ax`):
  ```
  struct S { pub len: usize, pub cap: usize }
  pub fn f(p: S) -> bool {
      p.len < p.cap          // tail expression
  }
  pub fn i(p: S) -> bool {
      if p.len < p.cap { return true; }   // also rejected
      false
  }
  ```
  `build/axiom0.exe check quirk.ax` -> `error[AX_PARSE_EXPECTED_TOKEN]: Expected '>'` at `4:1` (after the tail expression) and `14:22` (the `if`); `axiomc1.exe check` -> 0 errors. Workarounds that parse: copy the fields into locals first (`let a = p.len; let b = p.cap; a < b`) or parenthesise the left operand `(p.len) < p.cap`. Likely `ident.ident <` is taken as the start of a generic argument list. `bootstrap/axiom0` is frozen (AX0-FIX-<nn> only), so the compiler subset restriction should be recorded or an AX0-FIX task filed.
- **N3 (workflow).** `taskctl.py snapshot` copies only dirty files under `paths:`; `compiler/types/typeck.ax` and SPEC-50 are `locks:` only (see T501b-QA N2). I did not re-run `taskctl.py snapshot T501c` after adding my tests because a refresh could drop the engineer's `typeck.ax` from the snapshot; instead I copied my five test files into the snapshot by hand and ran them there. The orchestrator should refresh with care at the re-gate.
- **N4 (cleanliness).** The SPEC says "`@repr(C)` / `@repr(transparent)` / other `@repr(...)`" in the allowed set; tests cover `@repr(C)` and `@repr(transparent)` and `@repr(u8)` with payload (mine). Fine.

### Tests added (boundary cross-check)

All under `tests/ui/unsafe/addr_layout_recursive/` in the main tree, copied to the snapshot, run with `axtest --no-cache` (`axiomc2.exe`):
- `qa_t501c_generic_nested_negative.ax` (ui): 11 sites — generic wrappers of multi-field structs, `@repr(C)` generic around `GPair<u32>`, zero-sized sibling + `Pair`, `[2][3]Pair`, default enum with payload in a struct, tuple `((), Pair)`, `@repr(u8)` enum payload, `@repr(C)` struct holding a default payload enum, self-referential `@repr(C)` struct (terminates), default `Pair2`. PASS; FAILS on the HEAD compiler.
- `qa_t501c_accepted_shapes.ax` (run, `modes: interp native`, exact `stdout: 3 9 40 1 2 77\n`): self-referential `@repr(C)` node, generic newtypes at depth, `CWrapG<GWrap<u64>>`, fieldless enum newtype, zero-sized sibling, `[2][3]GWrap<u16>`, `@repr(transparent)`, pointer to an undefined-layout struct. PASS in interp, native, native-O1.
- `qa_t501c_field_path_message.ax` (helper) + `qa_t501c_field_path_message.test` (exec: `{compiler} check --json`, exit 1, `stderr-contains` of `(Outer.p: Pair)`, `(Outer2.o.p: Pair)`, `(CWrap.p: Pair)`, `(tuple.0: Pair)`, `(array[][]: Pair)` and `"field_path":"Outer.p: Pair"`). PASS; FAILS on the HEAD compiler.
- `qa_t501c_deep_wrapper_negative.ax` (ui, 40 nested wrappers): **FAILS now (F1)**, documents the required fix.

Cleanup: the temporary HEAD worktree `build-base-T501c` was removed (`git worktree remove`, `prune`); no axiomc/python process of mine remains.

### Files changed
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_generic_nested_negative.ax
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_accepted_shapes.ax
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_field_path_message.ax
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_field_path_message.test
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_deep_wrapper_negative.ax
- _workspaces/reports/T501c-qa.md

VERDICT: FAIL round=0

## Round 1

Re-gate of the round-1 fix (engineer report `STATUS: COMPLETE round=1`): the `depth > 32 => true` bound is gone, a 1024 stack-safety bound now rejects, `tc_type_has_defined_layout` is memoised per check by resolved type id (`TC_LP_MEMO_CAP` 4096 slots), SPEC-50 marks the message suffix / `data.field_path` as informative and drops the "(the oracle keeps them apart)" claim.

### Earlier findings
- **F1 fixed.** `qa_t501c_deep_wrapper_negative.ax` (40 wrappers) PASS; probes with 30 and 60 wrappers around `Pair` (dynamic `@addr(base + 8)`) are rejected in 0.19-0.20 s; 1100 and 1500 wrappers around `Pair` are not accepted (no layout error but no acceptance either: see N5 for the timing); reading the code, the bound check `depth > TC_LP_MAX_DEPTH` returns `tc_lp_fail` (reject).
- **F2 fixed in effect for the shared-subtype case** (see timing below); a residual superlinear cost for very deep single-field chains is N5.
- **N1 resolved.** `git diff HEAD -- spec/SPEC-50-unsafe-ub-ffi.md` (+5 lines): the message suffix and `data.field_path` are labelled *Informative (implementation detail, not part of the conformance contract)*; rule 3 states depth is never an acceptance reason; D2 text matches ADR-0053 D2 and no longer claims anything about the oracle. Spec/typeck in the snapshot are byte-identical to the main tree (`diff`), and all 7 engineer/QA test files of `addr_layout_recursive/` are `cmp`-equal.

### Checks performed
1. **Build.** `taskctl.py changes T501c`: only `stage` lines, no `REFUSED`. `build_axiomc.py --out build` in the snapshot: `REUSED` (inputs `ec549c87...` match the current `typeck.ax`; `axiomc2.exe` newer than `typeck.ax`). Also built a stage-1 compiler of HEAD (`git worktree add build-base-T501c HEAD`, 5.5 min, removed afterwards) as the baseline for the pre-existing checks.
2. **taskgate** (snapshot, `--no-cache -j 2`): `TASKGATE T501c exit=0`, `TOTAL 194 PASS 193 FAIL 0 SKIP 1 XFAIL 0`, `Failing ids: none`, `BASELINE OK`, archcheck `252 files scanned, 0 violations`, smoke OK, `WEAK-NATIVE 3 in the run; 0 in the task's own/changed tests`, `UNMATCHED`/`UNRESOLVED`/`MAP-NOTE`/`DEFERRED` none, cache `mismatch none`. Derivation as in round 0 (map `compiler/types` -> `tests/typeck`, `tests/ui/typeck`, `selfhost/types`; generator-check of every bundle embedding `compiler.types.typeck`; changed test files; own tests). The change set now includes my 6 QA tests, which ran as `own` and PASS (the 1 SKIP is the same unnamed one as in round 0).
3. **Groups taskgate does not select**: `axtest --no-cache -j 2 --filter ui/unsafe --filter run/unsafe --filter mir/unsafe --filter conformance/p13 --filter typeck/ --filter selfhost/types/ --filter selfhost/typeck_traits/` -> `TOTAL 396 PASS 395 FAIL 0 SKIP 0 XFAIL 1`, `WEAK-NATIVE 0` (the XFAIL is the pre-existing one). Includes `ui/unsafe/addr_align_layout`, `run/unsafe/addr_native`, `run/unsafe/oracle_ub`, `conformance/p13`, `qa_t501c_deep_wrapper_negative.ax`. `selfhost/typeck` ran in the taskgate affected set.
4. **Own + QA tests**: `axtest --no-cache -j 2 --filter addr_layout_recursive` -> `TOTAL 11 PASS 11 FAIL 0` (negative, positive x3, accepted_shapes x3, deep_wrapper, field_path_message, generic_nested_negative, memo_soundness).
5. **Native evidence.** Positive run tests print with exact `stdout:` and are compared interp-vs-native by the runner. Spot proof (snapshot only): `qa_t501c_accepted_shapes.ax` expectation changed `... 2 77` -> `... 2 78`: `TOTAL 3 PASS 0 FAIL 3` (interp, native, native-O1); restored and `cmp`-equal.
6. **Memo soundness** (code reading plus probes). `tc_lp_memo_add` runs only after the depth check and before the members are walked, `tc_lp_memo_has` returns `true` only for a type already entered in the same check. Every caller propagates `false` immediately (struct, tuple, array, enum loops all `return false`), so a failure aborts the whole check: a type is never re-visited after a failed verdict, and a re-visit of a type that is still being walked can only be a by-value cycle (impossible for a valid program). The verdict of a type does not depend on the path, so a cached "defined" is path-independent. The memo is created per `tc_check_addr_object` call (16 KiB arena block, zeroed), so no verdict leaks between `@addr` objects. A full table only stops caching (correct, slower). Probe `memo.ax` / new test `qa_t501c_memo_soundness.ax`: `S1 { a: Reg, b: Reg, c: WPair }` -> `(S1.c.p: Pair)`; `S2 { x: [2]Reg, y: [2]Pair }` -> `(S2.y[]: Pair)`; `S4 { w1: WPair, w2: WPair }` -> `(S4.w1.p: Pair)`; `S5 { g: S3, h: S3, bad: S2 }` -> `(S5.bad.y[]: Pair)`; a shared `Reg` visited 8 times in `S3` stays accepted; `WPair` rejected again after good objects (fresh memo). Exactly 5 errors, on the 5 expected lines.
7. **Termination on mutually recursive types.** `PA -> *mut PB`, `PB -> *mut PA, *mut PC`, `PC -> *mut PA, *mut PB` (all `@repr(C)`): accepted at once (pointers are not followed). By-value cycle `struct A { b: B } struct B { a: A }` with `@addr`: the layout check terminates (memo), then the compiler exits 127 silently after the check, on **both** HEAD and the snapshot (and without `@addr` both exit 0 with no diagnostic at all): pre-existing, see follow-up P2.
8. **Bound rejects, not accepts.** Source: `if depth > TC_LP_MAX_DEPTH { return tc_lp_fail(...) }`. Behaviour: 1100 / 1500 wrappers around `Pair` produce no acceptance (the check does not finish in 60 s, see N5, so the 1024 bound itself could not be observed end to end; reading the code is the evidence, plus the 60-deep and 40-deep rejections).
9. **Timing** (`check`, same machine state, HEAD `axiomc1` vs snapshot `axiomc1`; machine loaded by the gate run so absolute numbers are noisy):
   - Shared-subtype `@repr(C)` chain `L_i { a: L_{i-1}, b: L_{i-1} }`, dynamic `@addr(base + 8)` block static: depth 22/30/60/100 = 0.30 / 0.43 / 0.36 / 0.40 s (snapshot axiomc2, round 1) and 0.43 s at 30, 3.3 s at 100 on axiomc1 under heavier load vs HEAD 0.43 / 0.44 s. Round 0 was 2^n (n=20: 6.2 s); no longer exponential.
   - Single-field valid wrapper chain `W_i { v: W_{i-1} }` around `u32`, dynamic `@addr`: depth 30/60/120/240: HEAD 0.17/0.17/0.18/0.27 s, snapshot 0.19/0.20/0.49/3.16 s.
   - Rejected chains around `Pair`: depth 30 / 60 = 0.19 / 0.20 s.

### Notes / Follow-ups (not FAIL)
- **N5 (performance, superlinear on very deep chains; engineer's "linear in the type graph" is only true up to about 100 levels).** The check is flat up to nesting depth ~100, but grows steeply beyond it: valid single-field wrappers, depth 120 -> 0.49 s, 240 -> 3.2 s, 400 -> 16 s (HEAD 0.37 s), 1000 -> over 90 s (HEAD 1.5 s). Cause (reading `tc_count_sized_fields`): at every level `type_size(field)` is evaluated, which is itself recursive over the nested type and not memoised, so total work is polynomial in depth; HEAD evaluated it only once at the top. Real code nests a handful of levels (below 10), so not a gate failure; fix hint: compute "non-zero-sized" from the already-visited sub-results or memoise it in `TcLayoutPath`. Because of this the 1024 bound cannot be reached in practice for valid chains.
- **P1 (pre-existing, confirmed on HEAD; architect).** The exponential cost for constant addresses and for the static itself is NOT introduced by T501c. HEAD `axiomc1` (no T501c code) on the 2^n `@repr(C)` chain: plain `static mut X: L22;` with no `@addr` = **20.1 s** (snapshot 23.1 s); item-scope `@addr(0x4000_0000) unsafe static mut X: L20` = **7.8 s** (snapshot 11.3 s); block-scope `@at(0x4000_0900) static mut X: L22` = **9.8 s** (snapshot axiomc2 3.0 s, axiomc1 similar). Locus: static size/align/initialiser handling and the constant-address path (`type_align`/`type_size`), shared by all statics. Recommend a task to memoise `type_size`/`type_align` per type id (this would also remove N5).
- **P2 (pre-existing, confirmed on HEAD; architect).** `struct A { b: B } struct B { a: A }` (infinite size by value) gets no diagnostic from typeck (exit 0), and with an `@addr` on it the compiler exits 127 silently (HEAD and snapshot alike). A "recursive type has infinite size" diagnostic is missing.
- **N2 (carried over, parser quirk).** The stage-0 C parser `Expected '>'` on `p.len < p.cap` stays recorded as in round 0 (not touched here).

### Tests added this round
- `tests/ui/unsafe/addr_layout_recursive/qa_t501c_memo_soundness.ax` (ui): 5 rejected objects (`S1`, `S2`, `S4`, `S5`, and `WPair` again after good objects) and 4 accepted (`S3` with a shared sub-type visited 8 times; `PA`/`PB`/`PC` mutually recursive through pointers). PASS (copied to the snapshot by hand, the snapshot was not re-created).

### Files changed
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_generic_nested_negative.ax
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_accepted_shapes.ax
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_field_path_message.ax
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_field_path_message.test
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_deep_wrapper_negative.ax
- tests/ui/unsafe/addr_layout_recursive/qa_t501c_memo_soundness.ax
- _workspaces/reports/T501c-qa.md

Cleanup: the HEAD worktree `build-base-T501c` was removed; none of my axiomc/python processes remain.

VERDICT: PASS round=1

## Round 2 (rebase)

Reason: `taskctl accept T501c` returned REGATE (exit 5): HEAD moved to `89736404` (T454a `38153d8d` drop/verify, T501b `8cfa2445` oracle, REQ-OWNER-010 spec) and the regenerated selfhost bundles had never been tested. Fresh snapshot `build-snap-T501c` = HEAD `89736404` + the T501c change set (30 files: `compiler/types/typeck.ax`, SPEC-50, 20 regenerated selfhost bundles, the `tests/ui/unsafe/addr_layout_recursive` files, reports). No functional re-review (rebase check only). Everything ran inside the snapshot; round 1's QA tests are unchanged and no test was added this round.

1. **Build and fixed point** (`python tools/build_axiomc.py --out build`, in the snapshot; log `_workspaces/artifacts/build-T501c-r2.log`): `STAGE1 OK` (axiomc1 rebuilt: sources changed `compiler/mir/drop.ax`, `std/core/convert.ax` since round 1), `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`, `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 29891339f56a1aef...` (10048512 bytes), `STAGE0-GUARD OK` (6 smoke programs incl. Xin chào thế giới), `BUILD-AXIOMC OK`. No warnings or failures.
2. **taskgate** (`python tools/taskgate.py --task T501c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T501c.json`; output `_workspaces/artifacts/taskgate-T501c-r2.log`, wall 3890 s): exit 0.
   - own 7 ids / 11 results, 11 PASS; affected 95 ids / 142 results, 141 PASS, 1 SKIP (`selfhost/drop/drop_oracle.test`, `requires axiom0-internal`, excluded for axiomc); smoke 34 ids / 55 results, 55 PASS. Total dedup 127 ids: `TOTAL 195 PASS 194 FAIL 0 SKIP 1 XFAIL 0`.
   - Affected-set derivation (printed in the log): the `compiler/types` map row -> `tests/typeck`, `tests/ui/typeck`, `tests/selfhost/types`, `tests/selfhost/typeck_traits` and every `tests/selfhost/*/bundles_current.test` whose bundle embeds `compiler.types.typeck` (generator check), plus the 20 changed bundle test files and the own `ui/unsafe/addr_layout_recursive` tests (exact dependencies). `UNMATCHED`: none; no `UNRESOLVED`, `MAP-NOTE` or `DEFERRED` lines. Cache: CACHED 0, miss 61, uncacheable 66, `CACHE-MISMATCH` none.
   - Smoke seed 15776748: always-included `run/str/hello.ax` (Xin chào thế giới), `ui/typeck/type_unknown.ax` (compile-fail), `diff/002-arithmetic.ax` (interp-vs-native diff), plus one per top-level group (abi, build_native, conformance, diff, driver, encode, ffi, fuzz, hir, inspect, lex, link, link2, lir, mc, mir, modules, obj, opt, opt2, parse, perf, programs, resolve, run, selfhost, std, tools, typeck, ui, unit, verify).
   - `archcheck`: clean (252 files scanned, 0 violations). Baseline: `BASELINE OK`, failing ids: none. `WEAK-NATIVE`: 3 in the run, 0 in the task's own/changed tests. Smoke-list check OK. Tool self-tests pass.
3. **Extra groups required by the request** (`python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt -j 2 --json ui/unsafe/ run/unsafe/ mir/unsafe/ conformance/p13 typeck/ selfhost/types/ selfhost/typeck_traits/ selfhost/typeck/ selfhost/drop/ selfhost/verify/ selfhost/mir/ bundles_current.test`; JSON `_workspaces/artifacts/axtest-T501c-r2-extra.json`): `TOTAL 444 PASS 442 FAIL 0 SKIP 1 XFAIL 1`, `BASELINE OK`, 0 CRASH/TIMEOUT/XPASS, 0 WEAK-NATIVE, cache 44 hits (producer snapshot, all produced in this snapshot). Per group (ids): `ui/unsafe` 34, `run/unsafe` 230, `mir/unsafe` 11, `conformance/p13` 45, `typeck/` + `ui/typeck` 65 + 21 results as listed, `selfhost/types` 7, `selfhost/typeck_traits` 4, `selfhost/typeck` 4, `selfhost/drop` 6, `selfhost/verify` 7, `selfhost/mir` 7, and all 34 `selfhost/*/bundles_current.test` (every regenerated bundle compiles and passes).
   - SKIP: `selfhost/drop/drop_oracle.test` (`requires axiom0-internal`), the same as in the taskgate run.
   - XFAIL: `run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_identity.ax` (`// xfail: T501d`, open architect-filed fix task for the oracle's placed-fn-pointer map-back; it is in HEAD, not part of the T501c change set, so it is not caused by T501c).
4. **Composition with the new HEAD.** T501b's oracle change (`run/unsafe/oracle_ub/*`, `item_dynamic_addr_*`, `pin_item_dynamic_addr_invalid_fixed_addr.test`, `conformance/p13` dynamic-address tests) and T454a's drop/verify change (`selfhost/drop`, `selfhost/verify`, `selfhost/mir`, `selfhost/own_mir_verify` bundles) all pass together with the T501c typeck recursion check; all T501c ui tests (positive, negative, QA accepted shapes, memo soundness, field-path message, deep wrapper, generic nested) pass on the rebased compiler built from the snapshot sources.
5. **Native evidence (4a).** Unchanged since round 1 (the proof of mutation `... 2 77` -> `... 2 78` failing interp, native and native-O1 stands; the T501c test files and `typeck.ax` logic are byte-identical to round 1). The rebase run reports 0 WEAK-NATIVE among the task's own/changed tests.
6. Housekeeping: main-tree HEAD has since moved to `6914a2c0` (two docs-only commits, `docs/chats/` untracking `5b7e129b`/`6914a2c0`); they touch nothing under compiler/std/tests/tools/bootstrap, so a further REGATE for bundles is not expected. No temporary worktrees were created; no processes of this gate remain.

### Findings
None.

### Files changed
- _workspaces/reports/T501c-qa.md

VERDICT: PASS round=2
