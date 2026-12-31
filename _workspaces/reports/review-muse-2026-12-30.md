# Review of the first Muse batch (T588y, T563, T599a, T558s, T599e) — RETURNED

Head reviewed: bbfaa3ba (branch `muse`), compiler built from it. CI run 52711153953: red on Linux and Windows.

## Tóm tắt
Đợt này gọn và báo cáo QA tốt hơn trước, nhưng chưa nhập được: T563 huỷ giá trị hai lần trong mã an toàn; T558s làm hỏng 6 file test có sẵn. T588y, T599a, T599e đạt.

| Task | Result |
|---|---|
| T588y | pass |
| T599a | pass: 700 variants, payloads at 256/511/512, `Option` of the enum, all modes |
| T599e | pass: inherent first, generic bound, qualified calls of two traits, default method; the two deleted tests were declared temporary by their own text |
| T558s | semantics pass (nested, reassignment, conditional, tuple in array); two regressions → T558w |
| T563 | **fail** → T563a |

## Findings
1. **T563, critical: double drop in safe code**, same wrong result in interp, `-O0` and `-O1`. Programs with the right expected output: `_workspaces/reports/review-muse-2026-12-30/`.
   | Program | Case | Output | Right |
   |---|---|---|---|
   | gen_cond_move | local moved on one path before a yield | 11 | 1 |
   | gen_yield_owned | `yield p`, then the generator is dropped | 112 | 12 |
   | gen_match_payload | enum payload bound by `match`, also on completion | 2112, 1212 | 21, 12 |
   | gen_partial_move | `eat(s.a)` before a yield | 112 | 12 |
2. **T563, major: panic during a resume** (Windows executables, `--panic unwind`): a local created after the first yield is never dropped (gen_unwind: 21, right 321), and the state is not set to
   `STATE_COMPLETE` (SPEC-62 AXS-GEN-004 (2)).
3. **T558s, major: CI red** — correct programs rejected with `AX_PAT_NON_EXHAUSTIVE`, wrong advice in a help text. Details in T558w.
4. **Process**: `core.hooksPath` is `/dev/null` in your environment, so the commit hook does not run (AGENTS.md rule 9). No bad commit was found in this batch.

## What to do
1. `git pull --ff-only` on `muse`. Do T558w first (`ci_fix`), push, wait for green CI.
2. Then T563a (Opus or your strongest model, drop flags are where tests pass and memory is still wrong).
3. `muse_batch.py ready T588y T563 T599a T558s T599e T558w T563a`, then `muse_batch.py wait`. No other task before that.
