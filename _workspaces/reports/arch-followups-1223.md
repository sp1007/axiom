# Follow-ups of the T528a, T558b, T559a and T794 gates (2026-12-23)

## Tóm tắt
- T528a còn hai điểm mở. F2 (hàm ghim ở địa chỉ như 0x1000 bị bỏ im lặng) thành task riêng T528b, ưu tiên 10. Lỗi rộng hơn báo cáo: `@align(256) fn` bình thường ở
  profile hosted cũng không link được. F3 (ảnh PE freestanding có thêm `.obj` thì không ghim được địa chỉ nào) sửa ngay trong T528a, vì mọi địa chỉ PE biểu diễn được đều nằm trên 4 GiB.
- Bảy task mới khác: T528c (hàm `extern` không thân tại địa chỉ cố định), T528d (dọn phần liên kết địa chỉ cố định), T558d (sinh mã `@derive` khi biên dịch gia tăng và song song), T558e (thao tác derive gọi
  đúng phương thức của trait), T559b (`Clone`, `PartialOrd`, `Default` cho tuple), T599a (enum trên 256 biến thể làm compiler tràn stack), T599b (`Str` không đánh chỉ số được).
- REQ-CORE-643..647, 649, 650 chuyển từ T558b sang T558d; T558b giữ 648. Không yêu cầu nào bị bỏ.
- T796 chỉ còn việc ghi lại danh sách hàm stub, vì `stage1_bootstrap` đã được sửa trong T794 vòng 1.
- Các lỗi đều đã được chạy lại bằng chương trình nhỏ với compiler có sẵn trong snapshot; không build compiler nào, không sửa code hay test.

## 1. T528a
| Point | Options | Decision |
|---|---|---|
| F2: attribute integer read as an intrinsic code | in T528a (needs `mir/builder.ax`, which T558b edits); own task | **T528b**, priority 10, depends on T528a (its xfail line) and T558b |
| F3: no pin in a freestanding PE with an extra input | document it; own task; fix in T528a | **Fix in T528a round 1**, ADR-0065 D5. The link function already handles `.obj`, archives and libraries; it needs the module from the `ObjModel` instead of a COFF copy. A limitation would contradict ADR-0065 D2 |

If the F3 change needs more than the link function and its callers, the engineer reports it instead of widening the scope.

## 2. Reproduction and tasks
Programs ran with `build-snap-T528a/build/axiomc2.exe`, and with the T794 or T558b snapshot compiler where stated in the task. No open task covered these defects.

| Item | Result | Task |
|---|---|---|
| Bodyless placed `extern` function | Confirmed for the item form and the block form. SPEC-02 already allows the item form. Decision: one spelling, the item; `@at` in an `extern` block is `AX_ADDR_BAD_TARGET` | T528c; T531 also needs it |
| Enum variant index 256 and above | Confirmed: 0xC00000FD in `check` and `run --interp`, V255 works. Payload variants fail differently. Likely cause, from the code: variant index and intrinsic code share one table | T599a |
| T528a-qa notes | Pins on one page can give a writable and executable section: rejected from now on (ADR-0065 D6). Overlap data and COFF relocation offsets: fix. Raw image limit of 256 MiB: documented in SPEC-55. These notes are QA's; I did not run them again | T528d |
| Diagnostics | `AX_LINK_AT_UNPLACEABLE` and `AX_DRIVER_FORMAT_UNSUPPORTED` added to `spec/diagnostics.md` and SPEC-55. The spec has no numeric codes, so 141 to 349 needs no edit | done |
| REQ-CORE-643..650 | See below | T558d |
| Inherent method next to the trait method | Confirmed at the derive argument. Rule added: SPEC-61 AXS-RFL-021 rule 5 | T558e |
| `(1, d) == (1, e)` drops the elements in `eq` | Confirmed: four drops instead of two | T589, acceptance added |
| T559a: `Str` indexing | Confirmed. `Str` is not indexable (SPEC-03 AXS-SEM-042). Also found: the coercion `Str` to `view<[u8]>` fails in the verifier for locals and literals, and `std.text.chars.decode_str_char_at` does not compile | T599b |
| T559a: `PartialOrd`, `Default` for tuples | `Clone` is missing too | T559b |
| T796 | `stage1_oracle.py` is in T794's paths and is being changed there | narrowed; depends on T528a too |

**REQ-CORE-643..650.** T558b shows only full builds, and the compiler regenerates every impl each time. A cache for compiler-generated impls was rejected: generating one is cheaper than
checking a key (a judgement, not a measurement). What stores generated results is the fingerprints of `compiler/incremental` and the comptime cache of T578 with the reflection derives of T559, so T558d proves the rules there and
depends on T559 and T578. REQ-CORE-649 is a permission; T558d proves the property behind it, that the generator gives the same result in any order and on two threads. REQ-CORE-648
(determinism) is proven by T558b.

## Notes for the orchestrator
- `T558b-*.md` in `doing/` also contains uncommitted edits by the orchestrator; committing this list commits them too.
- T559a's report is not finished; only its two follow-ups written so far are handled.
- After T528a round 1, `AX_LINK_AT_UNPLACEABLE` may also be used for F1 (section count, header size); the row in `spec/diagnostics.md` covers it.

## Checks
`taskctl.py lint` on the new and rewritten task files: OK. `taskctl.py validate`: OK (931 tasks). `harness_check.py`: HARNESS OK. `reqcov.py --strict`: COVERAGE OK, 0 gaps.

## Files changed
- _workspaces/reports/arch-followups-1223.md
- _workspaces/tasks/doing/T558b-e14-2-structural-derive-generator-correct-bodies.md
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T528b-e13-6-attribute-integer-not-intrinsic-marker.md
- _workspaces/tasks/todo/T528c-e13-6-bodyless-extern-fn-overlay-front-end.md
- _workspaces/tasks/todo/T528d-e13-6-fixed-address-link-hygiene.md
- _workspaces/tasks/todo/T529-e13-6-fixed-address-vector-uart-conformance.md
- _workspaces/tasks/todo/T531-e13-7-image-overlay-hir-mir-oracle-module-map.md
- _workspaces/tasks/todo/T558d-e14-2-derive-generation-identity-incremental-parallel.md
- _workspaces/tasks/todo/T558e-e14-2-derived-operations-call-trait-method.md
- _workspaces/tasks/todo/T559b-e14-2-tuple-impls-clone-partial-ord-default.md
- _workspaces/tasks/todo/T560-e14-2-reflection-derive-conformance-suite.md
- _workspaces/tasks/todo/T589-e14-6-reject-move-out-of-view.md
- _workspaces/tasks/todo/T599a-e14-6-variant-index-separate-from-intrinsic-code.md
- _workspaces/tasks/todo/T599b-e14-6-str-is-not-indexable.md
- _workspaces/tasks/todo/T796-e18-8-stage1-tests-on-axiomc2-refresh-stub-list.md
- spec/ROADMAP.md
- spec/SPEC-03-core-semantics.md
- spec/SPEC-55-fixed-address-declarations.md
- spec/SPEC-61-reflection-derive.md
- spec/decisions/ADR-0065-fixed-address-image-emission.md
- spec/diagnostics.md
- spec/requirements/CATALOG.md
