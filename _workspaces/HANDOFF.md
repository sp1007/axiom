# Handoff: how to go on with the Axiom compiler

State of 2026-12-28 23:37. For any person or AI tool that takes over from git alone. Rules: `CLAUDE.md` (valid for all tools), `AGENTS.md`, `CODEX.md`,
`.claude/skills/*/SKILL.md` (plain Markdown, readable without Claude Code).

## Tóm tắt
- Mọi việc đã duyệt nằm trên `main`; không có task nào đang làm dở. Máy cloud chỉ cần `git clone` hoặc `git pull`.
- Phiên vừa rồi đóng ba task: T559 (reflection và `derive`), T066 (gọi hàm C và xuất `.o`/`.a` trên Linux), T588 (`match` qua `view` không cần viết thêm gì).
- Làm trước tiên: **T534c** (hàm `@naked` bị dịch thành rỗng, sai mà không báo), rồi **T799w** (compiler tự dịch chính nó cần 1035 MB, quá mức trần 1024 MB).
- Mỗi lúc chỉ một máy chạy `/tu-dong`. Trước khi đổi máy: push hết, máy kia `git pull`.

## First steps on the new machine
1. `git clone` / `git pull --ff-only`. Ubuntu packages and the first build: `README.md`, section Ubuntu (`python tools/build_axiomc.py`; no C compiler needed).
2. `S=.claude/skills/axiom-tasks/scripts`; `python $S/taskctl.py validate`, `python $S/taskctl.py status`, `python $S/taskctl.py next --max 4`.
3. `_workspaces/autopilot.json` is local and not in git. `/tu-dong` creates it, or `python $S/autopilot.py init --cron manual`; then
   `python $S/autopilot.py set max_parallel 4` (decided by the owner).
4. Per task: implement -> `taskctl.py snapshot <ID>` -> `tools/taskgate.py` in `build-snap-<ID>` -> report with last line `STATUS: COMPLETE round=n`
   -> independent QA with last line `VERDICT: PASS round=n` -> `taskctl.py accept <ID>` (one commit) -> plain `git push` -> `ci_status.py`.

## Working on Linux
- There is no axiom0 and no axiomc1 there, and the tests in `tests/windows-only.list` are skipped. A change in `compiler/` must still compile with the frozen
  axiom0, and Windows output must stay right: on Linux only the CI job "Windows x64" checks this, with a subset of the tests. Look at the CI after each push.
- The stage-1 stub list `tests/perf/memory/stage1_stubs.txt` goes stale when the compiler gets new functions on the smoke path; then the stage0-guard fails with
  rc=97. It is re-recorded with `tools/bootstrap.py --record-stage1-stubs`, on Windows.
- The Linux build of the task tools was not tried in this session beyond what CI runs.

## Next tasks
| Order | Task | What |
|---|---|---|
| 1 | T534c | `@naked` body with `loop {}` gives zero bytes, execution falls into the next function (silent miscompile); two baseline failures |
| 2 | T799w | memory of the self-build: 1035.5 MB (cap 1024), stage 1 3700.7 MB (limit 3634). Already 1030.1 MB before T588. No cap may be raised (REQ-OWNER-012) |
| 3 | T589, T588a, T588b | ownership holes in safe code: move out of a `view`, write through a `view`, `Drop` of an enum not called |
| 4 | T531 -> T532 -> T533 -> T313 | close phase P13 |
| 5 | T588c, T559e -> T599e; T442a, T799u, T799v | derive follow-ups; the remaining baseline failures |

`taskctl.py next` gives the exact order. T066e holds what T066 leaves open on Linux.

- A tier-1 sweep is due (`fullrun.py due`): sweep 18 (`_workspaces/reports/fullrun-18.md`) found regressions that are now tasks and was not closed as clean.
  It cannot close clean before T799w, because its memory gate fails.
- Known failing tests: `_workspaces/baseline-failures.txt`, each with its task.
- Older findings that may have no task: `_workspaces/reports/open-findings.md`.

## What is not written elsewhere
- The Windows machine has 4 cores and 16 GB. Only one compile of the full compiler at a time (`build_locked.py`); `build_axiomc.py` needs 4 GB of free commit
  memory, tests run with `-j 2` at 3 GB. When memory runs out the compiler ends with 0xC0000005 and tests fail at random: run them again alone first.
- Paths under `locks:` in a task are not copied into its snapshot. Move a file you really edit to `paths:` before `start`/`snapshot`.
- A snapshot refresh deletes untracked logs in it. Task-gate JSON files and `_workspaces/tmp/` are ignored by git.
- On the Windows machine, shell heredocs and PowerShell can damage `\n`, `\r` and backticks in sources: write such files with an editor tool.
- Two tasks that are each green can break the bootstrap together (stub list, memory): rebuild on the merged `main` before the gate of the second one.
- Linux tests on Windows run in WSL; other systems and CPUs in QEMU (REQ-OWNER-010).
- `docs/` belongs to the owner and is never edited. No force-push. T224 stays deferred.
- Language design: simple for people and AI (REQ-OWNER-013, REQ-OWNER-014). LLVM is not wanted now.
- Branch `wip/handover` is from 2026-12-26 and superseded: do not take files from it. `_workspaces/parked/` keeps patches of finished tasks as history, plus the
  prototypes `T799/fix2.patch` (T799f) and `T563-wip/` (T563).
