# unblock-T558 — cycle 2: field rule fixed, scope split, memory-safety and wrong-equality fixes given owners

## Tóm tắt
T558 bị chặn sau 3 lần QA không đạt. Đây là vòng gỡ chặn cuối (2/2), nên phạm vi được thu về đúng phần đã làm gần xong.
- **T558 (ưu tiên 10, chạy trước):** chỉ còn hai việc trong `derive_check.ax`: áp dụng bảng quy tắc trường mới (ví dụ `f64`
  được `PartialEq`, không được `Eq`/`Ord`/`Hash`) và bỏ phần kiểm tra chạy theo hàm mũ.
- **T558a (ưu tiên 11):** lỗi an toàn bộ nhớ có từ trước: `W<NonCopy>` bị coi là `Copy`, một giá trị bị drop hai lần trong mã an
  toàn. Tách riêng vì ảnh hưởng ownership của mọi chương trình. Test tái hiện được giữ, đánh dấu `xfail: T558a`.
- **T558b (ưu tiên 12):** `E.A == E.B` với `@derive(PartialEq)` đang trả về `true` (sai âm thầm). Task này thay bộ sinh mã ghép
  chuỗi trong `parse.ax`. Đây là gạch đầu dòng thứ nhất trong phạm vi cũ của T558, **chưa được làm**; 17 yêu cầu liên quan đã
  chuyển theo.
- **T558c, T559a:** gỡ BOOTSTRAP-SHORTCUT; bổ sung impl còn thiếu trong std.
- **Bộ nhớ (từ gate T790):** T793 kiểm tra B6 tự động, T794 giảm bộ nhớ khi axiom0 biên dịch axiomc1 (đang 4262/4608 MB), T795 đo
  lại thời gian B6 lúc máy rảnh, trước T323.
- Không yêu cầu nào bị bỏ. Quyết định ghi ở ADR-0066. Nên xem lại: chương trình đang sao chép `W<NonCopy>` sẽ bị báo lỗi sau
  T558a.

## Decision (cycle 2)
Classification: TYPE B, plus one TYPE C rule (conditional `Copy`). ADR-0066 has the options in full.

| Point | Options considered | Chosen |
|---|---|---|
| 1. Field rule | trait solver for everything; accept all non-ADT types; fixed table | Table per trait and type class (SPEC-61 AXS-RFL-021 §3); an explicit impl found by the solver widens it, except for `Copy` |
| 2. Generic `Copy` double drop | inside T558; separate task; forbid generic `@derive(Copy)` | T558a, opus, right after T558. It needs a std audit and a decision about generic bodies, and a regression there would park T558's 40 finished files |
| 3. Wrong derived bodies | patch the text generator; leave to T559; one compiler task | T558b, opus, right after T558. T559 had no compiler file in `paths:` and now builds on T558b |
| 4. Scope bullet 1 | extend T558's paths; split | Split: stated as not done, moved to T558b. REQ-CORE-643..650, 653..659, 2145, 2146 moved with it; 2177 shared with T558a; 2147..2149 (properties of reflection) recorded on T557 |
| 5. Exponential check | defer; fix in T558 | In T558: it is the same function. T558c retires the shortcut |

T558 changes: `paths:` narrowed to files it really edits, priority 178 -> 10, model opus, `timeout_min` 300. Its acceptance requires the
complete `taskgate` run, because round 2 was stopped after 6 of 492 ids.

### Collision check (files with T558's uncommitted edits)
- T581 locks `compiler/diag/code.ax`: now depends on T558.
- T514p shares no file with the narrowed T558, but locks `compiler/types/types.ax`: now depends on T558a.
- Also found and given the dependency on T558: T058, T528a, T531, T563 (parked), T571, T578, T579. Other overlapping tasks wait
  behind T313, which depends on T528a. The running T528 shares no path with T558.

### Memory follow-ups (T790 gate)
- T793: B6 in `memgate --corpus full` and both full-run tiers (SPEC-76 AXS-MEM-003 amended), B5 warning at 970 MB.
- T794: stage-1 peak commit was 4010 MB in the T557 build, 4237 MB in the T790 gate and 4262 MB in the T558 round-2 build. Target 3400 MB by
  a reduced stage-1 bundle, or the seed compiler as fallback. The cap is not raised. T314 waits for it, because P14 tasks grow the bundle.
- T795: priority 5 (runs alone), after T322, required by T323.

### Not verified
- No compiler was built and no test was run in this unblock. The code findings come from the QA report and from reading the source.
- T558b does not fix how arrays, tuples and aliases are handled in derived bodies; it states the required result and one possible design.

### Checks
`taskctl.py lint` OK for the 9 new or rewritten task files, `unblock T558` OK, `validate` OK (910 tasks), `harness_check.py` HARNESS OK,
`reqcov.py --strict` COVERAGE OK. `gatecheck.py` was started without `--no-run` by mistake and stopped after about two minutes; no
result from it is used.

---

# Cycle 1 (2026-12-21) — Missing paths for @derive diagnostics, HIR/typeck wiring, and selfhost bundle generators

### Tóm tắt (vòng 1)
T558 bị chặn trước khi sửa mã vì trường `paths:` ban đầu chỉ liệt kê hai mô-đun mới (`compiler/hir/derive.ax`,
`compiler/types/derive_check.ax`), `compiler/mir`, và hai thư mục test (`tests/ui/derive`, `tests/mir/derive`), nên
không thể khai báo 3 mã chẩn đoán bắt buộc theo `SPEC-61 AXS-RFL-050` (`AX_DERIVE_FIELD_BOUND`,
`AX_DERIVE_CONFLICT`, `AX_DERIVE_CYCLE`), không thể gắn `GenProvenanceId` vào cấu trúc HIR/types, và không thể nối
hai mô-đun mới vào `compiler/hir`, `compiler/types` cũng như các script sinh bundle selfhost.

Đây là lỗ hổng khai báo `paths:` thuần túy (TYPE A — không thay đổi đặc tả, không cần ADR). Architect đã rà soát toàn
bộ các tệp liên quan để tránh tái chặn vòng 2, xác nhận không trùng bất kỳ tệp nào thuộc `paths:`/`locks:` của T789
đang chạy (`compiler/driver/*`, `compiler/build`, `compiler/incremental`, `compiler/link`, `tools/build_axiomc.py`,
`tools/bootstrap.py`, `tests/build/low_memory`, `tests/perf/memory`), cập nhật `paths:` cho T558 và mở khóa T558 về
trạng thái `todo`.

### Decision (cycle 1)
Classification: TYPE A (path-declaration gap). `SPEC-61` (`AXS-RFL-020..023`, `AXS-RFL-050`) already defines the exact
contract; no spec change or ADR is required.

Options considered:
1. Add only the minimal paths requested in `T558-report.md` (omitting `compiler/hir/hir.ax`, `compiler/types/types.ax`,
   and `tests/selfhost/bundle_common.py`). Rejected: attaching `GenProvenanceId` to HIR items/files, replacing the
   bootstrap `sv_is_derive` hook in `compiler/types/types.ax`, and updating the full-pipeline module list /
   `SPLIT_SUBMODULES` in `tests/selfhost/bundle_common.py` would risk a second path-gap block.
2. **Chosen: complete, audited `paths:` expansion for T558.** Added all files T558 needs to edit with zero overlap with
   running task T789:
   - Diagnostics: `compiler/diag/code.ax` (`compiler/diag/format.ax` delegates to `diag_code_name` and `compiler/diag/mod.ax` does not enumerate codes, so neither needs edits).
   - HIR & provenance: `compiler/hir/hir.ax`, `compiler/hir/mod.ax`, `compiler/hir/lower.ax`, `compiler/hir/derive.ax`.
   - Types & derive checking: `compiler/types/types.ax`, `compiler/types/mod.ax`, `compiler/types/typeck.ax`, `compiler/types/check/items.ax`, `compiler/types/derive_check.ax` (`compiler/traits/solver.ax` already scans `HIR_ITEM_IMPL` items from `hir.items`, so no traits edit is required).
   - MIR & tests (retained): `compiler/mir`, `tests/ui/derive`, `tests/mir/derive`.
   - Selfhost bundle generators: `tests/selfhost/bundle_common.py` plus all 14 `tests/selfhost/<area>/gen_*_tests.py` files that include `compiler.hir.lower` or `compiler.types.typeck` (`backend`, `driver`, `drop`, `hir`, `interp`, `interp_opt`, `lir`, `mir`, `opt`, `own_mir_verify`, `resolve_hir`, `typeck`, `typeck_traits`, `verify`). The remaining 3 generators referencing `compiler.hir`/`compiler.types` (`abi`, `isel`, `types`) only include `compiler.hir.hir` / `compiler.types.{types,layout,exhaust}` and do not require edits.

Checks:
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T558-e14-2-typed-derive-expansion-provenance-reverify.md` — OK
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T558` — unblocked T558 (`status: todo`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` — OK (902 tasks)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` — HARNESS OK

### Files of cycle 1 (already committed)
- _workspaces/tasks/todo/T558-e14-2-typed-derive-expansion-provenance-reverify.md
- _workspaces/reports/unblock-T558.md

## Files changed
- spec/decisions/ADR-0066-derive-field-rule-conditional-copy-generation.md
- spec/ROADMAP.md
- spec/SPEC-10-ownership.md
- spec/SPEC-61-reflection-derive.md
- spec/SPEC-76-performance-contract.md
- spec/invariants.md
- spec/requirements/CATALOG.md
- spec/requirements/OWNER.md
- _workspaces/tasks/done/T557-e14-2-compile-time-typeinfo-reflection-intrinsics.md
- _workspaces/tasks/todo/T058-dyn-trait-vtables-and-dynamic-dispatch.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T323-phase-p23-gate-v1-0-conformance-freeze-release.md
- _workspaces/tasks/todo/T514p-e13-3-panic-info-location-sub-mir-panics.md
- _workspaces/tasks/todo/T528a-e13-6-freestanding-fixed-address-emission-format-bin.md
- _workspaces/tasks/todo/T531-e13-7-image-overlay-hir-mir-oracle-module-map.md
- _workspaces/tasks/todo/T558-e14-2-typed-derive-expansion-provenance-reverify.md
- _workspaces/tasks/todo/T559-e14-2-std-reflect-and-derive-debug-eq-hash-serialize.md
- _workspaces/tasks/todo/T560-e14-2-reflection-derive-conformance-suite.md
- _workspaces/tasks/todo/T563-e14-3-generator-mir-state-machine-drop-oracle.md
- _workspaces/tasks/todo/T571-e14-5-typeck-mir-index-autoderef-view-mut-view.md
- _workspaces/tasks/todo/T578-e14-1-comptime-cache-in-const-evaluator-production.md
- _workspaces/tasks/todo/T579-e14-1-pe-specialize-table-inline-never-const-chains.md
- _workspaces/tasks/todo/T581-e14-1-if-comptime-const-condition-branch-elision.md
- _workspaces/tasks/todo/T729-e17-8-fuzz-coordinator-worker-runner-derive-arbitrary.md
- _workspaces/tasks/todo/T558a-e14-2-conditional-copy-generic-instances.md
- _workspaces/tasks/todo/T558b-e14-2-structural-derive-generator-correct-bodies.md
- _workspaces/tasks/todo/T558c-e14-2-retire-derive-copy-bootstrap-pod-shortcut.md
- _workspaces/tasks/todo/T559a-e14-2-std-core-trait-impls-primitives.md
- _workspaces/tasks/todo/T793-e18-8-b6-low-memory-regression-gate.md
- _workspaces/tasks/todo/T794-e18-8-axiom0-stage1-memory-headroom.md
- _workspaces/tasks/todo/T795-e18-8-idle-machine-b6-wall-time.md
- _workspaces/reports/unblock-T558.md
