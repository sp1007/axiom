# arch-memory-plan — Compiler memory footprint (owner request 2026-12-17)

STATUS: DONE

## Tóm tắt
Chủ dự án yêu cầu giảm bộ nhớ khi biên dịch (axiomc tốn ~5 GB) và nói rõ đây là **yêu cầu**: compiler phải chạy
được trên máy nhỏ/yếu như các compiler phổ biến. Đã ghi thành REQ-OWNER-012 (v1-full) và ADR-0064.
Đo trên máy này: axiomc tự biên dịch đỉnh 5,15 GB (bản -O0 do axiom0 build và bản -O1 tự build như nhau → nguyên nhân là
dữ liệu bị giữ lại, không phải mã kém); axiom0 (C) 3,6–4,0 GB; hello world 24 MB; `json_fmt` 72 MB; chương trình 5.892
dòng 438 MB, trong khi gcc 16.1 (`cc1 -O2`) chỉ 87 MB và clang 22.1 (`-O1`) 72 MB cho tệp C 12.794 dòng.
Nguyên nhân: mọi arena (parse/resolve/hir/mir/backend) chỉ được huỷ khi thoát; LIR + machine IR của mọi hàm nằm mãi
trong `backend_arena`; linker giữ 3–4 bản sao ảnh. Quy tắc SPEC-20 (< 4 GB) đã bị vượt mà không gate nào bắt.
Quyết định: ngân sách cụ thể (self-build ≤ 2 GB ở mốc M1, ≤ 1 GB cuối, ≤ 512 MB với `--low-memory`; hello ≤ 32 MB;
chương trình nhỏ ≤ 64 MB; 10k dòng ≤ 192 MB), cổng hồi quy ratchet chạy sớm nhất, giải phóng theo giai đoạn, sinh mã
từng hàm, linker ghi theo luồng, `--low-memory`/`--max-memory`/`--mem-report`, công cụ test chọn `-j` theo RAM trống.
13 task mới T778–T790 (epic E18.8). Linker: thêm kiểm tra tràn relocation (T785). Stack mặc định giữ 1 MB.

## Measurements
Machine: 16 GB RAM (about 5 GB free during measurement because T577/T554 builds were running), 8 logical CPUs,
Windows 11 Pro 26100. Peak = PeakWorkingSetSize / PeakPagefileUsage (same helper as `tools/bootstrap.py`). I did NOT run
a self-build (5 GB would have risked the two running agents); the self-build numbers come from three existing stage logs
(`_workspaces/T557_build0.log`, `_workspaces/T577_build2.log`, `_workspaces/artifacts_T524_build.log`). Small
compiles were run one at a time with `axiomc2_O1_7399cb5c93b0bcbe.exe` from the compiler cache.

| Compile | Compiler | Peak WS | Peak commit | Wall |
|---|---|---|---|---|
| axiomc sources → axiomc1 (45 MB exe) | axiom0 (C) | 3.61–3.63 GB | 3.98–4.02 GB | 232–387 s |
| axiomc sources → axiomc_A -O1 (12 MB exe) | axiomc1 (unoptimised) | 4.77–5.10 GB | 5.11–5.15 GB | 446–725 s |
| axiomc sources → axiomc2/3 -O1 | self-built -O1 | 4.69–5.10 GB | 5.11–5.15 GB | 327–880 s |
| hello world (`use std.io.println`) -O0 | axiomc2 -O1 | 24.1 MB | 15.4 MB | 3.3 s |
| `examples/json_fmt/main.ax` -O1 | axiomc2 -O1 | 72.3 MB | 64.2 MB | 1.2 s |
| `tests/run/numeric/intrinsic_ops.ax` (5,892 lines) -O1 | axiomc2 -O1 | 438.4 MB | 435.1 MB | 3.8 s |
| same, -O0 | axiomc2 -O1 | 469.1 MB | 468.8 MB | 7.2 s |
| `axiom0/src/types/typeck.c` preprocessed, 12,794 lines, `cc1 -O1` | GCC 16.1.0 | 65.4 MB | 51.4 MB | 1.7 s |
| same, `cc1 -O2` | GCC 16.1.0 | 86.6 MB | 72.1 MB | 4.8 s |
| same TU, `clang -O1 -c` | clang 22.1.4 | 72.5 MB | 68.0 MB | 3.7 s |

(a) Stage-1 (-O0, axiom0-built) vs self-built -O1: same 5.1 GB peak commit → retained data, not code quality.
(b) Program size: memory is proportional to the whole program (nothing is freed); for a 200–500 MB output image the
backend (all LIR/MI kept) and the linker (3–4 copies: object model, COFF buffer, linker sections, PE buffer) dominate —
roughly 1.5–2 GB of linker memory alone for 500 MB, plus the front-end.

Code facts: `compiler/driver/pipeline.ax` destroys `parse/resolve/hir/mir/backend` arenas only in the context teardown;
the compiler has 3 `arena_reset` calls in total; the build loop lowers each function into the shared `ctx.backend_arena`;
`--time-passes` has no memory fields although SPEC-76 §4 specifies them; `tools/axtest.py` defaults to `-j min(8, cpus)`.

## Decision
ADR-0064 (`spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md`): D1 metric (RSS + deterministic
`heap_peak_bytes`), D2 budgets with milestones M0 (no regression) / M1 (self-build ≤ 2 GB) / M2 (final), D3 phase-scoped
lifetimes, D4 function-at-a-time backend + streaming emission, D5 `--mem-report` / `--low-memory` / `--max-memory`,
D6 enforcement (memory-aware parallelism first, then the ratchet, wired into gates), D7 linker range checks, D8 default
stack reserve stays 1 MB (ADR-0003 confirmed; axiomc keeps 64 MB). Rules `AXS-MEM-001..012` in SPEC-76 §5a; SPEC-20
AXS-SELF-009 amended (axiom0 row informational, frozen C).
Options rejected: more RAM / higher budget; GC/refcounting of IR; query-engine rewrite as a prerequisite.

## Tasks created (epic E18.8, phase P18, all todo)
| Id | Owner / model | Priority | Depends | What |
|---|---|---|---|---|
| T780 | qa / sonnet | 30 | — | memory-aware `-j` in axtest/taskgate, heavy stages never concurrent |
| T778 | frontend / sonnet | 31 | — | `--mem-report`, SPEC-76 JSON fields, baseline table |
| T781 | qa / sonnet | 32 | T778, T780 | `tools/memgate.py` ratchet, baseline, taskgate/fullrun/axiom-qa wiring |
| T785 | backend / sonnet | 40 | — | linker range-checked relocations, `AX_LINK_RELOC_OUT_OF_RANGE` / `AX_LINK_IMAGE_TOO_LARGE`, stack-reserve pin |
| T779 | backend / sonnet | 45 | T778, T554, T577 | deterministic heap accounting (`heap_peak_bytes`) |
| T782 | backend / opus | 50 | T781 | per-function backend arena |
| T783 | semantics / opus | 51 | T782 | front-end lifetime audit + release |
| T784 | semantics / opus | 52 | T782, T783 | MIR release + comptime cache cap; milestone M1 |
| T786 | backend / opus | 55 | T785, T781, T554 | streaming object/PE emission, 300 MB image test |
| T787 | semantics / opus | 60 | T784, T779 | compact IR / interning (≥ 25 % less) |
| T788 | frontend / opus | 61 | T784, T786, T779 | `--low-memory`, `--max-memory`, `AX_DRIVER_MEMORY_LIMIT` |
| T789 | frontend / opus | 62 | T788, T787 | per-module low-memory self-build ≤ 512 MB |
| T790 | qa / opus | 63 | T786–T789 | certification of final budgets (M2) |

Gate wiring: T313 and T314 depends += T778, T780, T781; T316 depends += T782, T783, T784, T785, T786; T323 depends +=
T790. Paths avoid the running/WIP areas (T577 `compiler/interp`, T554 `compiler/lir`/`target/x64`/`obj`): T779 and T786
depend on T554/T577 instead of overlapping them; tasks that edit `compiler/driver/pipeline.ax` lock
`compiler/driver/stages` (T499m split rule). `taskctl next` now offers T780 first.

## What the owner should know
- Today a self-build needs a machine with ≥ 8 GB free; after M1 (T784) ≤ 2 GB, final ≤ 1 GB, and `--low-memory` ≤ 512 MB.
- The budgets are targets set before the refactor (ADR "Revisit: yes"); if T787/T789 prove one unreachable, the architect
  must re-plan through an ADR amendment — the ratchet never lets memory grow in the meantime.
- axiom0 (frozen C) keeps its 4 GB bootstrap cost; small machines bootstrap from the released seed compiler.
- Linker bug found: relocations to targets > 2 GiB away are silently truncated today (only matters for images ≥ 2 GiB,
  which do not exist yet); fixed by T785 with tests that use a large `.bss`, not large files.
- Default stack for user programs stays 1 MB (Windows/MSVC default); `--stack-reserve` raises it per program.

## Checks
`taskctl.py validate` OK (896 tasks), `harness_check.py` HARNESS OK, `reqcov.py --strict` COVERAGE OK.

## Files changed
- spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md
- spec/SPEC-76-performance-contract.md
- spec/SPEC-20-selfhost.md
- spec/diagnostics.md
- spec/requirements/OWNER.md
- spec/requirements/CATALOG.md
- spec/ROADMAP.md
- _workspaces/tasks/todo/T778-e18-8-mem-report-option-stage-memory-telemetry.md
- _workspaces/tasks/todo/T779-e18-8-deterministic-heap-accounting-host-heap.md
- _workspaces/tasks/todo/T780-e18-8-memory-aware-parallelism-axtest-taskgate-build.md
- _workspaces/tasks/todo/T781-e18-8-memgate-ratchet-baseline-taskgate-fullrun.md
- _workspaces/tasks/todo/T782-e18-8-backend-per-function-arena-reset.md
- _workspaces/tasks/todo/T783-e18-8-front-end-arena-lifetimes-release-after-hir-typeck.md
- _workspaces/tasks/todo/T784-e18-8-mir-body-release-ctm-cache-cap-milestone-m1.md
- _workspaces/tasks/todo/T785-e18-8-linker-range-checked-relocations-image-limit.md
- _workspaces/tasks/todo/T786-e18-8-streaming-object-and-pe-emission-large-image-test.md
- _workspaces/tasks/todo/T787-e18-8-compact-ir-interning-buffer-trim.md
- _workspaces/tasks/todo/T788-e18-8-low-memory-mode-max-memory-limit.md
- _workspaces/tasks/todo/T789-e18-8-per-module-low-memory-self-build.md
- _workspaces/tasks/todo/T790-e18-8-memory-budget-certification-m2.md
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T316-phase-p16-gate-targets-platforms.md
- _workspaces/tasks/todo/T323-phase-p23-gate-v1-0-conformance-freeze-release.md
