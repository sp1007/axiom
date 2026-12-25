# T651g QA

## Round 0
HEAD 8118be2c, snapshot `build-snap-T651g`.

### Run by the orchestrator script (`_workspaces/artifacts/T651g/qa0.sh`, `qa0b.sh`; logs `qa0*.log`)
- Windows fixed point `--stage 3`: FIXED-POINT (O1) OK `d02a8aea21fb3804...`, STAGE0-GUARD OK.
- Cross build for Linux: rc 0, 239 s; `build/linux/axiomc` = `138d4af5945a17ff...`.
- `tests/build_native/linux_host` (before the QA edit): 1 PASS.
- Task gate: exit 0, `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`, BASELINE OK, WEAK-NATIVE 0, archcheck 292 files 0 violations. memgate not run (no change under compiler/ or std/).
- Linux chain in WSL (`~/t651g-qa`): rc 0, A = B = C = `138d4af5945a17ff11875646ca534b8b85b4234cf4a713e1b93de3fd6957754c`, equal to the Windows cross build (cross-host 1). Windows compiler built on Linux = `d02a8aea21fb3804...` = `build/axiomc2.exe` (cross-host 2).

### Time and peak memory on Linux at this HEAD (from `qa0-wsl.log`)
| Compilation | Wall | Peak (peak_ws = peak_commit) |
|---|---|---|
| A | 332.48 s | 792.6 MB |
| B | 263.47 s | 794.1 MB |
| C | 284.46 s | 793.9 MB |
| chain | 884 s | |
| compiler for Windows, made on Linux | 109 s | not measured |

All within 1 GB (REQ-OWNER-012). The implementer's report has 3045/1557/1327 s, measured on 48995a3; the times there are out of date for HEAD.

### Run by QA
- `taskctl changes T651g`: no REFUSED line (report and the two test files).
- Coverage of the 50 programs of `tests/smoke.list` (Windows side of the test, 29 s): exe 33, ELF 33, COFF object 40, `check --json` 40 rc 0 (10 expected diagnostics), MIR 40, MIR-opt 40. The others fail by design of the listed test (compile-fail, parse-only, or no `main`). At least 30 programs are really compared for every kind.
- Mutation proof in a private copy of the test (scratchpad, 4 run programs, 24 cases, real WSL run):
  unmodified PASS; one byte of the Linux exe flipped, FAIL; Linux exe removed, FAIL; one byte of one MIR dump changed, FAIL; Linux side run with `/bin/false`, FAIL (24 of 24); both sides failing `mir`/`mir-opt` alike, FAIL (new guard).
- Stale Linux compiler (one byte appended, manifest unchanged): SKIP with the reason, exit 77.
- After the QA edit: `axtest --no-cache tests/build_native/linux_host` with the real test, 1 PASS, 0 SKIP.

### Findings (fixed by QA, small, test only)
1. `linux_host.py`: the floor was 15 images (exe, ELF) and nothing for objects or MIR dumps, so two compilers failing alike could pass with little or nothing compared. Now exe, ELF, object, MIR and MIR-opt each need at least 30 successful programs.
2. `linux_host.py`: the input manifest's `output_sha256` was not checked, so a Linux binary replaced behind its manifest was still used. It is now checked.

### Notes (not findings)
- Without WSL or a fresh `build/linux/axiomc` the test skips; a gate or CI that does not cross-build first proves nothing with it (already a follow-up in the report).
- `AXIOM_LINUX_COMPILER` is used as given, without the staleness checks (explicit choice of the caller).
- Margin of the new floor: 33 images against 30; a smoke.list change that drops programs with `main` turns the test red, which is intended.

## Files changed
- tests/build_native/linux_host/linux_host.py
- _workspaces/reports/T651g-qa.md

VERDICT: PASS round=0
