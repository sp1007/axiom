# T449e — The axiom0 manifest never lies about the build type

## Round 0

### Root cause
`ensure_stage0` re-configured an existing build dir with `-DCMAKE_C_COMPILER=clang -DCMAKE_BUILD_TYPE=Release` without
looking at the cache already there (first configured by the QA gcc command, so Debug). It then wrote a manifest from the
*requested* values, never from what the tree was actually configured with.

### Changes (`tools/build_axiomc.py`)
- New helpers `read_cmake_cache`, `_compiler_name` (compares `gcc` / `C:/.../gcc.exe` / `GCC.EXE` by stem),
  `cache_disagreement`, `wipe_cmake_cache`.
- Before configuring: if `<out>/CMakeCache.txt` exists and its `CMAKE_C_COMPILER` or `CMAKE_BUILD_TYPE` differs from the
  request, print `stage0: build dir cache disagrees with the request (...); clean configure`, delete `CMakeCache.txt` and
  `CMakeFiles/`, and force `--clean-first` for the build. A matching cache is kept (incremental configure).
- After the build, before `write_manifest`: read the cache back; a missing cache, or a compiler/build type that differs
  from the requested ones, raises `RuntimeError` naming both values; no manifest is written (the manifest was dropped
  earlier, so the next run rebuilds clean).
- `tools/bootstrap.py` (lock) needed no change: `hash_tree` already skips CMake build trees.

### Tests (`tools/tests/build_axiomc/test_build_axiomc.py`, class `Stage0Reuse`)
The fake cmake now writes a faithful `CMakeCache.txt` (from the `-D` arguments; `stuck_build_type` simulates a cache
that keeps an old value). New cases: `test_gcc_debug_cache_is_wiped_before_release_configure` (pre-existing gcc/Debug
cache and `CMakeFiles/` are gone when cmake configures, result Release/clang, manifest says Release),
`test_matching_cache_is_kept`, `test_cache_that_stays_debug_is_an_error_and_writes_no_manifest`,
`test_missing_cache_after_build_is_an_error`, `test_compiler_name_comparison`.

### Evidence
- `python tools/tests/build_axiomc/run_selftests.py` in the snapshot: `SELFTEST 46 tests, 0 failures, 0 errors`
  (41 before + 5 new).
- Reproduction in `build-snap-T449e/build-repro` (scratch dir, removed afterwards):
  1. `cmake -S bootstrap/axiom0 -B build-repro -G Ninja -DCMAKE_C_COMPILER=gcc` then `cmake --build` (gcc 16.1.0):
     cache = `CMAKE_BUILD_TYPE=Debug`, `CMAKE_C_COMPILER=C:/msys64/ucrt64/bin/gcc.exe`.
  2. `python tools/build_axiomc.py --out build-repro --stage 2`: printed `stage0: build dir cache disagrees with the
     request (CMAKE_C_COMPILER is '.../gcc.exe', requested 'clang'; CMAKE_BUILD_TYPE is 'Debug', requested 'Release');
     clean configure`, `REBUILT .../axiom0.exe`, `STAGE1 OK` (no stack overflow), stage 2/3 `FIXED-POINT (O1) OK`,
     `BUILD-AXIOMC OK` (7m40s). Afterwards the cache says `Release` / `clang.exe` and the manifest flags are
     `{'build_type': 'Release', 'cc': 'clang'}`.

### Notes for the architect
- QA protocol (`.claude/agents/axiom-qa.md`, not edited here): the gcc warning-check build should use its own build
  directory (e.g. `build-gcc`), not `build/`, so the Debug/gcc tree never shares a dir with the `build_axiomc.py` tree.
  With this task the shared-dir case is now safe (clean reconfigure), but a separate dir also avoids a needless full
  axiom0 rebuild every time the two commands alternate.
- gcc 16.1 `-Werror=stringop-truncation` (T548-qa Follow-up 2) is recorded only: frozen `bootstrap/axiom0`
  (`obj/coff/writer.c`, `link/pe/linker.c`) fails a plain Release gcc configure; the clang build used by
  `build_axiomc.py` is unaffected. In this task's reproduction the gcc Debug build of axiom0 compiled without that
  error. Workaround for gcc Release: `-DCMAKE_C_FLAGS=-Wno-error=stringop-truncation`; a gcc-version note belongs in
  `axiom-c-stage0` (architect). `bootstrap/axiom0` was not touched.

## Files changed
- tools/build_axiomc.py
- tools/tests/build_axiomc/test_build_axiomc.py

STATUS: COMPLETE round=0
