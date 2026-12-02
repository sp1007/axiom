# Full run 8 — Tier 2 (full-nocache), triggered by phase gate T311

## Tóm tắt
Lượt quét Tier 2 bắt buộc sau cổng P11 (T311) không được chạy lại riêng. Lượt chạy toàn bộ suite mà
T311 vừa thực hiện được ghi nhận làm lượt quét này: đủ 7503 test, gồm 219 test selfhost, `--no-cache -j 2`.
Có 2 test hỏng, đều do máy bận: chúng đạt khi chạy riêng, và đã có task sửa là T493a và T548a.
Không có id hỏng mới nằm ngoài baseline. Các commit nhận sau mốc này (T449f, T501a, T465) đều đã qua
cổng riêng, và architect đã chạy lại P11, `gnu_ld_run` và các nhóm selfhost liên quan trên `2cbe6e7a`.

## Decision (orchestrator, 2026-12-03)
- Trigger: `fullrun.py due` → full-nocache, because phase gate T311 was accepted (commit 21c9275e).
- T311's re-gate (attempt 2) had just run exactly this tier on HEAD `450e97ca`, finishing 02:34. It covered the complete suite (7503 ids incl. all 219 `tests/selfhost/**`) with `--no-cache -j 2`. The evidence is in `_workspaces/artifacts/T311-r2/` and the script in `_workspaces/artifacts/T311-r2-full.sh`.
- Re-running the same tier now would cost about 4–5 h of machine time plus agent quota (owner constraint 2026-12-02: max 2 agents, save quota) and would add little evidence. The run is therefore credited as full run 8.

## Results (from T311-r2, audited by the architect in `_workspaces/reports/T311-qa.md`)
- 7503 ids / 7526 results: PASS 7487, FAIL 2, SKIP 30, XFAIL 7. No crash, timeout-as-failure or xpass outside the two below.
- `perf/own_scaling/own_scaling.test`: ratio 8.13 vs limit 8.00 under 3-agent load; alone it passes 3/3 (ratio 5.77). The pre-T464 compiler gave 8.20 in the same window, so there is no regression. Fix task: **T493a**.
- `selfhost/stage1/stage1_bootstrap.test`: fixed 300 s inner timeout (`stage1_oracle.py:554`) expired under load; it passes alone. Fix task: **T548a**.
- 7 XFAIL in `tests/std/num` name `xfail: T454`, which is done. Re-owned by **T454a** and **T454b**; the P12 gate depends on both.
- Baseline: no new failing id outside `_workspaces/baseline-failures.txt`.

## Commits after the run's base (450e97ca → 21c9275e)
| Commit | Task | Coverage |
|---|---|---|
| 2349b140 | T449f (tools/affected_map.txt only) | own architect gate |
| 2cbe6e7a | T501a (types, verify, diag, hir, mir) | own gate: 743/746, 81 selfhost ids; architect re-check on 2cbe6e7a: P11 205/205, gnu_ld_run, selfhost groups types/verify/diag/hir/mir 35/35 |
| 56c1ef90 | T465 (interp, const_fold, interp_opt) | own gate: 1479 pass incl. conformance/p11 (only the litmus failure, which T311 fixes) and 34 bundles_current groups |
| 21c9275e | T311 (tests/conformance/p11, reports) | this gate |

## Verdict
No new failing ids → `fullrun.py finish --clean`. Before the next Tier 1/Tier 2 sweep, T493a and T548a must remove the two load-sensitive failure modes.
