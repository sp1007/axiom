# T651d report — board scripts, snapshots and hooks run on Linux

Round 0, agent T651d-impl. Developed in `build-snap-T651d` and in clones inside WSL Ubuntu-26.04 (remote removed, directories
made with `mktemp`, all gone now). The 8 finished files were copied into the main tree in one step; they are byte-identical to
the tested snapshot, and the autopilot has been working with them since. No commit or push to the real repository.

## Before the first autopilot run on Ubuntu (once)

1. `sudo apt install git python3 python-is-python3 binutils`. The skills' commands, test manifests and the guard hook call
   `python`. Without it the hook **fails open**: it refuses nothing (`command || exit 0`). `harness_check.py` now says so when the
   hook is configured. The WSL distribution used here has no `python` command today.
2. `git config user.name` / `user.email` in the clone, and push access.
3. Prefer a fresh clone over a copied directory. If the tree is copied or shared with Windows: run `/tu-dong` (it re-initialises
   `autopilot.json`), and `taskctl recover <ID>` for each task in `doing/`. Uncommitted work of a running task travels only with a
   copy, not with a clone. A leftover `_workspaces/locks/unblock.json` expires after 180 minutes, or run `unblock-end <ID>`.
4. The guard hook is still optional and not enabled in `.claude/settings.json` (owner's decision; see the `harness_check` WARN).
5. **The board works on Ubuntu; compiler work does not yet.** `bootstrap/seed/` does not exist, and a Linux-hosted compiler is
   still the subject of other E16.9 tasks (seed: T651h). Until then `tools/build_axiomc.py` on Linux needs `--seed <Linux axiomc>`,
   so a Linux autopilot cannot gate compiler tasks.

## What differed on Linux, and how it is solved

| Difference | Solution |
|---|---|
| `taskctl next/start/accept/...` printed `_workspaces\tasks\...` on Windows and `/` on Linux | printed repository paths use `/` on both; fields and exit codes unchanged |
| `git worktree prune` treats the other system's paths as deleted: on a shared tree it would drop every snapshot record of the other system | `taskctl` prunes only its own records when foreign ones exist; otherwise it runs `git worktree prune` as before |
| `build-snap-<ID>` made by the other system | `snapshot` says so and recreates it (its build directories go with it); `recover` prints a NOTE on stderr, its stdout line is unchanged |
| time stamps are local time without a zone | see Round 1 (the round 0 solution covered one direction only) |
| hook runs `python`, which plain Ubuntu lacks | `harness_check` reports it as a PROBLEM when the hook is configured |
| `harness_check` walk order depends on the file system and on set order | sorted, so problem lines have the same order everywhere |
| `fullrun.py plan` printed `build/axiomc2.exe` | no suffix on Linux |
| `tools/ci.sh` in WSL converted the root to a Windows path even for a Linux `cmake` | converts only when there is no Linux `cmake` |
| `selftest`: git on Linux ignores a hook without the execute bit (A4-05, two checks) | the test sets the bit |
| `selftest`: A4-12 failed on any fresh checkout, on Windows too (a copied tool file kept a new mtime) | the test dates the files of its fixture |
| `selftest`: the hook test needs `python` | a shim on `PATH` for that one test when `python` is absent |

`guard.py`, `tools/archcheck.py` and `bundles.py` needed no change (`autopilot.py` and `overdue.py` did, see Round 1). No safety check was weakened:
`guard.py` is untouched, and the refusals of `docs/`, of forced pushes and of `accept` are unchanged.
Skills: a "Windows and Linux" paragraph in `axiom-tasks` and the default compiler per system in `axiom-testing`. The commands in
`axiom-compiler` already used `/` and `python`.

Decision: `python` stays the command name in the skills (ADR-0068 D7 requires `python-is-python3`) instead of two spellings.

## Evidence

**`selftest.py`** (final files): Windows **167/167**, WSL **167/167** (Python 3.14.4). Before the change: Windows 160/161, WSL 157/161.
The 6 new checks (repo F) cover foreign snapshots, survival of the other system's records, and the lock time zone.
`guard.py --selftest` 138/138 on Windows.

**Same output on both systems** (same HEAD cf6f8a2 and same changed files): `harness_check.py` (HARNESS OK), `reqcov.py --strict`
(COVERAGE OK), `taskctl.py validate` (957 tasks), `taskctl.py next --max 4`, `taskctl.py status` and `archcheck.py`
(286 files, 0 violations) are identical. `fullrun.py plan` differs only in the `.exe` suffix, as intended.

**Snapshot in the WSL clone** of the real board: `start T798` (clone only), `snapshot T798` (47 generators, 163 bundles, 43 s),
second `snapshot` (refresh, stamp hit), `snapshot --remove`: all exit 0, and no worktree or directory left.

**Shared-directory trial** (temporary repository on the Windows disk, two tasks): snapshots made on Windows, then on WSL through
`/mnt/c` `recover`, `snapshot`, `--remove`, `snapshot`; then back on Windows. Each side recreated the foreign snapshot, and the
other task's record survived.

**Main tree after the copy:** `validate`, `autopilot.py show`, `overdue.py`, `status`, `next`, `harness_check`, `reqcov --strict`
all exit 0. Run alone each takes 1-37 s; one slower chain was machine load.

**Task gate** (`taskgate.py --task T651d -j 2`, in the snapshot): `TASKGATE T651d exit=0`; `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`
(37 smoke ids; no test id is affected by these files), tool self-tests `tools/tests/gatecheck` PASS (39), archcheck clean,
`WEAK-NATIVE 0`, `BASELINE OK`, memgate not applicable. Compiler built in the snapshot: fixed point `30c4358f9f8a3e91`, stage-0
smoke guard OK, no warnings in the build log. No C or Axiom source changed. JSON:
`build-snap-T651d/_workspaces/artifacts/taskgate-T651d.json`.

## Not proven

- Only WSL was used, not an installed Ubuntu machine. No `accept` with a real compiler change ran on Linux (`selftest` covers
  `accept` on temporary repositories).
- `git worktree prune` or `git gc` run by hand, or git's own periodic gc, can still drop the other system's records on a shared
  tree. Nothing is lost but the snapshot, which `snapshot` recreates.
- `tools/ci.sh` was not executed on Linux (no C compiler in WSL, none may be installed).

## Round 1

QA round 0 failed with F1-F4. All four are fixed; the other sections describe round 0 where they are not corrected here.

**F1, live unblock lock taken for stale.** The lock now holds `epoch` (seconds, no time zone) beside the readable `since`, and its
age comes from `epoch`. A lock without `epoch` (written by the older script) is aged by its **file time**, which has no zone either.
`since` is only printed. If such an old lock is copied without its file times it holds for up to 180 more minutes, the safe side.

**The other time stamps.**

| Stamp | Compared? | Change |
|---|---|---|
| unblock lock `since` | yes | `epoch` (above) |
| autopilot `running[ID].since` (`overdue.py`) | yes | `since_epoch` added by `autopilot.py run`; an entry without it is read as local time, as before |
| autopilot `backoff_until` | yes | `backoff_epoch` = `{until, epoch}`, used only while `until` still equals `backoff_until` (a value set by hand wins) |
| task `started` (`recover`) | yes | F2 |
| `cron_created` | only by the tick, against the 6-day renewal limit | unchanged: a few hours of zone offset do not matter, and cron jobs die with their session |
| `session_started` | only by the tick, against `since` of the same machine | unchanged: entries of another system are another session |
| `fullrun` `since`/`at`/`last_full_at`, `finished`, log lines, STUCK header, ADR placeholder | display only | unchanged |

The live `autopilot.json` keeps working: both new keys are optional and nothing rewrites old entries. This adds fields to the file;
no existing field or output line changed. I did not write the live file.

**F2, `recover` differed between systems.** `taskctl start` now writes `_workspaces/locks/start-<ID>.json` = `{started, epoch}`.
`recover` uses the epoch when `started` there equals the task's `started`, otherwise it reads the stamp as local time.
Why a side file: the task file format stays exactly as it was (no second field, no offset), the file is git-ignored and travels with
a copied or shared tree just like the uncommitted reports it is compared with, and the `started` match makes a leftover of an earlier
attempt harmless. Limit: a task started **before** this change (the four running now) has no record and is still read in the
reader's local time. A clone gives every file a new time anyway.

**F3, selftest missed reversals.** Repo F now covers each of items 1-7. Each reversal was undone alone in a private copy and its test
function run:

| Reversal | Noticed by (system) |
|---|---|
| locked-record skip removed | `a locked record survives` (both) |
| stale native record not pruned | `a stale record of this system is pruned beside foreign ones` (WSL) |
| missing-`python` check removed | `harness_check reports a hook that needs python ...` (WSL, POSIX-only check) |
| `relp` separators | `next prints a forward-slash path` (Windows) |
| `reqcov` path | `reqcov prints a forward-slash path` (Windows) |
| `.exe` suffix hard-coded | `fullrun plan names the compiler of this system` (WSL) |
| `ci.sh` condition removed | `ci.sh keeps the Linux root for a Linux cmake` (WSL, POSIX-only check) |
| round 1: lock aged by `since`; start record ignored; name-only match; local-time `overdue`; local-time backoff | cross-zone and F4 checks (WSL; lock and name-only also on Windows) |

Item 8 (`sorted()` on skills) has no observable effect and no test, as QA noted. The cross-zone checks set `TZ` (UTC+7 writer and
UTC reader, then the reverse); both C runtimes honour it, so they run on Windows and Linux.

**F4, record matched by name only.** A foreign record with the directory's name is now dropped only if both paths translate to the
same place (`D:/x` against `/mnt/d/x`, case ignored), or, when no translation exists, if the directory's own `.git` file names that
record. Otherwise it stays. Consequence: on a tree copied to a real Ubuntu disk, a stale Windows record whose directory was
removed by hand stays; it harms nothing (git numbers the next record). `git worktree list` may show it as `prunable`.
The shared-directory trial (Windows, WSL, Windows) was repeated with a same-named live worktree in `else where/`: it and the other
task's record survived in both directions.

**Round 1 evidence**
- `selftest.py`: Windows **190/190**, WSL **193/193** (three checks are POSIX-only: one `harness_check`, two `ci.sh`).
- `guard.py --selftest` 138/138. `guard.py` is unchanged.
- Main tree after the one-step copy: `validate` (959 tasks), `autopilot.py show`, `overdue.py`, `status`, `backoff`,
  `harness_check` (HARNESS OK), `reqcov --strict` (COVERAGE OK): all fine. The copy is byte-identical to the tested snapshot.
- Task gate again (same snapshot, compiler from round 0, no compiler source changed): `TASKGATE T651d exit=0`,
  `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, gatecheck self-tests PASS (39), archcheck clean.
  `WEAK-NATIVE: 1` in the smoke draw, 0 in the task's own tests. JSON: `build-snap-T651d/_workspaces/artifacts/taskgate-T651d-r1.json`.
  The snapshot stays on cf6f8a25; the two later commits on `main` are board entries only.
- WSL directory removed. Not fixed (QA note, older than this task): `fullrun.py` `git()` has no `encoding=`.

## Files changed
- .claude/skills/axiom-tasks/SKILL.md
- .claude/skills/axiom-tasks/scripts/autopilot.py
- .claude/skills/axiom-tasks/scripts/fullrun.py
- .claude/skills/axiom-tasks/scripts/harness_check.py
- .claude/skills/axiom-tasks/scripts/overdue.py
- .claude/skills/axiom-tasks/scripts/reqcov.py
- .claude/skills/axiom-tasks/scripts/selftest.py
- .claude/skills/axiom-tasks/scripts/taskctl.py
- .claude/skills/axiom-testing/SKILL.md
- tools/ci.sh
- _workspaces/reports/T651d-report.md

STATUS: COMPLETE round=1
