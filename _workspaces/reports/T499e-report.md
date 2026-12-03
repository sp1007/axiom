# T499e — report (round 0)

## Tóm tắt
Đã lập kế hoạch xử lý bản nhận xét bên ngoài: ADR-0054 (quyết định cho từng điểm 1–6, epic mới E12.6), 12 task mới
(P12: T499f CI công khai, T499g bản đồ module, T499n bundle thôi commit, T499o examples, T499h–T499m tách 4 file khổng lồ
nối tiếp nhau; P16: T066a job Linux, T680a job qemu), thêm khoá thư mục con mới cho 13 task đang chờ, ghi nhật ký
ROADMAP, báo cáo kế hoạch `_workspaces/reports/T499e-plan.md`. LICENSE không đổi (chỉ ghi chú cho chủ dự án).

## Summary
- ADR `spec/decisions/ADR-0054-external-review-remediation.md` (number reserved via `taskctl.py adr-next`), Type B,
  Revisit: yes for D2 (bundles out of git).
- New tasks: T499f (145), T499g (146), T499n (147, depends T499f, opus/opus), T499o (148), T499h→T499i→T499j→T499k→
  T499l→T499m (183–188, chained, opus/sonnet), T066a (P16, depends T066, T499f), T680a (P16, depends T066a, T664,
  T680). All `covers: []` (process work, no requirement), all linted.
- Existing todo tasks: lock of the new split sub-directories added (ADR-0054 D3 lock rule).
- ROADMAP: E12.6 epic in §3 P12, E16.9/E16.7 task lists, change-log row 2026-12-04.
- Checks: `taskctl.py validate` OK (826 tasks); `harness_check.py` HARNESS OK (only the pre-existing optional guard-hook
  WARN); `reqcov.py --strict` COVERAGE OK, gaps 0.
- Not touched: `docs/`, `LICENSE`, `.claude/settings.json`, `.github/` (created by T499f). Nothing committed or pushed.

## Spec deviations
None.

## Risks
- T499n changes the harness bundle regime (accept/snapshot/REGATE); flagged Revisit in ADR-0054. It requires a
  byte-identical regeneration-from-empty proof before untracking.
- Split tasks move thousands of lines each; behaviour neutrality is proven by the fixed point plus
  `tools/refactor_equiv.py` (MIR dumps and native executables byte-identical over the run/diff corpus).
- Hosted CI duration is estimated, not measured; T499f records real timings and sizes the list to ≤ 60 min of tests.

## Round 1 (QA fixes, `_workspaces/reports/T499e-qa.md`)
- F1: CI bootstrap is `build_axiomc.py --out build-ci/build --stage 3 --force` (the default `--stage 2` never builds
  Stage-3; `--force` disables the seeded B==C check); the job fails unless `FIXED-POINT (...) OK` is printed. Fixed in
  ADR-0054 D1, T499f, T499e-plan.md, ROADMAP change-log row.
- F2: T499n now names the untracking mechanism — its accept stages an index-only removal
  (`git update-index --force-remove`, like the `retired` path but keeping the file) for every manifest entry tracked at
  HEAD and newly ignored; a `selftest.py` case; acceptance checks the accept dry run. ADR-0054 D2, plan, ROADMAP updated.
- Notes: ADR says "Thirteen" todo tasks; `golden` replaced by existing groups `mir`, `lex`; CI budget realistic (local
  Stage-1/2/3 ≈ 19 min; target ≤ 120 min, `timeout-minutes: 240`, T499f must measure and record); T499h gives
  `tools/refactor_equiv.py` `--jobs N` and `--sample K --seed S` (acceptance on the full corpus).
- Re-run: `taskctl.py validate` OK (826), `harness_check.py` HARNESS OK, `reqcov.py --strict` COVERAGE OK (gaps 0).

## Files changed
- spec/decisions/ADR-0054-external-review-remediation.md
- spec/ROADMAP.md
- _workspaces/reports/T499e-plan.md
- _workspaces/reports/T499e-report.md
- _workspaces/tasks/todo/T499f-public-ci-github-actions-windows-release.md
- _workspaces/tasks/todo/T499g-compiler-readme-module-map-session-layers.md
- _workspaces/tasks/todo/T499h-split-typeck-part1-items-patterns-coercion.md
- _workspaces/tasks/todo/T499i-split-typeck-part2-exprs-methods-thir.md
- _workspaces/tasks/todo/T499j-split-mir-builder-part1-places-rvalues.md
- _workspaces/tasks/todo/T499k-split-mir-builder-part2-control-match-drops.md
- _workspaces/tasks/todo/T499l-split-interp-exec.md
- _workspaces/tasks/todo/T499m-split-driver-pipeline-stages.md
- _workspaces/tasks/todo/T499n-selfhost-bundles-generated-not-committed.md
- _workspaces/tasks/todo/T499o-examples-real-cli-programs-readme-showcase.md
- _workspaces/tasks/todo/T066a-ci-linux-x86-64-hosted-job.md
- _workspaces/tasks/todo/T680a-ci-qemu-user-aarch64-riscv64-jobs.md
- _workspaces/tasks/todo/T454b-fix-generic-trait-dispatch-several-impls-same-self.md
- _workspaces/tasks/todo/T454c-reject-derive-copy-with-impl-drop.md
- _workspaces/tasks/todo/T464a-fix-simd-shuffle-selector-accepts-const-array.md
- _workspaces/tasks/todo/T478-e12-5-multiversion-clone-lowering-dispatcher-codegen.md
- _workspaces/tasks/todo/T499d-float-tls-initializer-expressions-and-fieldless-enum-float-consts.md
- _workspaces/tasks/todo/T552-e14-1-comptime-mir-eval-no-escape-const-static-init.md
- _workspaces/tasks/todo/T513-e13-3-freestanding-startup-sections-crt-free-link.md
- _workspaces/tasks/todo/T541-fix-extern-import-name-collides-with-axiom-method-symbol.md
- _workspaces/tasks/todo/T1001-e23-1-conformance-rule-db-semantic-trace-verifier.md
- _workspaces/tasks/todo/T534-e13-1-canonical-unsafe-asm-x64-hir-mir-lir-codegen.md
- _workspaces/tasks/todo/T952-e22-1-kernel-mir-simt-intrinsics-atomics-oracle-grid.md
- _workspaces/tasks/todo/T963-e22-4-host-gpu-intrinsics-devicemanager-vulkan-d3d12-drivers.md
- _workspaces/tasks/todo/T959-e22-3-agir-lowering-kernel-fusion-cfg-structurization.md

STATUS: COMPLETE round=1
