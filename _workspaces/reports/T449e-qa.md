# T449e QA

## Round 0

Scope: gate of the snapshot `build-snap-T449e/` (HEAD 102d6e8e + `tools/build_axiomc.py`, `tools/tests/build_axiomc/test_build_axiomc.py`). Main tree not built or tested.

### Findings
- `taskctl.py changes T449e`: stages exactly the report, `tools/build_axiomc.py`, `tools/tests/build_axiomc/test_build_axiomc.py`; no REFUSED line (the `STATUS:` line in the report is correctly ignored).
- Self-tests: `python tools/tests/build_axiomc/run_selftests.py` in the snapshot gives `SELFTEST 46 tests, 0 failures, 0 errors`; the 5 new `Stage0Reuse` cases assert the intended behaviour (wipe on gcc/Debug cache, matching cache kept, stuck-Debug cache errors with no manifest, missing cache errors, compiler-name stem comparison).
- Original bug reproduced independently: configured `build-qa-repro` with `cmake -S bootstrap/axiom0 -B build-qa-repro -G Ninja -DCMAKE_C_COMPILER=gcc`, built it (gcc 16.1, Debug, no warnings in the build tail), then ran the HEAD `ensure_stage0`. Result: cache `CMAKE_BUILD_TYPE=Debug` with `CMAKE_C_COMPILER=clang.exe`, manifest flags `{'build_type': 'Release', 'cc': 'clang'}`. The manifest lies, as reported.
- Fix confirmed: same procedure on a fresh gcc/Debug dir with the new `ensure_stage0` printed `stage0: build dir cache disagrees with the request (...); clean configure`, then the cache was `Release` / `clang.exe` and the manifest flags `Release` / `clang` (consistent). `build_axiomc.py --out <dir> --stage 1` on that dir then gave `STAGE1 OK` (35.7 MB axiomc1, 190 s) with no stack overflow.
- No needless rebuilds: a second `ensure_stage0` on the matching tree printed `REUSED ... (inputs 2754e62dc264ce73)`. After dropping only the manifest (cache still clang/Release) it rebuilt without the "disagrees" message, so a matching cache is not wiped; `--clean-first` is added only on the pre-existing manifest-missing path.
- No false failure on a normal clang Release build: the post-build check compares compiler by file stem (`C:/msys64/ucrt64/bin/clang.exe` equals `clang`) and build type by exact string; it passed on every clang Release build above. The reverse case (QA gcc command run in a dir `build_axiomc.py` built) is already caught by the manifest's output sha256 in `reuse_blocker`, which forces a rebuild.
- Residual (not blocking): a manifest written by the old buggy code (Release recorded, Debug binary) would still be REUSED because the reuse path does not consult the cache. The affected trees are scratch build dirs; deleting the dir or `axiom0.exe.inputs.json` fixes it, and new builds can no longer produce this state.

### Follow-up judgment
Agree that the gcc warning build in `.claude/agents/axiom-qa.md` should use its own directory. With this task a shared dir is safe, but alternating the two commands would otherwise force a full axiom0 rebuild each time. Applied the one-line change (`build-snap-<ID>/build` becomes `build-snap-<ID>/build-gcc`, with a note that `build/` belongs to `build_axiomc.py`). `build-*/` is already gitignored.

The gcc 16.1 `-Werror=stringop-truncation` note in the engineer's report concerns a gcc Release configure of frozen `bootstrap/axiom0`; it is not caused by this task and is left to the architect.

## Files changed
- .claude/agents/axiom-qa.md
- _workspaces/reports/T449e-qa.md

VERDICT: PASS round=0
