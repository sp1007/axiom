# T659b report — round 2

## Done

Rounds 0–1 (kept): readable static `@link` error and missing-system-library
hint in `compiler/driver/target_linux.ax` (exact texts pinned by UI cases
`link_static` / `link_missing_libc` in `tests/ui/linux_target/linux_target.py`;
`tests/` searched for `AX_LINK_UNDEFINED_SYMBOL` and
`AX_LINK_LIBRARY_NOT_FOUND` before keeping the codes), DT_SONAME derived from
the output basename in `compiler/driver/stages/build.ax`
(`pipe_linux_soname_in_arena`, passed as `dyn_soname` for `--kind dll`;
`shared_object.py` hard-checks `Library soname: [libgreet.so]`, no longer a
FINDING), and the seven Linux/AArch64 ids named explicitly in
`tests/ci-hosted-linux.list`.

Round 2 (this round): platform-aware host-tool exclusion in
`tools/ci_hosted.py`, so those explicit ids pass `--check` and run in the
Linux CI list.

- Group/smoke expansion keeps the conservative exclusion on every platform
  (any host-tool mention drops the id), so relaxing a tool cannot pull in
  unmeasured ids: measured here, 79 group ids are host-tool-excluded on
  Linux (23 objdump-only, many PE/Windows-oriented), and none of them enters
  the selection through this change.
- An explicitly named `always:`/`id:` test is the measured decision. On
  Linux it may use the ubuntu runner's own tools
  (`LINUX_RUNNER_TOOLS`: gcc/clang/readelf/objdump/ld/as/ar/objcopy) and
  tools its script guards with `which(...)`/`linux_tool(...)` — optional
  legs that report NOT-CHECKED when absent (e16_3's qemu-aarch64). Unguarded
  WSL/QEMU/MinGW/`*.exe` tools stay excluded, with the tool named in the
  problem message. Windows explicit ids keep the old exclusion.
- `skip-unless: tool <x>` follows the same rule (explicit Linux id +
  runner tool is kept; `tool wsl` stays excluded).
- `tests/ci-hosted-linux.list`: header updated to state the rule; added
  `exclude:` for `run/closure_refill/xclos_big_symbols.test` (recorded
  360 s) and `run/closure_refill/xclos_matrix.test` (recorded 246 s), both
  above the 120 s heavy bound — the list's own mechanism; they stay in
  local full runs. The same two ids make the Windows list
  (`tests/ci-hosted.list`, outside this task's paths) fail `--check`
  locally where durations.json exists; on a fresh CI checkout there are no
  recorded durations. Architect: same two `exclude:` lines belong there.
- `tools/tests/test_ci_hosted.py`: 7 new cases (Linux explicit runner
  tools, group expansion still excludes, Windows explicit still excludes,
  unguarded wsl/qemu/mingw/objdump.exe named and excluded, guarded
  qemu-aarch64 kept, skip-unless runner vs wsl, selection-level
  explicit-in/group-out) plus a real-repo case that the Linux list checks
  clean and its dry-run contains all seven dynamic-suite ids.

## Verification (snapshot build-snap-T659b, Linux, -j2)

- `ci_hosted.py --check --list-file tests/ci-hosted-linux.list`:
  CHECK OK, 4756 ids in the main tree, predicted wall time 17.8 min at
  -j 2 (bound 60 min; 169 ids without a recorded duration). Before this
  round: 6 host-tool problems + 2 heavy problems.
- Targeted `ui/linux_target conformance/p16/e16_2_linux_elf_dyn
  run/linux_dyn conformance/p16/e16_3_aarch64_linux
  encode/aarch64/a64_as_diff` `--no-cache` with the snapshot compiler
  (round 1 FIXED-POINT O1 `08baf489…`; round 2 changed no compiler code):
  TOTAL 9 PASS 8 FAIL 0 SKIP 1 (windows-only UI skip, not a pass),
  WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 0.
- `archcheck`: 534 files, 0 violations.
- `axiom0_parse_check --root build-snap-T659b`: AXIOM0-PARSE OK.
- `tools/tests/test_ci_hosted.py`: 39 tests, 3 failures — all three are
  the pre-existing Windows-list heavy-duration problems above
  (`test_committed_list_checks_clean`, `test_dry_run_...`,
  `test_run_refuses_without_compiler`), caused by locally recorded xclos
  durations against `tests/ci-hosted.list` (outside paths); the 34
  fake-repo/unit cases and the new Linux-list real-repo case pass.
- `taskctl changes T659b`: refused only because `build.ax` /
  `target_linux.ax` lie inside running T651q's paths (accept needs
  `--allow-unlisted` or T651q landed first); all changed files are listed
  below.
- Not verified: Windows leg / `axiom0 build` on the bundle (CI decides),
  the Linux CI job itself on ubuntu-latest (qemu-aarch64 leg is
  NOT-CHECKED there if absent, by design), cross-build `-lc` message on a
  host without system libc (exact text checked conditionally in the UI
  test), low-memory `--kind dll` soname (exe-only path, null by
  construction).

## Files changed
- compiler/driver/target_linux.ax
- compiler/driver/stages/build.ax
- tests/ui/linux_target/linux_target.py
- tests/conformance/p16/e16_2_linux_elf_dyn/shared_object.py
- tests/ci-hosted-linux.list
- tools/ci_hosted.py
- tools/tests/test_ci_hosted.py
- _workspaces/reports/T659b-report.md

STATUS: COMPLETE round=2
