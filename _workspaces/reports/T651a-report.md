# T651a report — `build_axiomc.py` and `bootstrap.py` run on Linux and build for a chosen target

Round 0, agent T651a-impl. Developed and tested in `build-snap-T651a`; the finished files were copied to the main tree in
one step (byte-identical to the tested snapshot, HEAD had not changed them).

## Summary
- The command is `python tools/build_axiomc.py` on both systems. `--out` is now optional (default `<root>/build`).
- Linux host: no axiom0, no stage 1. Chain seed -> A -> B -> C, B == C required, names without suffix. Seed order:
  `--seed`, cached earlier build, `bootstrap/seed/` (`axiomc-x86_64-linux.xz` + `seed.json`, key `sha256` = hash of the
  **unpacked** file). A build that is already complete is reused without any seed.
- `--target x86_64-linux` (Windows): after the normal chain, `axiomc2 --target` builds `<out>/linux/axiomc`. The result
  must start with the ELF magic; otherwise the build fails and leaves no file. On a Linux host nothing extra is built.
- Linux peak memory through `hostenv.Popen` / `hostenv.peak_bytes`; an interrupt or SIGTERM kills the process tree of
  the running stage; PATH stripping also removes `cc`, `lld`, `ld.bfd`, `ld.gold`.
- Windows: chain, outputs, log lines, reduced stage-1 bundle with its fallback and build reuse are unchanged.

## Decisions (and why)
- A cached seed that cannot compile the sources ("seeded A" fails) is retried once with the repository seed: Linux has
  no full chain to fall back to. An explicit `--seed` still fails hard.
- The unpacked seed is written as `<build>/seed/axiomc-seed.unverified` and gets its name and mode 0755 only after the
  hash matched. A refused or damaged seed is deleted and nothing runs.
- An explicit `--seed` without the execute bit (copied from a Windows disk) is run from a copy in the build directory.
  It is checked against its input manifest when it has one, as before; it is the caller's own file.
- Linux has only `ru_maxrss`: the same value is printed as `peak_ws` and `peak_commit`, so memgate keeps parsing the
  lines. With `--low-memory` it is the largest single process, not the sum of parent and children (Windows: job object).
- One compiler cache directory can serve both hosts: each ignores the other's names.
- `--stage 1`, `--stage0`, `--full-chain`, `--trust-root` on Linux are errors that name the reason.
- The older tests describe the Windows-host chain, so they pin that host and now also run on Linux.

## Files changed
- tools/bootstrap.py
- tools/build_axiomc.py
- tools/tests/build_axiomc/test_build_axiomc.py
- tools/tests/build_axiomc/test_t487_qa_adversarial.py
- tools/tests/build_axiomc/test_t651a.py
- _workspaces/reports/T651a-report.md

## Tests
Unit tests with stub compilers (real processes; `test_t651a.py`, 18 new cases: seed order, wrong hash and damaged file
refused, fixed-point mismatch, peak above zero, no `.exe` in Linux names, fallback, cross build, process-tree kill).

| Check | Windows | WSL Ubuntu-26.04 (Python 3.14.4, temporary directory, removed) |
|---|---|---|
| `tools/tests/build_axiomc` | 64 OK (POSIX-only cases skipped) | 64 OK (1 skipped: the copy has no `compiler/`, `std/`) |
| `memsched`, `memgate`, `hostenv`, `taskgate` | 46, 65, 29, 54 OK | not run |

**Windows acceptance** (`--out <new dir> --stage 3`, sources of 326d50e1, unchanged scripts then new scripts):
identical hashes — `axiomc1` `1016c02f...`, `axiomc2` = `axiomc3` = `axiomc` = `ca3e0393deb1b1f4...`; fixed point and
stage-0 smoke guard OK both times. The new scripts also reused every binary of the old scripts' build directory
without rebuilding.

**Cross build with today's compiler** (driver has no Linux target yet, T651b): `--target x86_64-linux` ends rc 1,
`FAIL cross build for x86_64-linux: rc=2 ... unknown target`, no output file.

**Task gate** (snapshot on HEAD 1b1b5a4e, compiler built by the new script, fixed point `8caf20ae...`, `-j 2`):
`TOTAL 73 PASS 72 FAIL 1`, tool selftests PASS, archcheck 0 violations, `WEAK-NATIVE` 0 own, memgate not applicable,
exit 1. No C or Axiom source changed.
JSON: `build-snap-T651a/_workspaces/artifacts/taskgate-T651a.json`.

**The one failure is not from this task:** `build/stage1_bundle/reduced_compiler.test` — the reduced compiler reaches
the stubbed `compiler.mir.builder.mb_emit_storage_dead` (#259, rc 97). It is not in the baseline. Shown at HEAD:
HEAD's `bootstrap.py` and the new one give a byte-identical reduced bundle (`fc4070778cad658e`, 2489 functions
stubbed), and running the reduced `axiomc1.exe` on the full bundle stops with the same stub and rc 97. The stale data
is `tests/perf/memory/stage1_stubs.txt` (outside this task's paths). Which earlier commit made it stale was not checked.

Not tested: a real Linux seed or Linux compiler (none exists yet: T651g, T651h).

## Spec deviations
none

## Follow-ups
1. **T796, now more urgent:** until the stub list is recorded again, a full chain on HEAD (`--full-chain`, `--force`, or
   no usable seed) prints the reduced-bundle WARNING and rebuilds stage 1 from the complete bundle, which needs about
   4.3 GB. Seeded builds use the reduced compiler only for the smoke guard, which passed; `--trust-root` uses the
   complete bundle. Other gates that select the failing test need the fix or a baseline line.
2. T651h: `seed.json` needs the key `sha256` = hash of the unpacked compiler; the other keys are free.
3. T651f: `cross_build` compiles the same bundle text as the host build; a per-target bundle goes into
   `bootstrap.cross_build`.
4. QA evidence note: on WSL the selftests take 3-4 minutes, mostly PATH scans over the Windows directories WSL adds.

STATUS: COMPLETE round=0
