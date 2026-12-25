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
