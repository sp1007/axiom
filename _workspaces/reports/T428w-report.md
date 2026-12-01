# T428w report — false AX_TYPE_UNREACHABLE after a `match` with a `return` arm and an empty arm

## Minimised repros (axiomc at HEAD, `build-T428u/axiomc.exe`)
```axiom
fn f(r: Result<i32, i32>) -> Option<i32> {
    match r {
        Result.Ok(s) => return Option.Some(s),
        Result.Err(_) => {}
    }
    let fallback = 5;          // warning[AX_TYPE_UNREACHABLE] (false)
    Option.Some(fallback)
}
```
Variants checked (all in `tests/ui/typeck/unreachable_after_match/`):
- plain `fn`, first arm `return`, other arm `{}` / `()` / `{ v = 7; }` → false warning;
- arm order swapped (`{}` first, `return` second) → no warning (first arm fixes the join type);
- inside `while`/`loop`, arms `return` / `continue` / `{ break; }` next to `{}` / `()` → false warning;
- `async fn` loop with `match attempt(n).await { Result.Ok(s) => return ..., Result.Err(_) => {} }` (the T428e
  `connect_retry` shape) → false warning;
- `let x = match o { Option.None => return 0, Option.Some(v) => v };` → `x` was typed `never`: false warning on the
  next statement **and** `AX_VERIFY_TYPE_MISMATCH` errors in the MIR verifier (a real miscompile-class bug, not only a
  warning).

## Root cause
`check_expr_match_or_view` (`compiler/types/typeck.ax`) took the type of the **first** non-error arm as the match type
(`match_ty = arm_ty` on the first arm) and checked every later arm against it. When the first arm diverges
(`return`/`break`/`continue` → `never`), the whole match became `never` regardless of the other arms; `check_block` then
set `diverges` and reported the next statement. Later arms were also checked with `expected = never`. axiom0's
`typeck.c` has the same logic (frozen, not changed; see the parity test below).

## Change
`compiler/types/typeck.ax`, `check_expr_match_or_view`: a `never` arm no longer fixes the join type. The first arm whose
type is neither `never` nor an error fixes it (later arms are checked against it); arms before it are checked against
the outer `expected` only. If no arm gives a concrete type and at least one arm is `never`, the match is `never` (all
type-checked arms diverge), so the all-arms-diverge case still reports exactly one `AX_TYPE_UNREACHABLE`. The other
fallbacks (no arms → `never`, all arms errors → `error`/`expected`) are unchanged.

`if`/`else` already did the right thing (`then` = `never` → result is the `else` type), so it is untouched.

### Parity test `tests/run/parity/diag/unreachable_stmt.{ax,test}` (paths extended by the coordinator)
That T156 message-text parity test encoded this very false positive: `Flag.Early => { return 1; }, Flag.Keep =>
{ v = 7; }` followed by `v = v + 35;` with an expected `AX_TYPE_UNREACHABLE`. With the fix axiomc correctly stays
silent. Minimal edit: `Flag.Keep => { return 7; }` (line 13), so every arm diverges and the statement really is
unreachable; lines/columns and the message are unchanged, the `.test` expected stderr is byte-identical (file not
modified in content; listed because the coordinator added it to the task). Frozen axiom0 (`build-T428u/axiom0.exe
check`) on the edited `.ax` prints exactly the expected stderr (`warning[AX_TYPE_UNREACHABLE]` at 16:5,
`0 errors, 1 warning`, exit 0); axiomc (this build) passes both `.ax` and `.test`.

## Tests added
- `tests/ui/typeck/unreachable_after_match/return_and_empty_arm.ax` — 9 accepted forms, no diagnostics.
- `tests/ui/typeck/unreachable_after_match/in_loop.ax` — `return`/`continue`/`break` arms in loops, no diagnostics.
- `tests/ui/typeck/unreachable_after_match/async_await_scrutinee.ax` — `.await` scrutinee in an `async fn` loop
  (both arm orders), no diagnostics.
- `tests/ui/typeck/unreachable_after_match/all_arms_diverge.ax` — rejected side: exactly one `AX_TYPE_UNREACHABLE` per
  block when every arm diverges (return/return, return/continue, break/return).
- `tests/run/unreachable_after_match/after_return_arm.ax` (`modes: interp native`, exact stdout + exit 0).
- `tests/run/unreachable_after_match/async_retry.ax` (`modes: interp native`, exact stdout + exit 0, async variant).

With the old compiler 6/10 of the new test ids fail (all 4 false-positive ui files + `after_return_arm` in every mode
because of the `AX_VERIFY_TYPE_MISMATCH` on the value-arm form); with this build all pass.

## Results
Built from the main tree (`python tools/build_axiomc.py --out build-T428w`, log `_workspaces/T428w_build.log`); the
only other uncommitted source in the tree is `std/fs/fs.ax` (T428v), which is not part of the compiler build.

| run | result |
|---|---|
| build: STAGE1, seeded A/B/C, `FIXED-POINT (O1) OK` sha256(axiomc2)==sha256(axiomc3)=42a519d7…, STAGE0-GUARD OK | OK, 0 warnings in the build log |
| new tests + `parity/diag` (`axtest -v --no-cache unreachable_after_match parity/diag`) | TOTAL 18, PASS 18 |
| same new tests with the old compiler `build-T428u/axiomc.exe` | 6 of 10 FAIL (repros confirmed) |
| `axtest typeck/ run/` (covers `tests/ui/typeck/**`, `tests/typeck/**`, `tests/run/**` incl. `tests/run/async/**`, `-j 2`) | TOTAL 3876, PASS 3867, SKIP 8, FAIL 1: `selfhost/typeck/bundles_current.test` (stale bundle, see below) |
| `taskgate --task T428w --changed @_workspaces/T428w_changed.txt` (own 12 PASS, affected 80, smoke 56 PASS) | 13 FAIL, all `selfhost/*/bundles_current.test`; archcheck clean; WEAK-NATIVE 0 in own/changed tests |
| frozen axiom0 `check` on the edited parity `.ax` | exact expected stderr, exit 0 |

All 14 failures are `bundles_current.test` staleness checks ("`qa_*.ax` DIFFERS"): the selfhost bundles embed
`compiler/types/typeck.ax`, so they differ in the main tree after any typeck edit. Per the harness rule (2026-11-17)
bundles are regenerated by `taskctl snapshot` and committed by `accept`; I did not regenerate or list them. No other
failure.

## Follow-ups (not in this task)
- Parser: `true => break,` (a bare `break` as a match-arm body followed by `,`) is a parse error
  (`AX_PARSE_EXPECTED_EXPR`), while `=> continue,` and `=> return x,` parse; the tests use `{ break; }`.
- axiom0 `typeck.c` keeps the old first-arm join (frozen; only matters for the stage-0 build, which compiles the
  compiler sources and has no such pattern that changes code generation — the fixed point and STAGE0-GUARD hold).

## Files changed
- compiler/types/typeck.ax
- tests/ui/typeck/unreachable_after_match/return_and_empty_arm.ax
- tests/ui/typeck/unreachable_after_match/in_loop.ax
- tests/ui/typeck/unreachable_after_match/async_await_scrutinee.ax
- tests/ui/typeck/unreachable_after_match/all_arms_diverge.ax
- tests/run/unreachable_after_match/after_return_arm.ax
- tests/run/unreachable_after_match/async_retry.ax
- tests/run/parity/diag/unreachable_stmt.ax
- tests/run/parity/diag/unreachable_stmt.test
- tests/run/unreachable_after_match/qa_adversarial.ax
- tests/ui/typeck/unreachable_after_match/qa_negative.ax
- tests/ui/typeck/unreachable_after_match/qa_error_arm.ax
- tests/ui/typeck/unreachable_after_match/qa_loop_diverge.ax
- tests/selfhost/backend/gen_backend_tests.py

## Round 1
QA round 0 (`_workspaces/reports/T428w-qa.md`) F1: `selfhost/backend/qa_backend_native.ax` failed `qa_backend_diff_lir_b`
in native and native-O1. The self-hosted LIR of `tests/run/native_enum/01-simple.ax` now types the result slots of its
2nd and 3rd `match` (first arm `{ return 3; }` / `{ return 5; }`) as unit (`type#2`); the golden, captured from frozen
axiom0's `inspect --emit=lir`, has `never` (`type#3`), since `typeck.c` keeps the old first-arm join. The new typing is the
correct one (SPEC-03); generated code behaviour is unchanged.

### Change (orchestrator's decision)
`tests/selfhost/backend/gen_backend_tests.py`:
- removed `("tests/run/native_enum/01-simple.ax", False)` from `AX_CORPUS_HEAVY`, with a comment saying it is excluded
  since T428w because frozen axiom0 types a match with a diverging first arm as `never`, so its LIR golden diverges by
  design. `01-simple.ax` itself is not changed. 02- to 05-payload/nested files of `native_enum` are already in the corpus,
  so no replacement was added.
- **needed for the exclusion to be safe:** without `--axiom0`, the LIR-B and MI/MC-B members re-read their goldens from
  the existing bundle **by position** (`cached_blobs[idx * 3 + 2]`, `[idx * 4 + 2/3]`). Removing an entry would have
  shifted every later golden by one case: 02-payload would have been compared against 01-simple's LIR, and so on. I
  added `cached_by_name(cached_blobs, stride)`, which keys the cached groups by their case path (blob 0 of each group),
  and the two diff members now look up `cached[rel_ax]` / `cached[rel_mir]`. The output for an unchanged corpus is
  byte-identical. With `--axiom0` nothing changes. `gen_unit_member` (fixed `UNIT_MIR_FILES` list, no removal) is
  untouched.

No bundle was edited, regenerated or listed in the main tree. In the scratch copy, the interp bundle's `qa_backend_diff_lir_a`, `qa_backend_diff_mi_mc_a` and `qa_backend_unit` blobs are identical to the committed ones.

### Verification (scratch copy, not the main tree)
Copy of `compiler/`, `std/`, `tests/{lir,mc,mir,opt,run}`, `tests/selfhost/*.py`, `tests/selfhost/backend/` into the
session scratchpad. `python tests/selfhost/backend/gen_backend_tests.py` was run there without `--axiom0`.
- Golden comparison old bundle vs regenerated bundle, keyed by case path: `qa_backend_diff_lir_b` 69 -> 68 cases,
  `qa_backend_diff_mi_mc_b` 66 -> 65 cases. Removed: only `tests/run/native_enum/01-simple.ax`. Added: none.
  Changed: none, so every remaining golden is byte-identical to the axiom0 capture.
- `build-T428w/axiomc.exe build` (O0 and `-O1`) of the regenerated `qa_backend_native.ax` and a run: exit 0,
  `OK Backend Diff LIR B (68 cases)`, `OK qa_backend_diff_lir_b`, `OK Backend Diff MI/MC B (65 cases)`,
  `OK qa_backend_diff_mi_mc_b` in both. The only build warnings are the 14 pre-existing `AX_NAME_SHADOW_MODULE`.
  `build-T428w` has the same sha256 as QA's snapshot compiler (42a519d7...).

### Other axiom0-golden corpora
I scanned, with a script that flags a match whose first arm diverges and whose other arms do not, every `tests/...ax`
path named in the generators that compare against axiom0 (`backend`, `driver`, `drop` incl. `fixtures/*.ax`,
`interp_opt`, `obj_link_driver`, `own_mir_verify`, `verify`; also `mir`, `lir`, `opt`). Hits:
- `tests/run/native_enum/01-simple.ax` (two matches): excluded above.
- `tests/run/native_enum/05-nested-enum.ax:15`: false hit. Its second arm is a block ending in a match whose arms all
  return, so every arm diverges and both compilers type it `never`. It still passes (QA gate and the run above).

No other generator is affected, so nothing else was BLOCKED.

STATUS: COMPLETE round=1
