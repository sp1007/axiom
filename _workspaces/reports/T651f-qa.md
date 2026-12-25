# T651f QA

## Round 0 (paused for quota at about 14:55, 2026-12-25; not finished)

### Findings so far

F1 (FAIL, confirmed): the refusal of `run` for a foreign target names the wrong file for a package whose
`[package] name` differs from its directory (AXS-ELFS-059: "names the built file"; acceptance 3).
- `compiler/driver/pipeline.ax`, `driver_refuse_run`: derives the output name from the input stem and passes that
  name to `run_report_foreign_target`; `driver_execute_build` then replaces the default name by the manifest name
  (`def_from_in` block, about line 14033), so the message is stale.
- Repro: `pkgdir/axiom.toml` with `name = "otherName"`, two modules; `axiomc2 run --std-root=<std> --target
  x86_64-linux pkgdir` from the parent directory: writes `otherName`, says "it is built: `pkgdir`" (the source
  directory). With the Linux compiler and `--target x86_64-windows`: says `pkgdir.exe`, writes `otherName.exe`.
- Test added: `tests/driver/default_target/qa_refuse_names_built_file.{py,test}` (fails on Linux in WSL as above;
  not yet run through axtest on Windows).

### Evidence so far

- Provenance: `build-snap-T651f/build` compilers match the present sources: every file hash in the `inputs.json`
  of axiomc1/axiomc2 matches, the Windows bundle regenerated now has sha256 `e7d362ed...` as recorded, the Linux
  one `a360f93f...` as recorded for `build/linux/axiomc` (sha256 `c5df35cc...`). axiomc2 = axiomc3 (O1) =
  `48847693...`. axiomc1 is the complete stage 1 (no stub strings). No rebuild needed.
- `taskctl changes`: stage list only, no REFUSED line seen in the printed part.
- `extern "system"` / `@link` declarations in `compiler/`: none (only comments and strings).
- `stage1_stubs.txt`: one name removed (`mb_emit_storage_dead`); `reduced_compiler.test` passes in the QA gate.
- `test_t651a.py` and the two selftest generators: no assertion removed or weakened (one added; target passed on).
- `--low-memory` with the complete axiomc1 and with axiomc2 on `tests/modules/{hello,nested,reexport,mutual}`:
  all build and run with the same exit codes; lm and whole images are identical between axiomc1 and axiomc2
  (hello: lm differs from whole in both; still to compare with HEAD). A two-user-module package with a type error:
  `--low-memory` exits 1 and writes no program (axiomc1 and axiomc2). `--mem-report` under lm and whole prints the
  `total` line with non-zero OS counters (axiomc1: heap counters 0, as it is built by axiom0).
- Observed, to compare with HEAD: a package whose non-main module calls `std.io.println` fails the whole (non-lm)
  Windows build with `AX_LINK_UNDEFINED_SYMBOL println` (axiomc1 and axiomc2); with `--low-memory` it works.
- WSL (Ubuntu-26.04), cross-built Linux compiler: `version`, `run` and `build` of Xin chao the gioi without options
  (file mode 755), `default_target.py` PASS 11 cases.

### Notes / follow-ups (not findings against this task)
- Linux: `build <pkgdir>` without `-o` from the parent directory fails with `AX_IO_WRITE_FAILED` (default name
  `<stem>` is the directory itself, AXS-ELFS-035); the same for `run --target x86_64-linux` on Windows for a package
  without a manifest name.
- Linux: `--mem-report` `peak_rss` = max(ws, commit) is the address space, not resident memory.

### Left to check
1. Task gate: running in the background (13+ of 249 at pause, no failure yet); output
   `_workspaces/artifacts/T651f/qa-gate.md` / `.log`, JSON in the snapshot's `_workspaces/artifacts/`.
2. HEAD compiler (998051fc): the queued build was neutralised for the pause. Restore
   `<scratchpad>/T651f-qa/head/tools/build_axiomc.py.paused` to `build_axiomc.py`, then run
   `<scratchpad>/T651f-qa/buildhead.sh`. Then `lm.py c2,head` (images and mem fields against HEAD) and the println case.
3. Per-unit time, `AXIOM_LM_UNIT_IDX=0`, new against HEAD (under BUILD-LOCK).
4. `b6_qa_gate.test` and `qa_encode_relocs_and_frames.ax` each alone, several times (after the gate).
5. Native-evidence mutation proof; refresh the snapshot (copy logs out first) and run the added test with axtest.

STATUS: IN PROGRESS (no verdict line yet; F1 already makes round 0 a FAIL)

(The check agent ended at the quota pause with "round 0 will be a FAIL because of one confirmed defect", F1. The orchestrator added the next line from that statement.)

VERDICT: FAIL round=0

## Round 1 (2026-12-25, from 23:06; snapshot 1d80f011 + change set)

State (23:15): snapshot files equal the main-tree files of the change set; `taskctl changes` has no REFUSED line; no
`@link` / `extern "system"` declaration in `compiler/` (6 remaining hits are comments or strings). Running: forced
full-chain rebuild (stage 3) plus Linux cross build (`<scratchpad>/T651f-qa/r1/build.sh`), then the HEAD compiler
(`r1/buildhead.sh`) for the comparisons.

Saved 23:36:
- Build OK: forced full chain from axiom0, `FIXED-POINT (O1) OK` `e0ca34f33621d2eb...` (stage 2 = stage 3). Linux
  cross build running; HEAD compiler waits for BUILD-LOCK; task gate running
  (`_workspaces/artifacts/T651f/qa-gate-r1.md` / `.log`).
- F1 verified fixed (Windows host): package `pkgdir` with `name = "otherName"`: `run --target x86_64-linux pkgdir`,
  `pkgdir/`, with `--low-memory`, all name `otherName` (exists), exit 2; `run` native 42; `build` and
  `build --low-memory` write `otherName.exe`. Package without manifest: names and writes `pkgdir/pkgdir`. `-o custom`
  named. A directory that blocks the default name gives `AX_IO_WRITE_FAILED`, exit 1.
- Candidate F2: `run --target x86_64-linux noext` (a source file without extension) writes the ELF over the source
  file `noext` (the default Linux name is the input itself). To compare with HEAD.
- Candidate notes: `run --target <foreign> --json` prints two JSON documents; `build --target x86_64-linux .` without
  manifest fails with `AX_IO_WRITE_FAILED` on `./.`.

Saved 00:20 (done so far):
- Linux cross build OK (`build/linux/axiomc`, sha256 `023fba36...`). WSL Ubuntu-26.04: `version`; `run` and `build` of
  Xin chào thế giới without options (mode 755, ELF, exit 7); `run pkg` 3; `run --target x86_64-windows pkg` names
  `otherName.exe` (exists), exit 2; `examples/grep`, `json_fmt`, `wc` build.
- HEAD 1d80f011 compiler built (`FIXED-POINT cf467217...`). CLI texts, stdout/stderr, exit codes and files written:
  36 cases, 0 differ (Windows).
- `--low-memory` / whole / `--mem-report` on 8 programs: image hashes identical to HEAD, same mem fields, same run
  results. A package whose non-main module calls `std.io.println` fails the whole (non `--low-memory`) build with
  `AX_LINK_UNDEFINED_SYMBOL println`, on HEAD too (pre-existing).
- One `--low-memory` unit (`AXIOM_LM_UNIT_IDX=0`): CPU new 43.2 / 42.5 s, HEAD 42.9 s (no difference).
- Mutation proof (copies of default_target.py): expected exit 7 -> program 8 gives `FAIL ... exit 8`; `area(6, 8)`
  gives `FAIL whole.exe: exit 48`. The native leg is live.
- F2 downgraded to follow-up: HEAD already overwrites an extensionless source with
  `build --kind=exe --target x86_64-linux noext` (default-name rule of T651b); `run` is a second way to it.

Saved 00:25:
- WSL `tools/axtest.py --no-cache` with the new Linux compiler: `tests/driver/default_target` 2 PASS;
  `tests/ui/linux_target` FAIL `run: exit 0` because that T651b test expects a Windows host (`run --target
  x86_64-linux` must be refused); on Linux it correctly runs. Not this change set; follow-up.
- WSL `python3 -m unittest test_t651a test_t651a_qa`: 24 tests OK.
- HEAD moved to 3e54a7fa (harness lock script; one line in the smoke set of `tools/bootstrap.py`); the main-tree
  `tools/bootstrap.py` differs from the new HEAD only by this task's lines.
- Task gate still running (4 of 250 ids at 00:20; `fixedpoint.test` PASS after 2293 s under load).

### State at pause (quota 95 %, about 00:45, 2026-12-26)

Passed: forced full chain fixed point (`e0ca34f33621d2eb...`); Linux cross build; WSL hello world, `run`/`build`
without options, `default_target` + `qa_refuse` tests, examples; F1 fixed; CLI against HEAD (36 cases, 0 differ);
`--low-memory` images against HEAD; one-unit time; mutation proof; `tools/tests/build_axiomc` t651a tests in WSL.
No blocking finding so far.

Open:
1. Task gate (snapshot, started 23:32, `-j 2`, 250 ids): 9 passed, no FAIL/TIMEOUT at about 00:42. Output
   `_workspaces/artifacts/T651f/qa-gate-r1.log` (progress) and `qa-gate-r1.md` (result block, ends with the totals);
   JSON `build-snap-T651f/_workspaces/artifacts/taskgate-T651f.json`. It runs in the background. If it died
   (no totals and no `taskgate.py --task T651f` process), run it again.
2. Then: check memgate / tool self-tests / archcheck / WEAK-NATIVE in the block, paste it here, write the verdict.

Follow-ups for the final report (none blocking):
- An extensionless source is overwritten by the default Linux output name (`run --target x86_64-linux noext`; HEAD
  already does it with `build --kind=exe --target x86_64-linux noext`): refuse an output equal to an input.
- `run --target <foreign> --json` prints two JSON documents on stderr (the build's and the refusal's).
- `build --target x86_64-linux .` in a directory without a manifest: `AX_IO_WRITE_FAILED` on `./.`.
- A package whose non-main module calls `std.io.println` fails the whole (non `--low-memory`) build with
  `AX_LINK_UNDEFINED_SYMBOL println`, on HEAD too.
- `tests/ui/linux_target` expects a Windows host (its `run` case fails on Linux).
- `tools/ci_hosted.py --check` / `test_ci_hosted.py` fail on this machine from locally recorded durations > 120 s
  (not from this change set).

Scripts: `<scratchpad>/T651f-qa/r1/` (`cli.py`, `lm.py`, `unit.py`, `wsl.py`, `headbuild/`), scratchpad
`C:/Users/sp/AppData/Local/Temp/claude/s/240805960321/scratchpad`.

### Task gate result (2026-12-26 about 01:05; checked by QA at 02:22)

`python tools/taskgate.py --task T651f -j 2` in the snapshot: exit 0, 250 ids (own 13, affected 217, smoke 38), wall 5559 s.
The one skip is `selfhost/drop/drop_oracle.test` (requires axiom0-internal, excluded by the gate command). No UNMATCHED or
UNRESOLVED entry. `reduced_compiler.test` is BASELINE NOW PASSING. Smoke draw seed 3425033102 (always: `run/str/hello.ax`,
`ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`). Affected rules: map `compiler/driver` to its test directories,
`tests/selfhost/bundle_common.py` to the selfhost groups, cache-inputs naming `tools/bootstrap.py` or `stage1_stubs.txt`;
the per-id derivation is in the full block `_workspaces/artifacts/T651f/qa-gate-r1.md`. Pasted summary:

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 13 | 21 | 21 | 0 | 0 | 0 | 0 |
| affected | 217 | 399 | 398 | 0 | 1 | 0 | 0 |
| smoke | 38 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 250 | 451 | 450 | 0 | 1 | 0 | 0 |

Skipped (1):
- requires axiom0-internal (excluded for this compiler): `selfhost/drop/drop_oracle.test` []

Cache: CACHED 0, miss 94, uncacheable 156, stored 87, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T651f\_workspaces\baseline-failures.txt`): BASELINE OK; BASELINE NOW PASSING: build/stage1_bundle/reduced_compiler.test
Failing ids: none
Tool self-tests: `tools/tests/archcheck` PASS (SELFTEST 55 tests, 0 failures, 0 errors, 4.0 s); `tools/tests/build_axiomc` PASS (SELFTEST 93 tests, 0 failures, 0 errors, 11.5 s); `tools/tests/gatecheck` PASS (SELFTEST 39 tests, 0 failures, 0 errors, 25.1 s); `tools/tests/memsched` PASS (SELFTEST 46 tests, 0 failures, 0 errors, 15.6 s); `tools/tests/taskgate` PASS (SELFTEST 57 tests, 0 failures, 0 errors, 121.9 s)
archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 90 s
memgate: PASS (exit 0, 9.6 s, milestone M2)

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.4 (-0.9 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.7 (+0.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.42 (+0.7 %) | 24.94 (+1.5 %) | 39.2 (+1.6 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.74 (+0.0 %) | 59.0 (+0.0 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 60.8 (+0.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

axtest: `TOTAL 451 PASS 450 FAIL 0 SKIP 1 XFAIL 0` (exit 0)

TASKGATE T651f exit=0

### Closing checks

- `taskctl.py changes T651f` (02:22): 15 stage lines, no REFUSED (the one "ignored line" is the report's STATUS line).
- Main tree against the gated snapshot: equal except `tools/bootstrap.py`, which in the main tree also carries the one
  smoke-set line of commit 3e54a7fa (already in HEAD). The other dirty files of the main tree belong to other tasks.
- Acceptance 1: no `@link`/`extern "system"` declaration in `compiler/`; full chain fixed point; `--mem-report` fields as
  HEAD. The `--low-memory` self-compile fixed point is moved to T651g (not verified here).
  Acceptance 2: verified in WSL. Acceptance 3: `tests/driver/default_target` (native leg proven live by mutation).
  Acceptance 4: gate, warnings none seen in the build, archcheck clean, report present.

## Follow-ups (none blocking)

1. A source file without extension is overwritten by the default Linux output name: `run --target x86_64-linux noext`
   (new way) and `build --kind=exe --target x86_64-linux noext` (already on HEAD; on a Linux host `build --kind=exe noext`).
   Refuse an output path that equals an input.
2. `run --target <foreign> --json` prints two JSON documents on stderr (the build's and the refusal's).
3. `build --target x86_64-linux .` in a directory without a manifest: `AX_IO_WRITE_FAILED` on `./.`.
4. A package whose non-main module calls `std.io.println` fails the whole (non `--low-memory`) build with
   `AX_LINK_UNDEFINED_SYMBOL println`; the same on HEAD. Worth its own task.
5. `tests/ui/linux_target` expects a Windows host (its `run` case fails on a Linux host).
6. `tools/ci_hosted.py --check` and `test_ci_hosted.py` fail on this machine because of locally recorded durations over
   120 s (ids outside this change set).

## Files changed
- _workspaces/reports/T651f-qa.md

(The test `tests/driver/default_target/qa_refuse_names_built_file.{py,test}` was added by QA in round 0 and is listed in
the implementer's report.)

VERDICT: PASS round=1
