# T499e — Plan: remediation of the external review (2026-12-03)

## Tóm tắt
- Bản nhận xét bên ngoài về repo công khai có 7 ý; orchestrator đã kiểm chứng. Quyết định ghi trong
  `spec/decisions/ADR-0054-external-review-remediation.md`, tạo epic mới **E12.6 Vệ sinh kỹ thuật** (xuyên suốt, không
  thuộc điều kiện thoát của P12; gate T312 không phụ thuộc).
- **CI công khai** → T499f (GitHub Actions `windows-latest`: bootstrap axiom0 → axiomc với `--stage 3`, fixed point
  Stage-2 = Stage-3 (`FIXED-POINT ... OK`), tập test cố định `tests/ci-hosted.list`, mục tiêu ≤ 2 giờ (bootstrap local đã
  ≈ 19 phút; T499f phải đo), giới hạn 240 phút, không chạy full suite; release zip khi
  gắn tag; badge). Linux (T066a) và qemu aarch64/riscv64 (T680a) thêm sau khi P16 có các target đó.
- **Dung lượng repo** → T499n: bundle selfhost thôi commit, sinh lại từ nguồn khi cần (stamp), gỡ khỏi index; không
  viết lại lịch sử, không force-push. Lệnh accept của chính T499n stage việc gỡ 167 file khỏi index
  (`git update-index --force-remove`, giữ file trên đĩa), có phép thử trong `selftest.py`. `_workspaces/` giữ nguyên (nhật ký kiểm toán). README ghi `--filter=blob:none`.
- **File khổng lồ** → T499h–T499m: tách `typeck.ax`, `mir/builder.ax`, `interp/interp.ax`, `driver/pipeline.ax` vào thư
  mục con cố định, từng bước một (chuỗi phụ thuộc), ưu tiên 183–188 sau mọi task P12/P13 hiện có; chứng minh trung lập
  hành vi bằng fixed point + `tools/refactor_equiv.py`. 13 task đang khoá các file này được khoá thêm thư mục con mới.
- **Tên module** → T499g: giữ tên, viết `compiler/README.md` (bản đồ module, quy tắc core vs session layer, công cụ
  debug) + chú thích đầu file session layer + mục trạng thái trong README.
- **Showcase** → T499o: `examples/` (wc, grep, json_fmt) có test interp + native, mục Examples trong README. Benchmark
  C/Rust để sau core (quyết định của chủ dự án).
- **LICENSE**: không đổi, không tạo task — xem ghi chú bên dưới; quyết định thuộc về chủ dự án.

## Findings → decisions → tasks
| # | Finding (verified) | Decision (ADR-0054) | Tasks | Priority / order |
|---|--------------------|---------------------|-------|------------------|
| 1 | No public CI | D1: hosted subset on `windows-latest`, `build_axiomc.py --stage 3` fixed point, ≤ 120 min target / 240 min timeout (measured by T499f), release on tags, badge; never the full suite | T499f; later T066a (Linux, after T066), T680a (qemu, after T664/T680) | 145 (first) |
| 2a | 167 committed bundles, 121 MB | D2: build products, regenerated on demand with a stamp; T499n's own accept stages the index-only removals (no history rewrite) | T499n (depends T499f) | 147 |
| 2b | `_workspaces/` tracked | D2: stays (audit trail); stray root files ignored; README light-clone hint | T499g (ignore + hint) | 146 |
| 3 | Monolith files | D3: sequential behaviour-neutral splits into `compiler/types/check/`, `compiler/mir/lower/`, `compiler/interp/exec/`, `compiler/driver/stages/` | T499h → T499i → T499j → T499k → T499l → T499m | 183–188, one at a time |
| 4 | Confusing module pairs | D4: keep names; module map + rule + headers | T499g | 146 |
| 5 | No showcase | D5: 3 real CLI examples with tests; benchmarks after core | T499o | 148 |
| 6 | Licence NOASSERTION | D6: no change, no task | — | — |
| 7 | "Author understanding" | Not a task: module map + design notes + existing debug tooling (MIR/LIR dumps, `inspect`, encoder cross-check with GNU as/objdump) | covered by T499g | — |

## Scheduling under the 2-agent limit
- The four cheap items (T499f, T499g, T499n, T499o) sit at priorities 145–148, just ahead of the current P12/P13 band
  (149–182): each is one short sitting and touches no compiler source (T499g only adds comments), so they never hold a
  lock a P12/P13 task needs except `README.md`.
- The six splits are chained by `depends`, so at most one split occupies a slot; their priorities (183–188) put them after
  every current P12/P13 task, so they fill only otherwise idle slots and never starve phase work. Each holds the lock of
  its monolith for one sitting.
- Lock rule (ADR-0054 D3): tasks that edit a monolith also lock its new sub-directory. Updated now: T454b, T454c, T464a,
  T478, T499d, T552 (+`compiler/types/check`); T541 (+`compiler/mir/lower`); T1001, T534, T952, T963
  (+`compiler/interp/exec`); T959 (+`compiler/driver/stages`); T513 (all four).

## Hosted CI reliability rules (finding 1, "which tests are reliable")
- Excluded by rule: `perf/**` (host-load sensitive; T493a's `perf/own_scaling` failed 8.13 > 8.00 under load), every
  baseline id, heavy selfhost bundles, tests needing GNU ld / WSL / QEMU.
- Budget: local Stage-1/2/3 alone ≈ 19 min; target ≤ 120 min for the job, `timeout-minutes: 240`; T499f measures and
  records real times.
- `--timeout-scale 3` and `-j 2` on the 4-vCPU hosted machine; the inner stage-1 oracle timeout already follows
  `--timeout-scale` (T548a), so no special case is needed for it.
- A hosted failure becomes a fix task for the owning area; the list is never weakened to make CI green (R9 spirit).

## Licence note for the owner (finding 6; no task)
GitHub's licence detector (licensee) reports `NOASSERTION` because `LICENSE` is a modified Apache-2.0 text (sections 3–4
retitled "Mandatory Author Attribution …", appendix replaced by a copyright line with "All Rights Reserved"). If the
owner wanted GitHub to show "Apache-2.0", the unmodified Apache-2.0 text in `LICENSE` with the attribution requirement
kept in `NOTICE` would achieve it — Apache-2.0 §4(d) already obliges redistributors to carry the `NOTICE` attributions.
Note also that "All Rights Reserved" next to an open-source grant may confuse readers. This is the owner's legal
choice; nothing was changed and no task was created.

## Not planned (by owner decision)
- No git history rewrite / force-push for `docs/chats` or bundles (owner, 2026-12-03); the current `.git` size is
  accepted, the blobless-clone hint mitigates clone time.
- No C/Rust benchmarks or backend optimisation now (owner: after the core tasks; P15 keeps them).
- HTTP server example waits for `std.net` (E21).
