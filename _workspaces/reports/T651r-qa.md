# T651r QA

## Round 0

Reviewer: axiom-architect (task owner is axiom-qa). Gate run on Linux x86-64,
`python3`, `-j 2`, sequentially. Build/test only in `build-snap-T651r`
(HEAD `cb99adca` + exactly this change set; the 7 changed files verified
byte-identical to the main tree), compiler `~/workspace/axiom/build/axiomc2`
(the snapshot has no build of its own). Report last line is
`STATUS: COMPLETE round=0`; full diff read before any run.

### Acceptance evidence (own measurements, not the report's)

1. Simulated T534c gate, change set `compiler/target/x64/frame.ax` +
   `compiler/driver/stages/objemit.ax`:
   `python3 tools/taskgate.py --task T534c --changed @/tmp/t534c-changed-qa.txt -j 2 --compiler ~/workspace/axiom/build/axiomc2`
   -> **exit 0 in 2m37s**. Planned 273 ids (own 4, affected 243, smoke 32;
   deduplicated), `TOTAL 378 PASS 334 FAIL 0 SKIP 44 XFAIL 0`, BASELINE OK,
   failing ids none, WEAK-NATIVE 0, archcheck clean (296 files, 0 violations),
   smoke-check OK, memgate PASS. Summary line shows platform `linux-x86_64`,
   the baseline file path, 44 skipped, 30 windows-only ids not selected, and
   `exclude-requires axiom0-internal (axiom0-internal defaulted off Windows)`.
   Same pass count (334) as the pre-fix run in the task evidence; the affected
   derivation is not shrunk, whole-id windows-only ids are simply not selected
   off Windows.
2. Memgate standalone in the snapshot:
   `python3 tools/memgate.py --corpus small --compiler ~/workspace/axiom/build/axiomc2`
   -> MEMGATE PASS, exit 0, platform `linux-x86_64`, M2 caps unchanged
   (b1 rss 6.5/6.6 <= 32, b2 25.8 <= 64, b3 51.5 <= 128, b4 47.3 <= 192;
   arenas/heap within +0.1 % of the recorded Linux baseline). The stderr
   records show `commit_mb` 74.3/100.9/122.7/103.9 (VmPeak virtual size)
   against `ws_mb` = `rss_mb` (VmHWM peak resident), which is the metric
   `std/process/memory.ax` already defines for Linux and
   `std/sys/linux/self_process.ax` implements (VmRSS/VmHWM/VmSize/VmPeak).
   Caps: verified programmatically that
   `caps.json platforms.linux-x86_64.milestones.M2` equals the shared
   `milestones.M2` exactly — no cap raised (REQ-OWNER-012 intact).
   Baseline: the Linux section carries a real recording block (date,
   machine, compiler sha256 `92ab59ebd4a8a605`, matching the fixed-point
   build); the shared Windows `workloads` are untouched (diff is additions
   only). Ratchet verified directly: `update_baseline` with grown Linux
   numbers and no ADR keeps the recorded numbers with no changes; a fake
   `--allow-raise ADR-4242` is refused (`no spec/decisions/ADR-4242-*.md
   exists`); Windows metric verified `max(ws, commit)` (74.3) against Linux
   `ws_peak` (6.6) on the same input line.
3. Classification of the 20 ids checked against sources: the 12 (c) ids all
   carry `requires: axiom0-internal` and run C-driver binaries from the
   axiom0 CMake build (spot-checked `encode/encode.test`,
   `mc/frame/cdriver_probe.test`, `mc/isel/cdriver_abi.test`; grep confirms
   exactly those 12 files); the default exclusion applies only off Windows
   (`platform_exclude_requires([], windows=True) == ([], [])`, unit-tested),
   so Windows still runs them when the gate command does not exclude them.
   The 8 (a) entries are exact ids, no pattern wider than its reason: 3
   whole-id (COFF/gcc/PE oracle, `objdump -p` PE oracle, `wsl.exe` oracle —
   all confirmed in the oracle sources) and 5 selfhost ids as
   `[native]`/`[native-O1]` mode patterns naming T659 (exists on the board).
   Mode patterns keep the interp leg: ran
   `selfhost/driver/qa_driver_light.ax` alone at `-j 1` ->
   `PASS [interp]`, `SKIP [native]` and `SKIP [native-O1]` with the
   windows-only reason, exit 0.
4. Smoke in the snapshot:
   `python3 tools/axtest.py --smoke -j 2 --compiler ~/workspace/axiom/build/axiomc2`
   -> exit 0, `TOTAL 58 PASS 53 FAIL 0 SKIP 5` (windows-only), WEAK-NATIVE 0
   (draw differs from the impl run; seed-dependent). `tools/archcheck.py`
   clean. `harness_check.py` exit 0 (HARNESS OK; the standing optional-hook
   WARN only), run sequentially after the gate, not in parallel.
   `reqcov.py --strict` exit 0 (COVERAGE OK, gaps 0).
5. Tool self-tests rerun in the snapshot:
   `tools/tests/memgate/run_selftests.py` 70 tests OK;
   `tools/tests/taskgate/run_selftests.py` 59 tests OK. The new tests cover
   the Linux RSS metric, platform baseline override, first recording not a
   raise, ratchet refusal without ADR, shipped Linux caps == Windows caps,
   whole-id windows-only exclusion off Windows only, mode patterns keeping
   the id, and the axiom0-internal default.
6. Mutation spot-proof (snapshot only, restored after): lowered the Linux
   platform caps `b1_hello_O0/O1` 32 -> 1 MB in
   `build-snap-T651r/tests/perf/memory/caps.json`, reran memgate ->
   **exit 1**, `MEMGATE FAIL b1_hello_O0: rss_mb 6.5 above the active
   milestone cap 1.0` (and O1 6.6), other workloads still PASS. Caps file
   restored byte-identical to the main tree. The green gate is not vacuous.
7. `taskctl.py changes T651r` exit 0, no REFUSED lines: stages exactly the
   report plus the 7 files in the report's `## Files changed`.
   `_workspaces/baseline-failures.txt` untouched (empty diff); no baseline
   entry admitted or widened.

### Notes (not findings)

- The per-platform RSS metric/baseline has no ADR file (outside the task's
  `paths:`). The metric itself is already the documented Linux semantics in
  `std/process/memory.ax` (ADR-0064 D1/D5), caps are numerically unchanged,
  and the report records the decision; an ADR ratifying the platform
  dimension is a reasonable architect follow-up, not a gate blocker.
- The 3 whole-id windows-only entries name a "proposed follow-up" instead of
  a lifting task id (the 5 selfhost entries name T659). This matches the
  existing convention of the file (655 such entries); filing the three
  oracle tasks is a follow-up for the architect, noted here so they are not
  lost: ELF cross-link oracle for `driver/build_emit_obj.test`,
  `--target x86_64-windows` for `driver/build_stack_reserve.test`,
  Linux-host oracle for `obj/elf_object/elf_object.test`.
- Windows behaviour unchanged by construction (exclusions and the
  axiom0-internal default are off-Windows only; shared baseline/caps numbers
  untouched; Windows RSS metric still `max(ws, commit)`), unit-tested with
  `windows=True`; final proof is both CI jobs after push, per acceptance.

No tests added by QA; the mutation above was made and restored inside the
snapshot only.

## Files changed

VERDICT: PASS round=0
