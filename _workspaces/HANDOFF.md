# Handoff: how to go on with the Axiom compiler

For any person or AI tool that takes over from git alone. Rules: `CLAUDE.md` (also valid for other tools), `AGENTS.md`, `.claude/skills/*/SKILL.md`
(plain Markdown, readable without Claude Code). `main` holds only work that passed QA. Branch `wip/handover` = `main` plus all unfinished work.

## Tóm tắt
- `main`: chỉ có việc đã đạt QA. Nhánh `wip/handover`: thêm phần đang làm dở, chưa được duyệt; không merge nguyên nhánh vào `main`.
- Bắt đầu: đọc file này, `CLAUDE.md`, rồi báo cáo của task trong `_workspaces/reports/`.
- Ưu tiên: chạy được trên Ubuntu trước (T651f → T651g → T651h), chỉ sau lỗi an toàn bộ nhớ và lỗi cho kết quả sai.

## First steps
1. `git fetch`, then look at the unfinished work: `git diff origin/main...origin/wip/handover --stat`. Take the files of one task at a time
   (`git checkout origin/wip/handover -- <files>`); the list is in the task's report, `## Files changed`. Do not merge the branch as a whole: several tasks are mixed in it.
2. `S=.claude/skills/axiom-tasks/scripts`; `python $S/taskctl.py status` (board), `python $S/taskctl.py next --max 4`, `python $S/taskctl.py recover <ID>` for each task in `_workspaces/tasks/doing/`.
   `_workspaces/autopilot.json` is local and not in git; `python $S/autopilot.py init --cron manual` creates it (max_parallel is 4, decided by the owner).
3. Compiler: `python tools/build_axiomc.py` in a clean checkout of `main` (Windows x64, MSYS2 gcc, CMake, Ninja, Python 3). It builds axiom0 from C, then axiomc, and checks the fixed point.
4. Per task: implement -> `taskctl.py snapshot <ID>` -> `tools/taskgate.py`, `tools/memgate.py`, own tests in `build-snap-<ID>` -> report with last line `STATUS: COMPLETE round=n`
   -> independent QA with last line `VERDICT: PASS round=n` -> `taskctl.py accept <ID>` (one commit) -> plain `git push`.

## What is not written elsewhere
- Machine: 4 cores, 16 GB. Only one compile of the full compiler bundle at a time (all agents take one common lock directory); start `build_axiomc.py` with 4 GB of free commit
  memory, tests with `-j 2` at 3 GB. When memory runs out the compiler ends with 0xC0000005 and tests fail at random: run them again alone before you believe a failure.
- Paths under `locks:` in a task are not copied into its snapshot. Move a file you really edit to `paths:` before `start`/`snapshot`.
- A snapshot refresh deletes untracked logs in it: copy them to `_workspaces/artifacts/` first.
- Shell heredocs and PowerShell damage `\n`, `\r` and backticks in Axiom or Python sources on this machine: write files with an editor tool.
- `tests/selfhost/driver/gen_driver_tests.py` and the other generators own the bundles in `tests/selfhost`; the bundles themselves are build products and not in git.
- Linux tests run in WSL (Ubuntu); other systems and CPUs in QEMU (REQ-OWNER-010).
- bootstrap/axiom0 (C) is frozen; the sources of axiomc must still compile with it. `docs/` belongs to the owner and is never edited. No force-push.
- Language design: simple for people and AI (REQ-OWNER-013, REQ-OWNER-014). No new rule or annotation where the compiler can find it out itself.
- LLVM: not wanted now. Speed of the compiler and of the generated code is wanted, behind Linux and safety. Measured drafts: `T799-profile.md` section 10, `T799j-codegen.md` section 8 (in reports).
- Prototype patches for ready tasks: `_workspaces/parked/T799/fix2.patch` (T799f), `_workspaces/parked/T799j/slot_to_vreg.patch` (T799l).

## Unfinished tasks (files in `wip/handover`)
State of 2026-12-26 07:50 (accepted: T799q fbeac78f, T651h ff99b3ec) (weekly quota nearly used up: each report says how to go on). The report of each task (`_workspaces/reports/<ID>-report.md`) is more exact. CI is green at 8118be2c.

| Task | What | State | Next step |
|---|---|---|---|
| T558q | a Drop that reads a view after its owner is gone (use after free in safe code) | started 07:50 | work (opus) -> check (opus) -> accept |
| T651i | test suite, task gate and task cycle on Ubuntu | started 07:50 | work (sonnet) -> check (architect, opus) -> accept |
| T651p | Windows std: file tables not in the environment | complete, gate run green (2 unrelated failures explained in the report) | check (opus) -> accept (T799p is in) |

Not in work: T558i is back in todo after its third failed check, smaller scope (ADR-0070, `reports/unblock-T558i.md`), reusable patch in `parked/T558i-round2`; after T799p. T558q (a Drop that reads a view after its owner is gone, also on main) is urgent.

Sweep 17 runs on a64bc7c4 without an agent: `sh _workspaces/artifacts/fullrun-17/run.sh` (restart continues from the cache), results in `suite.log`; afterwards `fullrun.py memgate`, `finish`.

Then: T558i, T799f, T799i.

## Open findings without a task (for the architect)

- Clone from GitHub on Ubuntu (WSL) at ff99b3ec, README steps: works, fixed point 06471bea.. = Windows cross build. Build 1059 s, stage 3 311 s (machine loaded): NOT faster than before T799q (284 s), although the cross build on Windows fell from 231 to 90 s. Measure where the time goes on Linux (stage times with --mem-stats on an idle machine; compare CPU and wall time).
- From T799q (2026-12-26): a `@panic_handler -> never` whose body is `while true {}` is refused with `AX_VERIFY_UNINIT_USE` on a hosted x86_64-linux build (old and new compiler).
- From T651h (2026-12-26): ADR-0068 D6 says `axiomc build x.ax` writes `x`, but the compiler requires `-o`; `axiomc2 version` and messages still say `axiom0`.

- From the check of T799l (2026-12-26): compile time grows faster than linearly with the size of one function, also on HEAD and at -O0 (0.50, 1.39, 8.23 s for 60, 120, 240 statement groups); three planted faults of the slot promotion are caught by no test (address count, escape flag, load type; no way to trigger them is known); `@naked` and `extern "interrupt"` functions with variables at -O1 are untested.
- **Possible lost wake in the async executor (rare, real race?):** `tests/std/async/waker_qa/qa_wake_during_poll.ax`, native -O1, printed "lost 1" once in the gate of T651p (2026-12-26, loaded machine, then 21 clean runs); T444 saw the same test stall once under load. Needs a task: run it some thousand times under CPU load, read the wake-during-poll path (state bits, memory order), do not call it flaky before that.

From the check of T651f (2026-12-26), all also on HEAD before it unless noted:
- A package whose non-main module calls `std.io.println` fails the normal build with `AX_LINK_UNDEFINED_SYMBOL println` (see T651o).
- A source file without an extension is overwritten by the default Linux output name (`build --kind=exe --target x86_64-linux noext`, new: `run --target`): refuse an output equal to an input.
- `run --target <foreign> --json` prints two JSON documents; `build --target x86_64-linux .` without a manifest: `AX_IO_WRITE_FAILED` on `./.`.
- `tests/ui/linux_target` assumes a Windows host (T651i). `tools/ci_hosted.py --check` fails on this machine because of recorded durations.

Open points for the board (no task yet unless noted). Batch arch-findings-1225 made T534a, T558m–T558p, T599d–T599h, T651n–T651p, T799o; see `_workspaces/reports/arch-findings-1225.md`:
- (now T798) tests/selfhost/fixedpoint/fixedpoint.test fails on main since T794 (T558b agent's finding, not re-run by the orchestrator): the oracle calls
  build_axiomc.py without `--full-stage1-bundle` and then runs the reduced axiomc1. Fix: add the flag to `ba_args` in fixedpoint_oracle.py:392.
  Any gate that selects this test fails until then; it is not that task's fault.
- T528a-qa follow-ups: `@export` on an overlay static is ignored; `--kind obj` with several modules writes only the first; an unwritable output path gives no message.
- T066b: compiler/link applies relocations to absolute symbols without a range check (PE path).

Follow-ups from T066b-qa (2026-12-23, for the next architect batch, no task yet):
- `@align(64)` on a static is accepted and ignored, on Windows too (address % 64 = 24): support it or reject it (SPEC-04 AXS-EXT-091 covers struct and field only).
- AXS-ELFS-038 (pinned `@at` sections in an ELF image) has no owner task; AXS-ELFS-036 weak/COMDAT resolution has no clear owner (T066c?).
- T651b: `thread_local` and hosted `@at` for Linux must give AX_TARGET_UNSUPPORTED_OP with a source position (AXS-ELFS-058).
- tests/link/elf_image reports PASS, not SKIP, when WSL is absent (T066b-qa N2).
- compiler/link/pe.ax `linker_get_or_create_section_full` merges sections named `.debug*` or containing `$` by their first 8 bytes, so distinct user sections share one output section (T066b fix1).

Follow-ups from T651c-qa (2026-12-23): `tools/tests/test_ci_hosted.py` has 3 failures in RealRepoTests that also occur with HEAD (no task yet); tests/link/elf_image must call `hostenv.skip`; tests/run/linux_sys must use `skip-unless: runner linux` once T651 and T651c are accepted.
- driver/dep_file/qa_cache_e2e_rtcreate.test hits its 10 s limit under load (seen in the gates of T528a and T651c, passes alone in 2.7 s): give it a larger limit.
- Older verdict weaknesses named by T651c: `run --interp` cannot tell a compile error (exit 1) from a program that exits 1; a failing `--features` probe turns modes into SKIP; a `cmd:` test that expects exit 1 without output passes if its script crashes.

Follow-ups from T528a-qa round 1 (2026-12-23, architect):
- ADR-0065 D7 rejects every placed item in a hosted DLL. Placed statics were wrong at HEAD (read 0), but placed functions, also `@at(fn_addr(foo) + 0x100)`, worked (22 of 53
  existing programs built as a hosted DLL). Confirm D7 for functions or narrow it.
- `--kind lib` with an overlay >= 4 GiB plus an extra object that defines the same global name is now a duplicate-symbol error (built before).
- driver/dep_file/qa_cache_e2e_stdedit.test also hits the 10 s limit under load.

Follow-ups from T558b-qa round 2 (2026-12-23, architect):
- The crash of selfhost/obj_link_driver/qa_obj_link_driver_diff.ax [native-O1] in that gate is attributed to memory exhaustion by inference only; look again if it returns
  on a machine with free memory.
- fixedpoint_oracle.py: `--full-stage1-bundle` in `ba_args` makes it pass (T798 has the task; QA verified this with a scratch oracle).
- tools/axtest.py walks the whole shared cache at the end of each run (over a minute, even for one test).
- `for e in 5` gives "unknown field" and a misleading AX_TYPE_UNREACHABLE warning instead of "not iterable".

Follow-ups from T651-qa (2026-12-23, architect):
- Spec lines to amend, the code stays: AXS-ELFS-045 (directory listing is read whole and sorted), AXS-EXT-110 + AXS-ELFS-045 (`remove` also deletes an empty directory),
  AXS-ELFS-043 (`write` ignores SIGPIPE, children inherit it), AXS-ELFS-042 (heap not lock-free; the lock comes with T651j).
- `dir_next` on Linux returns a name that is not UTF-8 as raw bytes, Windows gives U+FFFD: the spec is silent.
- Every heap block over 16 KiB is its own mapping; `vm.max_map_count` limits their number.
- `remove_dir_all` through links: task T651l.

Owner remark 2026-12-23 (architect): Rust's build cache fills disks; Axiom must not.
- SPEC-110 has no size limit for the build cache that I could find (only the comptime cache, AXS-MEM-012: 64 MB, LRU). Add a rule: one shared cache for all projects, a size cap with
  automatic LRU removal by default, no setting the user has to know; and a task that implements it before per-module reuse (T799) makes the cache grow.

Follow-ups from T651l (2026-12-23, architect): SPEC-04 AXS-EXT-110 gets `host.link_metadata` with T651e. A compiler built before T651 compiled `asm("syscall", ...)` to nothing without a
diagnostic (now T534a). The Windows provider cuts paths at 1024 UTF-16 units without an error.
- (T528b-qa) `inspect --emit=mir` type#N numbers vary from run to run: tests/run/async/oracle_cancel_drop/qa_nested_drop.ax, tests/run/async/oracle_determinism/ret_tuple_then_pass.ax (older than T528b).
- (T558a r2) The ownership check reports only the first error of a compilation.
- (T558a F10) per-instance ownership error: store the requesting span with each queued instance, show it as a secondary label.
- (T651d-qa F5/F6, low) selftest for three guards (leftover start record, hand-set backoff_until, infra-ok drops backoff_epoch); remove _workspaces/locks/start-<ID>.json at task end.
- (T558f-qa) a test that every compiler module outside the axiomc bundle type-checks (tests/build/nonbundle_modules_check, split; select for compiler/types, resolve, hir).
- fixedpoint_oracle.py prints json_checked/run_checked but does not assert them (T798-qa)
- T651e-qa (2026-12-24) follow-ups, for T651f or a small std task: Linux `process_run_self` peak includes the parent's size at the fork; it returns -9 although the child ran when SIGCHLD is ignored; a program with one own provider of std.sys.windows.process loses all of them (undefined __ax_host_os_kind).
- T799c-qa: live attack on the cache deletion refused by auto mode (not run); junction swapped between check and delete would be followed (only a file with an exact cache name at risk); taskgate --cache-dir '' still means the default cache
- T558k-qa: default `async fn` without self called as `S.go(7)` fails in run and build; trait default with `Option<Self.Item>` never drops items (probably T599); trait default for generic trait `impl G<i32> for S` gives AX_TYPE_MISMATCH.
- **Speed of generated code (orchestrator, 2026-12-24, owner's question):** byte-clearing loop, 819 million iterations, compiler with T799 fix1, busy machine, three runs: axiomc -O0 12.7-16.2 s, -O1 6.5-8.9 s, -O2 7.1-8.3 s; gcc -O1 0.44-0.46 s, -O2 0.11 s. -O2 gives no gain over -O1, no vector instruction appears, and loop variables stay in stack slots. Source: scratchpad `loopchk/z2.ax`, `z.c`. Belongs to the later backend-performance work (owner: after the core tasks).
  T799 QA: the compiler built at -O2 is byte-identical to the one built at -O1, so -O2 changes nothing there; same picture as this loop.
- **T799j first answer (2026-12-24):** `build -O1` runs only const_fold, dce, cfg_simplify and constant-argument specialisation; 16 of 19 modules of compiler/opt are never called by a build; `-O2` = `-O1`. The linear-scan allocator runs, but every MIR local gets a stack slot in LIR and is never offered to it (isel.ax pass2 already knows the non-escaped slots). Prototype: one vreg per non-escaped scalar slot. ROADMAP/REQ entries that call those optimiser modules done should be checked by the architect.
- T799e-qa: comptime may read a `static mut` through an ordinary function, and a `@thread_local static mut` directly (direct use of a plain one is rejected): decide.
- T799e: `conc_find_static_item` (compiler/own/unsafe.ax) is quadratic as soon as a program declares any `static`, and runs twice (9.0 of 20.7 s on a generated program): T799i.
- Harness: a snapshot refresh deletes untracked logs in build-snap-<ID> (T651e lost the per-id log of a 5.5 h gate, 2026-12-24). `taskctl snapshot` should keep `*.log`/`*.json` of the old snapshot (or taskgate should write its log and JSON to _workspaces/artifacts by default).
- T799j section 9 (REQ-OWNER-014): `v[i]` for `Vec` and the implicit view of an argument are open language questions; the other spellings are now T599g.
- T651e-qa round 1: a program that defines one of `__ax_host_process_run_self` / `__ax_host_process_memory` itself and uses the other from std fails to link (they share self_process.ax). Open from round 0: Linux run_self peak includes the parent (matters for T651f), -9 with SIGCHLD ignored.
- T799j-qa: tools/bench/vs_c/run.py ignores the exit code while calibrating (misleading message after a crash).
- T799 (2026-12-24): drafts B to E: `_workspaces/reports/T799-profile.md` section 10.
- (T799k check, now T534a) every function with asm saves 17 registers, also Linux syscall wrappers; kernel entry code that runs before SSE is enabled would fault on `movaps`.
- (T558a, 2026-12-24) an instrumented compiler built at -O1 crashes inside the run-time heap code (scratchpad T558a/out/prof.ax); cause unknown, perhaps the thread-local fault that T799k fixes: check with a compiler that has T799k.
- (T651m) Windows executables have no .pdata/.xdata, so the exit code of a crash depends on stack residue; async `open_rw`/`open_append` differ between interpreter and native; tests/std/fs_links/fs_links.py `wsl_path` should retry when wslpath answers empty (one flake in a gate).
- T558a check, round 3: ADR-0067 D6 lacks one refused case (`let k = W { v: || eat(x) }` with a bare `x: T` in a body with `T: Copy` cannot be copied); the messages for refused copies do not say what to write instead (REQ-OWNER-014).
- T651m check (all older): Windows `env_get` replaces or cuts at NUL and misses names with 4-byte characters; U+FFFD replaces bad text in process arguments and listings; without `\\?\`, writing or removing `n.` acts on `n`.
- Harness: `tools/axtest.py` ends with exit 0 and "BASELINE OK" when no test was selected (`TOTAL 0`), and `UNKNOWN-ID bundles` in an id file is only a remark: with `--id-file` or `--gate`, zero selected tests must be an error. `fullrun.py non-selfhost-ids` writes the id `bundles`, which does not exist.
- T558i follow-ups (2026-12-25): `let z = *r` in a closure that captures a `view` parameter drops the caller's value again (T588). The others are now T558n and T558p.
- Sweep 16: `_workspaces/reports/fullrun-16.md`; one real regression, T799m.
- `tools/taskgate.py` tests `build/axiomc2[.exe]` unless `--compiler` is given (T799n).
- T651b check (2026-12-25): a project directory whose name ends in `.a` or contains `.so.` is refused as a library for Linux.
- `tests/link/gnu_ld_t504/gnu_ld_t504_oracle.py` has a hand-written list of host providers without `os.ax` and `self_process.ax`; it passes today, use the directory scan of `tests/link/dll/gnu_ld_run_oracle.py` (T799m) there too.
- The compiler cache (`default_compiler_cache_dir`) is never cleaned: 7.0 GB, 614 binaries (T799n).
- Tier-1 sweep 17 is due on main 998051fc (`fullrun.py plan` lists the steps).
- 2026-12-25 CI: `compiler/opt/escape/mod.ax:1147` reads through an untyped local taken from `members` (a field that points to its own struct); the frozen axiom0 mistypes that pattern. Check it in stage 1.
- (T799p) one `static` item makes the ownership checks walk all items per path: the Linux cross build takes 890-1175 s instead of about 110 s. Accept T651p (statics in the Windows std) only after T799p.
