# unblock-T554 — view fields in lifted comptime aggregates

## Tóm tắt
T554 bị chặn vì một lỗi native nằm ngoài `paths:` của task: trường `view<[T]>` / `view<[Str]>` bên trong
aggregate `const`/`static` được lift giữ nguyên địa chỉ giả của interpreter (độ dài đúng, truy cập phần tử thì
segfault), và `view(STATIC_ITEM)` trong initializer bị từ chối nhầm bằng `AX_CONST_OVERFLOW`. Mọi phần còn lại
của T554 đã chạy đúng (16/16 test trong `tests/run/comptime_native`).
Quyết định: thu hẹp phạm vi T554 về đúng phần đã làm (thêm một test ghi nhận lỗ hổng với `native-after: T583`),
và tạo task mới T583 (axiom-backend, opus) sửa relocation cho trường view và chấp nhận `view(STATIC)` trong ba file
`compiler/backend/session.ax`, `compiler/driver/pipeline.ax`, `compiler/interp_opt/session.ax`.
Đây là lỗi triển khai (TYPE A): SPEC-60 AXS-CTM-011 và AXS-CTM-034 đã quy định rõ, nên không cần ADR.
T314, T555, T573 phụ thuộc thêm T583. Không bỏ yêu cầu nào; reqcov --strict vẫn đạt.

## Decision
Classification: TYPE A (implementation gap). SPEC-60 AXS-CTM-011 rule 1 item 3 already makes immutable views to a
`static`/`const` item or a promoted `.rdata` buffer liftable, and AXS-CTM-034 already requires `Addr64` relocations
for them. No spec text changes; no ADR.

Options considered:
1. Widen T554's `paths:` to the three files and send it back. Rejected: T554 is a `sonnet` test-verifiable task; the
   fix needs design judgement (interpreter address → item/blob mapping at the lift barrier, one shared relocation walker
   replacing two duplicated emitters) and collides with T578 (`interp_opt/session.ax` in its paths) and T499m
   (`pipeline.ax`). It would also delay the already-green placement/identity work.
2. Supersede T554 by two new tasks. Rejected: unnecessary churn; T554's id, covers and round-0 tests stay valid.
3. **Chosen: rescope T554 + new follow-up T583.** T554 keeps its 16 round-0 tests (uncommitted WIP in the main tree,
   left untouched) and adds one oracle-first gap test `view_field_in_const_aggregate.ax` with `native-after: T583`
   (interp passes now), then goes to its gate. T583 (P14, axiom-backend, opus/opus, depends T554) owns the fix in the
   three files plus `tests/run/comptime_native_views` and `tests/ui/comptime_native_views`, must flip the
   `native-after: T583` test, and checks address identity of `view(STATIC)` against the static.

Downstream: T314 (P14 gate), T555 (P14 conformance suite) and T573 (`embed_bytes` returns a lifted `view<[u8]>`/`Str`
into a promoted `.rdata` blob — the same mechanism) depend += T583.

Not filed: skipping emission of unreferenced user `comptime fn` bodies. It is dead code, not a VM; SPEC-60 only says
unused comptime declarations *may* be removed; T554's placement oracle already forbids interpreter/VM symbols.

Requirements: T583 covers REQ-CORE-2193 (COMPTIME-81 static data emitted into runtime sections), REQ-CORE-2305,
REQ-CORE-2310, REQ-CORE-2339, REQ-CORE-2340 (semantics independent of placement/optimisation, address-observable
statics); T554 keeps all of its covers. `reqcov.py --strict`: COVERAGE OK, gaps 0.

Scheduling note: `compiler/interp_opt/session.ax` is also in T578's paths and `compiler/driver/pipeline.ax` in
T499m's paths / locked by T578, T579, T514p; the files are in T583's `paths:` (locks are not snapshotted), so the
scheduler serializes these tasks.

Checks: `taskctl.py lint` (T583) OK; `taskctl.py unblock T554` → todo; `taskctl.py validate` OK (883 tasks);
`harness_check.py` HARNESS OK; `reqcov.py --strict` COVERAGE OK.

## Files changed
- _workspaces/tasks/todo/T554-e14-1-native-materialization-comptime-tables-sections.md
- _workspaces/tasks/todo/T583-e14-1-native-relocation-view-fields-lifted-aggregates.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T555-e14-1-comptime-partial-eval-conformance-suite.md
- _workspaces/tasks/todo/T573-e14-1-sandboxed-comptime-asset-embedding-embed-bytes-str.md
- spec/ROADMAP.md
- _workspaces/reports/unblock-T554.md
