# T651d QA

## Round 0

Change judged: the 8 files in the report (uncommitted in the main tree), on HEAD cf6f8a25. `build-snap-T651d` (HEAD cf6f8a25,
`.bundles.stamp` 04:24) and the main tree hold identical bytes (`cmp`). Windows 11 (git 2.54, Python 3.12, UTC+7) and WSL
Ubuntu-26.04 (git 2.53, Python 3.14, UTC+0). All trials ran in clones with the remote removed and in mini repositories.

### Ran / taken over
- Ran: everything in the table below.
- Taken over from the implementer: `taskgate.py --task T651d` (JSON and log read: exit 0, TOTAL 60 PASS 60 FAIL 0, BASELINE OK,
  WEAK-NATIVE 0; the scripts are older (02:06) than the gate output (03:27)). No compiler was built and no axtest run was
  repeated: no compiler source changed. memgate not applicable.

### Checks

| Check | Result |
|---|---|
| `selftest.py` | Windows 167/167 (snapshot), WSL 167/167 (clone) |
| validate, next, next --max 8, status, harness_check, reqcov --strict, changes, show, stuck, autopilot show, fullrun plan, on two identical clones | output and exit codes identical except `build/axiomc2.exe` / `build/axiomc2` in `fullrun plan` |
| Same commands in WSL with `LANG=C LC_ALL=C` | identical |
| Main tree (read only): validate, next, harness_check, reqcov --strict | exit 0 |
| Readers of the changed output (`.claude`, `tools`) | none parse `next`, `done:`, `doing:` or the other changed lines |
| `snapshot T651d`, refresh, `--remove` in a WSL clone of the real board | exit 0; 47 generators, 163 bundles; no worktree or directory left |
| Shared tree (path with spaces and Vietnamese), Windows <-> WSL, ids T558/T5580/T55800 | each side recreates the foreign snapshot; other live snapshots, a locked worktree and near names survive; one exception, F4 |
| Same with `worktree.useRelativePaths` | refreshed in place on both; only records git itself would prune were removed |
| `.git` of a snapshot empty, garbage, BOM, dead path, foreign path, missing (both systems) | recreated and removable; main HEAD, branch and uncommitted file intact; other snapshot live |
| `guard.py --selftest` | 138/138 on Windows and WSL |
| Guard hook as configured, on Linux | with a `python` command: forced push denied; without: allows (fails open) and `harness_check --settings <proposed>` reports 3 PROBLEMs |
| Forced-push forms (`-f`, `--force-with-lease`, `+main`, `:main`) on WSL | denied; plain push allowed |
| `accept` refusals (docs/, unlisted, verdicts) | code unchanged; covered by selftest on both |
| `tools/ci.sh` with stub tools | WSL with Linux cmake keeps the Linux root; without it converts with `wslpath` |
| CR, BOM, file modes of the 8 files | none / unchanged |
| archcheck (snapshot) | 286 files, 0 violations |
| Mutations of the change, one at a time, full `selftest.py` or repo F | 7 noticed, 8 survived (F3) |

### Findings

**F1 (medium, blocks): a live unblock lock is ignored when its writer is behind the reader's clock.**
`taskctl.py` `unblock_lock()` (about line 404) uses the file time only when `age < -300`. A lock written in a zone behind the
reader looks hours old. This machine is that case (WSL UTC, Windows UTC+7).
Repro on a shared tree: block two tasks; WSL `unblock-begin T800` (lock `since` 21:34:22 UTC); one second later Windows
`status` prints `WARN stale unblock lock for T800 ... ignored`, and Windows `unblock-begin T700` prints `go` and replaces the
lock. Two unblock agents now run. HEAD behaves the same in this direction; the change fixed only the other one, and the report
says the time-zone case is solved. The selftest only dates locks in the future.
Suggested fix: write an epoch field (`time.time()`) into the lock and age the lock by it (fall back to `since` for old locks);
add the behind-zone case to repo F.

**F2 (medium, same family): `recover` compares the local-time `started` stamp with file mtimes.**
`taskctl.py` `cmd_recover` (line ~1092). Repro on a shared tree: `start T100` on Windows, write a report with
`STATUS: COMPLETE round=0`; Windows `recover T100` -> `qa 0`; WSL `recover T100` -> `requeue ... no complete report written
by this attempt`. The result depends on the system, and `recover` is the command the report tells the owner to run after moving
the board. The error direction shown is safe (a wasted agent run). The reverse direction, by reading only, makes a report older
than the attempt count as fresh. Code is unchanged from HEAD; time zones are named in the task scope.
Suggested fix: also store an epoch (or UTC offset) at `start` and use it here.

**F3 (medium, blocks): `selftest.py` does not notice 8 of the 15 reversals tried.**
Survivors (each replaced alone, in a private copy):
1. `taskctl.py` `prune_worktrees`: the `locked` skip removed (`if False:`). Deletion branch, untested.
2. `taskctl.py` `prune_worktrees`: native `stale = False`. Deletion branch, untested.
3. `harness_check.py`: the `python`-not-on-PATH check removed. It is the only new safety check.
4. `taskctl.py` `relp`: the `.replace(os.sep, "/")` removed (run on Windows).
5. `reqcov.py`: back to `os.path.relpath` (run on Windows).
6. `fullrun.py`: `build/axiomc2.exe` hard-coded again (run on WSL).
7. `tools/ci.sh`: the `! command -v cmake` condition removed.
8. `harness_check.py`: `sorted()` on skills removed (not observable; no test asked).
Runs: 1-3, 6, 7 with the full selftest on WSL; 4, 5 with the full selftest on Windows; 8 with repo F only (on WSL).
1-7 each deserve a test.
Suggested tests: repo F with a locked foreign or native worktree and a missing native one next to a foreign record; one check
of the printed `_workspaces/tasks/...` path from `next`; `harness_check --settings` with an empty PATH on POSIX; one line on
`fullrun plan`.

**F4 (low): a foreign record is matched by directory name only.**
`prune_worktrees`: a live worktree of the other system at `<elsewhere>/build-snap-T558` loses its record when `T558` is
removed or recreated from this side (reproduced: WSL `snapshot T558 --remove` also dropped `build-snap-T5581 ->
.../else where/build-snap-T558`). A plain `git worktree prune` would drop it too, and no directory is deleted.

**Notes (no action needed for this task).**
- On Windows a damaged `.git` holding `gitdir: /nope/x` is described as "made by the other system"; recovery is correct.
- With `PYTHONUTF8=0 PYTHONCOERCECLOCALE=0 LANG=C` (forced ASCII), `fullrun.py plan` fails with `UnicodeDecodeError` in
  `git()` (no `encoding=`). Pre-existing, not reachable with default Python settings.

### Totals
Findings: 4 (F1, F3 block; F2 medium; F4 low). Selftest 167/167 x 2. Guard 138/138 x 2. Tests added: none.
Nothing outside temporary directories was changed; the WSL directory made by this gate was removed.

## Files changed

## Round 1

Change judged: the 10 files of the implementer's round 1 (main tree, edited 05:12) on HEAD cf6f8a25; `build-snap-T651d` holds
identical bytes (`cmp`). Later commits touch none of them. Same machine and rules as round 0.

### Ran / taken over
- Ran: everything below.
- Taken over: the round 1 task gate (`taskgate-T651d-r1.log/json`, 05:23, after the last edit): exit 0, TOTAL 61 PASS 61
  FAIL 0 SKIP 0 XFAIL 0, BASELINE OK, WEAK-NATIVE 1 in the smoke draw and 0 in the task's own tests, memgate not applicable.
  No compiler build or axtest run of my own (no compiler source changed). archcheck re-run: 0 violations.

### Round 0 findings

| Finding | Result |
|---|---|
| F1 lock across zones | Fixed. New and old-script lock taken on WSL or Windows, read by the new script on the other side or the same side (6 combinations): all answer `wait`. Lock with no `epoch` is aged by file time (4 h old: stale). |
| F2 `recover` across zones | Fixed for tasks started by the new script: fresh report `qa 0` in W->W, W->L, L->L, L->W; report 1 h older than the start `requeue` on both sides; requeue + start and block + unblock + start on the other side: `requeue` for the earlier report on both sides. Tasks started by the old script keep the old behaviour (WSL `requeue`, Windows `qa`): documented, safe direction. |
| F3 selftest coverage | Fixed for all real items. Full or repo F runs now notice every round 0 reversal except `sorted()` (not observable). |
| F4 record matched by name | Fixed. Same-named live worktrees outside the root (one made on Windows, one on WSL) survived snapshot and `--remove` from both sides; the own records of the named snapshots were dropped; locked and near-named records survived (path with spaces and Vietnamese). |

### Other checks

| Check | Result |
|---|---|
| `selftest.py` | Windows 190/190 (snapshot), WSL 193/193 (clone) |
| `guard.py --selftest` | 138/138 on both |
| `harness_check`, `reqcov --strict`, `validate`, `status`, `autopilot show` (main tree) | OK |
| 30 reversals (14 of round 0 that still apply, 16 of the new code) | survivors: `sorted()` and the three in F5 |
| Damaged lock (empty, `[]`, no `since`, `epoch` text or null) | held or aged by file time; no crash. No `since` or empty holds until `unblock-end`, as HEAD |
| Damaged start record (empty, `[]`, `{}`, other stamp, epoch text or null, missing, a directory) | falls back to the local stamp; no crash. A hand-made infinite epoch gives `requeue` (safe) |
| Leftover record of an earlier attempt, then start by the old script | ignored because `started` differs; `recover` correct |
| `start-<ID>.json` | git-ignored (`.gitignore:25`); not staged by `accept`, `git ls-files` shows none; not removed at task end (F6) |
| Rollback (old scripts on new state) | old `validate`, `recover`, `overdue`, `backoff`, lock reading run without error; across zones they answer as before the change |
| `overdue`, backoff across zones | new readers correct; a hand-set `backoff_until` wins over a stale epoch |
| Real board, read only: `recover` for T558a, T558f, T651d, T651e; `overdue`; `backoff` | `qa 2`, `qa 0`, `qa 1`, `requeue` (implementer still running, no report); none overdue; no backoff. Same answers from the HEAD scripts |

### Findings (none blocks)

**F5 (low): three guards of the new code have no test.** Each reversal passes the full selftest:
`started_epoch` `if rec["started"] == stamp` -> `if True` (the leftover-record guard); `autopilot.py backoff`
`exact.get("until") == until` removed (a hand-set value wins); `infra-ok` keeping `backoff_epoch` (no effect while the
previous guard holds). Behaviour is correct as written.

**F6 (low): `_workspaces/locks/start-<ID>.json` is never removed.** After `accept` the file stays. It is ignored by git and a
stale one is rejected by the stamp match, so nothing goes wrong; `snap-<ID>.json` files accumulate the same way.

**Note.** A lock or start epoch written by a clock far ahead holds for the size of the error (the lock: until `unblock-end`).
HEAD behaved the same with a future `since`.

### Totals
F1-F4 closed. New findings: 2 low (F5, F6). Selftest 190/190 and 193/193. Tests added: none. No state-changing command ran
against the real board. The WSL directories of this gate were removed.

## Files changed

VERDICT: PASS round=1
