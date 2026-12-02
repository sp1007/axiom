# unblock-T505 — native dynamic `@addr` fn placement and SPEC-50 gaps

## Tóm tắt
T505 (bộ conformance E13.1 / REQ-OWNER-008) bị chặn vì `@addr(<biểu thức không phải literal>) fn` chạy native trả về
địa chỉ code thật thay vì địa chỉ đặt (`lb_fn_placed_addr` chỉ đọc literal nguyên; T504 đã ghi là hoãn), trong khi
oracle đúng. Đây là lỗi cài đặt (loại A): SPEC-50 đã quy định đủ (AXS-UNS-023(c), 024, 025), nên không cần ADR.
Quyết định: tạo hai task tiền đề và để T505 phụ thuộc vào chúng, KHÔNG dùng `xfail` — REQ-OWNER-008 là yêu cầu của chủ
dự án và tiêu chí nghiệm thu của T505 ghi rõ `@addr(base + 0x100)` trên `fn` phải khớp oracle/native; chấp nhận kèm xfail
sẽ là chứng nhận sai.
- T504a (backend): đặt hàm tại địa chỉ hằng-biểu-thức và địa chỉ động (`fn_addr(foo) + off`, `static_addr(S) + off`)
  bằng ô địa chỉ runtime + trampoline, khởi tạo trước `main`.
- T501a (semantics, opus): ép kiểu `fn` an toàn → `unsafe fn` (chiều ngược lại báo `AX_TYPE_MISMATCH` ở typeck, không
  phải lỗi verifier), hai chẩn đoán `AX_UNSAFE_MISALIGNED_AT` / `AX_UNSAFE_INVALID_AT_LAYOUT`, và chấp nhận
  `static_addr` trong biểu thức `@addr` của hàm.
T505 giữ nguyên công việc trên đĩa, chạy lại sau khi hai task xong và bổ sung test cho các phần mới.

## Blocker
`tests/conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_dynamic_addr_fn.ax` fails native/native-O1 (36/38 legs pass).
Root cause in `compiler/lir/builder.ax` `lb_fn_placed_addr` (literal-only; T504-report "Deferred"). Extra findings F1
(fn → unsafe fn coercion rejected by the verifier with `AX_VERIFY_TYPE_MISMATCH`; spec rule is SPEC-50 AXS-UNS-004 rule 3,
the T505 report cited AXS-UNS-003), F2 (two SPEC-50 diagnostic codes missing), F4 (`@addr(static_addr(S) + off) fn`
rejected with `AX_CONST_OVERFLOW`, contrary to AXS-UNS-024 rule 1 which lists `static_addr` as a dynamic address).

## Options considered
1. **Accept T505 with `xfail:` lines naming fix tasks.** Fast, but T505 covers REQ-OWNER-008 and its acceptance
   explicitly lists dynamic `@addr` on `fn` agreeing oracle/native; the phase would record an owner requirement as
   certified while native is wrong. Rejected.
2. **Widen T505 to fix the compiler itself.** T505 is a QA conformance task (owner axiom-qa, sonnet); codegen and typeck
   changes belong to the backend/semantics owners and to locks held by the running T464. Rejected.
3. **Prerequisite fix tasks; T505 depends on them (chosen).** T504a and T501a are independent of each other (can run in
   parallel once the scheduler frees their locks), each owns its own regression tests, and T505 re-runs its existing
   suite plus the newly enabled coverage. Cost: T505 waits for two small tasks; T501a's locks overlap T464's (the
   scheduler serialises).
4. F1/F2/F4 as standalone follow-ups not gating T505. Rejected: F2/F4 are AXS-UNS-024 (REQ-OWNER-008) and F1 is the
   unsafe-fn rule the suite certifies; E13.1 exit should not close with known spec violations in its own area.

## Decision
- New `T504a` (P13, axiom-backend, sonnet, priority 152, depends T504): native constant-expression and dynamic `@addr`
  fn placement. Paths `tests/run/unsafe/addr_native/dynamic_fn`; locks `compiler/lir/builder.ax`,
  `compiler/driver/pipeline.ax`, `compiler/types/types.ax`, `compiler/mir/builder.ax`. Covers REQ-OWNER-008.
- New `T501a` (P13, axiom-semantics, opus, priority 152, depends T501): F1 + F2 + F4. Paths
  `tests/ui/unsafe/fnptr_coercion`, `tests/ui/unsafe/addr_align_layout`, `tests/run/unsafe/fnptr_coercion`; locks on
  typeck/types/layout, hir lower, mir builder, verifier, own/unsafe, diag code. Covers REQ-OWNER-008, REQ-FFI-014.
- `T505`: depends += T504a, T501a; "Resume notes" section added (keep on-disk suite, no `xfail`, add coverage for
  F1/F2/F4); unblocked (status todo).
- ROADMAP change log entry. No ADR (TYPE A; the spec already decides every point).
- Checks: `taskctl.py lint` (3 files) OK, `taskctl.py validate` OK (798 tasks), `harness_check.py` HARNESS OK,
  `reqcov.py --strict` COVERAGE OK.

## Risk
- T505's suite is untracked on disk; a cleanup of untracked files would lose it (it is under T505's `paths:`, so the
  snapshot carries it when T505 restarts).
- T501a is serialised behind T464 (typeck/mir/verifier locks).

## Files changed
- _workspaces/tasks/todo/T504a-fix-native-dynamic-addr-fn-placement.md
- _workspaces/tasks/todo/T501a-fix-unsafe-fnptr-coercion-and-addr-align-layout-diags.md
- _workspaces/tasks/todo/T505-e13-1-unsafe-ub-ffi-req-owner-008-conformance.md
- spec/ROADMAP.md
- _workspaces/reports/unblock-T505.md
