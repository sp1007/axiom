# ADR-0054 — Remediation of the external review: public CI, repo weight, monolith files, module map, showcase

Status: accepted (2026-12-04, architect; owner-delegated decision, planning task T499e). Type B (engineering process and
code organisation; no language semantics change). New cross-cutting epic **E12.6 Engineering hygiene** (ROADMAP §3 P12,
change log 2026-12-04). Implementation: T499f, T499g, T499n, T499o, T499h–T499m (P12), T066a, T680a (P16).

## Tóm tắt
- Ngày 2026-12-03 chủ dự án chuyển một bản nhận xét bên ngoài về repo công khai; orchestrator đã kiểm chứng từng ý. ADR
  này quyết định cách xử lý từng điểm và tạo epic mới E12.6 (vệ sinh kỹ thuật, xuyên suốt) để các task có chỗ trong
  roadmap (R4).
- **CI công khai (T499f):** GitHub Actions trên `windows-latest`: build axiom0 → axiomc với `--stage 3` để kiểm tra
  fixed point (Stage-2 = Stage-3 từng byte, dòng `FIXED-POINT ... OK`), chạy một **tập con cố định, tất định** (smoke với
  seed cố định, archcheck, vài nhóm run/ui/diff/mir được liệt kê trong `tests/ci-hosted.list`). Riêng bootstrap
  Stage-1/2/3 ở máy local đã ≈ 19 phút, nên mục tiêu cả job ≤ 2 giờ, giới hạn 240 phút, T499f phải đo thực tế — **không**
  chạy full suite nhiều giờ (giới hạn 6 giờ của GitHub). Bỏ các test nhạy tải (`perf/**`) và id trong baseline. Thêm workflow release khi gắn
  tag `v*` (zip `axiomc.exe` + `std/`) và badge trong README. Job Linux (T066a) và qemu-user aarch64/riscv64 (T680a)
  thêm vào sau khi P16 có ELF/các target đó.
- **Dung lượng repo (T499n):** 167 bundle selfhost (121 MB trên đĩa) thôi được commit: chúng là sản phẩm build, sinh lại
  từ nguồn bằng generator lúc test (có stamp/cache) — bảo đảm "bundle được test = nguồn được commit" còn mạnh hơn hiện
  nay. Chỉ gỡ khỏi index (lệnh accept của T499n stage `git update-index --force-remove`, giữ file trên đĩa), **không viết lại lịch sử, không force-push** (quyết định của chủ dự án 2026-12-03); README
  ghi gợi ý `git clone --filter=blob:none`. `_workspaces/` vẫn được theo dõi (là nhật ký kiểm toán của harness, 11 MB).
- **File khổng lồ (T499h–T499m):** tách `typeck.ax` (24k dòng), `mir/builder.ax` (17,6k), `interp/interp.ax` (9,4k),
  `driver/pipeline.ax` (9,6k) theo các đường nối có sẵn vào thư mục con cố định (`compiler/types/check/`,
  `compiler/mir/lower/`, `compiler/interp/exec/`, `compiler/driver/stages/`). Mỗi bước trung lập về hành vi (fixed point +
  đầu ra MIR/exe giống từng byte trên một corpus), chạy nối tiếp nhau và ưu tiên sau các task P12/P13 hiện có để không
  làm đói chúng. Mọi task đang khoá file cũ được khoá thêm thư mục con mới ngay bây giờ.
- **Tên module dễ nhầm (T499g):** giữ nguyên tên (đổi tên tốn churn import/bundle/khoá mà không thêm giá trị); viết
  `compiler/README.md` (bản đồ module, quy tắc "core vs session layer", công cụ debug) và chú thích đầu file ở mỗi
  session layer.
- **Showcase (T499o):** `examples/` với 3 chương trình CLI thật (wc, grep, định dạng JSON) có run test interp + native và
  mục README nói thật những gì đang có. Benchmark C/Rust và tối ưu backend để sau core (quyết định của chủ dự án);
  HTTP server chờ `std.net`.
- **LICENSE:** không đổi, không tạo task — chỉ ghi chú trong báo cáo cho chủ dự án.
- Revisit: **có** cho D2 (bỏ commit bundle là thay đổi harness rủi ro trung bình; nếu thời gian sinh lại làm chậm gate
  rõ rệt thì quay lại phương án "commit nhưng thu nhỏ").

## Context
External review of github.com/sp1007/axiom forwarded by the owner on 2026-12-03, each claim verified by the orchestrator
(task file `_workspaces/tasks/doing/T499e-plan-external-review-remediation.md`, "Verified findings"):
1. No public CI: no `.github/`; all evidence is local (`tools/ci.ps1`, `tools/ci.sh`, taskgate, full runs).
2. Repo weight: `.git` 251 MB; 167 generated selfhost bundles committed (`tests/selfhost` 121 MB on disk, largest
   `tests/selfhost/backend/qa_backend_native.ax` 9.8 MB); `_workspaces/` tracked (≈2 036 files, reports 11 MB).
   `docs/chats/` is already untracked and ignored (5b7e129b); history is not rewritten.
3. Monolith files: `compiler/types/typeck.ax` 23 999 lines, `compiler/mir/builder.ax` 17 592,
   `compiler/interp/interp.ax` 9 445, `compiler/driver/pipeline.ax` 9 563.
4. Confusing module pairs `lex`/`lexer`, `syntax`/`parser`, `types`/`typeck`, `resolve`/`resolve_hir`,
   `traits`/`typeck_traits` (also `kernel_source_diag`, `own_mir_verify`, `interp_opt`, `obj_link_driver`): the second
   of each pair is a thin session/driver layer (60–500 lines, `session.ax` + re-exports), not a duplicate.
5. No real example programs or numbers in the README.
6. GitHub reports the licence as NOASSERTION (owner-modified Apache-2.0 text).
7. "How much does the author understand the code" — not actionable by a task.

Constraints: owner decisions (no history rewrite / force-push; C/Rust benchmarks and backend optimisation only after the
core tasks; `LICENSE` untouched; at most 2 agents in parallel), R4 (new scope = new epic via ADR), R3 (axiom0 frozen),
the per-task gate rules in `.claude/agents/axiom-qa.md`, and the bundle regime of CLAUDE.md 2026-11-17/2026-11-20.

## Options and decisions

### D1 — Public CI (finding 1)
Options: (a) run `tools/ci.ps1` as is on a hosted runner — builds axiom0 with gcc+clang and runs the whole suite: hours,
exceeds the 6 h job limit with the selfhost bundles; (b) a dedicated hosted subset; (c) self-hosted runner on the owner's
machine — exposes the machine to a public repo's workflows.
**Decision (b).** `.github/workflows/ci.yml` (push to `main`, pull requests, manual dispatch) on `windows-latest`:
1. MSYS2 ucrt64 toolchain (gcc, cmake, ninja) + Python 3.12; all actions pinned to a major version.
2. `python tools/build_axiomc.py --out build-ci/build --stage 3 --force` (full chain axiom0 → Stage-1 → Stage-2 →
   Stage-3; the default `--stage 2` never builds Stage-3, and `--force` disables the seeded B==C check, so `--stage 3`
   is what makes `tools/bootstrap.py` compare Stage-2 with Stage-3 and print `FIXED-POINT (...) OK`). The job fails
   unless that line is printed (the fixed point the local gates already check).
3. A fixed, deterministic test subset defined in one committed file `tests/ci-hosted.list` and run by axtest with
   `-j 2 --timeout-scale 3 --no-cache`: every `always:` id of `tests/smoke.list`, the smoke draw with the fixed seed
   `--seed 0`, `tools/archcheck.py`, and whole groups chosen for value/time (at least `run/basic`, `run/str`, `ui/typeck`,
   `diff`, `mir`, `lex` and the light `selfhost` ids of the smoke pool). Excluded by rule: `perf/**` (host-load sensitive,
   e.g. the T493a `perf/own_scaling` case), every id of `_workspaces/baseline-failures.txt`, heavy selfhost bundles, and
   tests that need GNU ld/WSL/QEMU. The selector refuses ids outside these rules (`--check` mode, like `smoke.list`).
4. Budget: the local Stage-1/2/3 bootstrap alone takes ≈ 19 min and the 4-vCPU hosted runner is slower, so the target
   is ≤ 120 min wall time for the whole job (test subset sized to ≤ 60 min predicted), `timeout-minutes: 240` — far below
   the 6 h hosted limit; T499f measures bootstrap and subset times locally and on the first hosted run and resizes the
   list if needed. The multi-hour full suite never runs on a hosted
   runner (it stays the local Tier-1/Tier-2 full run). `concurrency` cancels superseded runs of the same ref.
5. Logs (`build-ci/**/*.log`, axtest output, the Stage-2/3 hashes) are uploaded with `actions/upload-artifact` on
   failure and success.
6. `.github/workflows/release.yml` on tags `v*`: same bootstrap, then a zip `axiom-<tag>-windows-x64.zip` with
   `axiomc.exe`, `std/`, `LICENSE`, `NOTICE`, `README.md` attached to the GitHub release (`contents: write` only for
   that job; no other secret).
7. README badge for `ci.yml`.
8. Linux: once P16 delivers ELF (T066), a job `linux-x86_64` on `ubuntu-latest` runs the x86_64-linux tests natively
   (T066a); once aarch64 (T664) and riscv64 (T680) conformance exist, a qemu-user job runs them (T680a,
   REQ-OWNER-010). Windows remains the reference job.

### D2 — Repo weight (finding 2)
Options for the bundles: (a) keep committing them (status quo; 121 MB working tree, every compiler change commits
thousands of generated lines); (b) keep committing but shrink the largest; (c) generate them at test time, never
commit; (d) move them to a separate repo/branch.
**Decision (c).** The bundles are a pure function of committed sources (generators `tests/selfhost/**/gen_*.py`,
manifest `tests/selfhost/generated-files.txt`). They become build products: listed in `.gitignore` via the manifest
(or a generated ignore block), removed from the index by an index-only removal staged by `taskctl accept` (mechanism below; history untouched), and regenerated when
stale — by a single entry point `tools/gen_selfhost_bundles.py` (stamp = sha256 of generator scripts + their input
sources) that axtest calls before it selects any `tests/selfhost` id, and that `taskctl snapshot`, `build_axiomc.py`
(if it reads a bundle) and CI call. Untracking mechanism (engineers never commit and `taskctl accept` filters generated files out of a change set, so
something in the harness must remove them from the index): T499n extends the accept bundle step so that every manifest
entry still tracked at HEAD but now covered by the ignore rule is staged as an index-only removal
(`git update-index --force-remove`, like today's `retired` path but keeping the working-tree file); T499n's own accept
therefore stages the 167 removals in its single commit, and later accepts find nothing to untrack. A `selftest.py` case
covers it. After that, `taskctl accept` no longer stages bundles; the REGATE rule for bundles is dropped
because no bundle is committed (a gate always tests the bundles generated from exactly the sources it commits — a
strictly stronger guarantee than today). Pre-condition of the switch: regeneration from an empty tree (all generated
files deleted, no previous output readable — the 2026-11-29 empty-bundle incident) is byte-identical to the currently
committed set. Rejected (b): still commits ~100 MB churn per compiler change; (d): two repos for one gate.

`_workspaces/` stays tracked: the reports, QA files and task files are the audit trail the harness (`recover`,
`reconcile`, gates) and the owner rely on; 11 MB of text does not justify a second repository. Stray root files
(`*.bak`, `_qa_*.log`) are ignored. README documents `git clone --filter=blob:none` (blobless clone) for a light
checkout. No history rewrite, no force-push (owner decision 2026-12-03); the existing `.git` size is accepted.

### D3 — Monolith files (finding 3)
Options: (a) leave them; (b) one big-bang refactor; (c) sequential behaviour-neutral splits along existing seams into a
fixed sub-directory per file.
**Decision (c).** Six tasks, chained by `depends` so at most one split runs at a time and the other slot stays free
for P12/P13 work; priorities 183–188 (after every current P12/P13 task, 149–182), so a split only fills an otherwise
idle slot:
| Task | File | New modules under | Seams (engineer finalises names) |
|------|------|-------------------|-----------------------------------|
| T499h | `compiler/types/typeck.ax` (part 1) | `compiler/types/check/` | items/signatures, patterns, coercion/numeric lattice |
| T499i | `compiler/types/typeck.ax` (part 2) | `compiler/types/check/` | expressions, method/call resolution, unsafe validation, THIR emitter |
| T499j | `compiler/mir/builder.ax` (part 1) | `compiler/mir/lower/` | places, rvalues/operands, constants |
| T499k | `compiler/mir/builder.ax` (part 2) | `compiler/mir/lower/` | control flow, match lowering, drops/scopes, calls |
| T499l | `compiler/interp/interp.ax` | `compiler/interp/exec/` | statement/terminator execution, intrinsics, host calls |
| T499m | `compiler/driver/pipeline.ax` | `compiler/driver/stages/` | per-stage driver steps, emit/inspect, native build |
Rules for every split: the original file remains as the entry module (state + dispatch) so `use` paths of other modules
change only where an item moved; behaviour-neutral, proven by (1) the fixed point (Stage-2 = Stage-3) and (2)
`tools/refactor_equiv.py` (created by T499h): the axiomc built before and after the split produce byte-identical
`--emit=mir` dumps and byte-identical native executables for a fixed corpus (all `tests/run/**` and `tests/diff/**`
inputs; `--jobs N` for parallel compiles and `--sample K --seed S` for a quick deterministic subset during development —
the acceptance run uses the full corpus); no diagnostic text or code changes; `compiler/README.md` module map updated. File size is a guide only (aim:
no file above ~6k lines), never an acceptance number (CLAUDE.md 2026-10-14). Lock rule from now on: a task that edits
one of the four files also locks its sub-directory; the existing todo tasks were updated by this ADR (T454b, T454c,
T464a, T478, T499d, T513, T552 += `compiler/types/check`; T513, T541 += `compiler/mir/lower`; T1001, T513, T534,
T952, T963 += `compiler/interp/exec`; T513, T959 += `compiler/driver/stages`). Tasks whose `paths:` already hold the
parent directory need nothing.

### D4 — Module names (finding 4)
Options: (a) rename the session layers into `compiler/session/{lex,parse,typeck,resolve,traits,...}`; (b) keep the names,
document them.
**Decision (b).** A rename touches every importer, the bundle generators' module closures, `tools/affected_map.txt`,
`tools/archcheck_rules.txt` and the locks of dozens of tasks, for no semantic gain. T499g writes `compiler/README.md`:
the module map (one line per module: role, entry point, layer), the rule "a `core` module holds the algorithm and has
no driver state; a `session layer` module (`lexer`, `parser`, `typeck`, `resolve_hir`, `typeck_traits`,
`kernel_source_diag`, `own_mir_verify`, `interp_opt`, `obj_link_driver`) wires one core module into the driver session
and re-exports it", the pipeline order, and where each debug view lives (`--emit=tokens|ast|hir|thir|mir|lir|mc`,
`inspect`, encoder cross-check against GNU as/objdump). Each session layer's `mod.ax` gains a two-line header naming its
core module. New session layers follow the same rule (no new pair without the header). This also answers finding 7:
per-module design notes plus the existing debug tooling are the mitigation; no task is needed beyond T499g.

### D5 — Showcase and benchmarks (finding 5)
**Decision.** T499o adds `examples/` with three real CLI programs built only on today's std (`examples/wc`,
`examples/grep`, `examples/json_fmt`), each with run tests in interp and native mode on committed fixture inputs
(UTF-8 Vietnamese text included), and a README section "Examples" plus an honest "What works today / what does not
yet" table. Cross-language C/Rust benchmarks and backend optimisation stay after the core tasks (owner decision; P15
Optimizer 2.0 and the existing perf tasks keep them). An HTTP server example waits for `std.net` (E21) and is added by
that epic, not planned here.

### D6 — Licence (finding 6)
No change and no task: `LICENSE` is the owner's legal choice. The plan report records that an unmodified Apache-2.0 text
(attribution kept in `NOTICE`, which Apache-2.0 §4(d) already makes mandatory) would be detected as Apache-2.0 by
GitHub; the decision is the owner's.

## Consequences
- New epic E12.6 in ROADMAP §3 (P12) with T499f, T499g, T499n, T499o, T499h–T499m; P16 gains T066a and T680a under
  E16.9/E16.7. The P12 gate T312 does **not** depend on E12.6 tasks (hygiene, not numeric scope); the splits may run
  after T312 closes.
- Harness change (T499n) edits `taskctl.py`, `bundles.py`, `selftest.py`, `harness_check.py`, axtest and the axiom-qa /
  axiom-tasks / axiom-testing documents, and adds a CLAUDE.md history row. `.claude/settings.json` is not touched.
- Thirteen todo tasks gain a sub-directory lock (D3).
- No spec rule, requirement or diagnostic changes; `covers:` of the new tasks is empty (process work).

## Sources
`_workspaces/tasks/doing/T499e-plan-external-review-remediation.md`; spec/ROADMAP.md R3, R4, R9; CLAUDE.md history
(2026-10-14, 2026-11-13, 2026-11-14, 2026-11-17, 2026-11-20, 2026-11-29); `.claude/agents/axiom-qa.md` (per-task gate);
`tests/smoke.list`; `tools/build_axiomc.py`; REQ-OWNER-010.

Revisit: yes (D2 — if on-demand regeneration makes gates noticeably slower, fall back to committing shrunk bundles).
