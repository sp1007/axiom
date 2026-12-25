# T651g — E16.9: axiomc compiles itself on Linux

## Summary
The compiler at HEAD 48995a3 reaches its fixed point on Linux and agrees byte for byte with the Windows-hosted one.
No product change was needed; the change set is one test and this report. Snapshot `build-snap-T651g`.

## Results (all -O1)
| Check | Result |
|---|---|
| Linux chain seed -> A -> B -> C (WSL Ubuntu-26.04, no gcc, no axiom0) | `FIXED-POINT (O1) OK`, A = B = C = `023fba3603c6a8c9bd78838baa3f575439a105aa30d1da5eb12bc956f8a8e740` (13501224 bytes) |
| Cross-host 1: B (Linux) against `axiomc2 --target x86_64-linux` (Windows) | identical (`023fba36...`, the seed of the chain) |
| Cross-host 2: B `--target x86_64-windows` (Linux) against Windows `axiomc2` | identical (`e0ca34f33621d2eb...`; bundle `13620f9d...` on both) |
| Cross-host, programs of `tests/smoke.list` | 50 programs x 6 (exe, ELF, COFF object, `check --json`, MIR, MIR-opt) = 300 cases identical (`tests/build_native/linux_host`) |
| Task gate `python tools/taskgate.py --task T651g -j 2` | exit 0, `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`, 39 ids, BASELINE OK, WEAK-NATIVE 0, archcheck 292 files 0 violations; memgate not run (no change under compiler/ or std/) |
| Test without WSL (`AXIOM_WSL=none`), and with a Linux compiler that another compiler built | `SKIP` with the reason, exit 77 |

## Commands
- Cross build (Windows, snapshot):
  `python .claude/skills/axiom-tasks/scripts/build_locked.py --lock <scratchpad>/BUILD-LOCK -- python tools/build_axiomc.py --out build --target x86_64-linux`
- Full fixed point on Linux, in a copy of the repository on the Linux file system:
  `python3 tools/build_axiomc.py --seed <copy of build/linux/axiomc> --out <dir>`; then
  `sha256sum <dir>/axiomc2 <copy of build/linux/axiomc>`.
- `tools/build_axiomc.py` needed no change on a Linux host: it starts from the given seed without axiom0 or gcc.

## Time and peak memory on Linux (8 cores, 7.9 GB)
| Compilation | Wall | Peak resident |
|---|---|---|
| A (compiler for Linux; the task gate ran at the same time) | 3045 s | 798 MB |
| B | 1557 s | 802 MB |
| C | 1327 s | 802 MB |
| whole chain | 6034 s | |
| compiler for Windows, made on Linux | 164 s | not measured |

- Memory is within the self-build budget of REQ-OWNER-012 (at most 1 GB by default).
- Time is far above the stage budget of 600 s of `tools/bootstrap.py` for the Linux target only. The Windows-hosted
  cross build for Linux is slow too (1659 s under load; 890-1175 s in T651f), against 164 s for the Windows target on
  the same Linux machine. Known cause: a `static` item makes a lookup quadratic (T799p). It matters for the owner's
  work on Ubuntu: one compiler rebuild there takes 22 to 26 minutes until that is fixed.

## The test
`tests/build_native/linux_host` needs `<compiler dir>/linux/axiomc`, built by the compiler under test from the present
sources (`build_axiomc.py --target x86_64-linux`), or `AXIOM_LINUX_COMPILER`. Without it or without WSL it skips. So a
gate that does not cross-build first shows SKIP for it. It runs the Linux part in a copy on the Linux file system
(on `/mnt/c` it was too slow: 16 of 51 entries in 15 minutes).

## --low-memory (moved to T651q; measurements only)
- One unit child of the compiler bundle, run by the Linux compiler for `--target x86_64-windows` under gdb, 49
  samples at 2 s: `pipeline_stage_own` 12 (11 of them in `pipe_is_impl_fn_clone`, covered by T799f), source 8,
  typeck 8, module split 5, interface extraction 4, code generation 3. Script `<scratchpad>/T651g/prof.sh`
  (gdb `bt` on SIGINT; the ELF symbol table gives the function names).
- Every unit child runs the whole front end over the 10 MB bundle; the bundle is lexed in the split, the interface
  extraction, the source stage and the parse stage.
- The image of `--low-memory` differs from the default image already for a two-module package
  (`e82ac4ba...` against `d5d68b79...`, 2560 bytes each): units are linked as separate objects.

## Spec deviations
none

## Follow-ups
- `tests/ui/linux_target` still assumes a Windows host (from T651f; outside this task's paths; relevant for T651i).
- T799p is the main obstacle to comfortable compiler work on Ubuntu (numbers above).
- The gate or CI should cross-build for Linux before the test, or it stays skipped there.

## Left on the machine
`~/t651g` in WSL Ubuntu-26.04 (sources, seed, chain outputs, logs `chain.log`, `after.log`); it can be deleted after
the QA gate. Logs on Windows: scratchpad `T651g/` (`cross0.log`, `gate.log`, `linuxhost.log`).

## Files changed
- tests/build_native/linux_host/linux_host.py
- tests/build_native/linux_host/linux_host.test
- _workspaces/reports/T651g-report.md

STATUS: COMPLETE round=0
