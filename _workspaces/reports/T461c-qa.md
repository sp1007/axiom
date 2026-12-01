# T461c QA — `skip-unless: pymodule <name>`

## Round 0

### Checks performed (all inside `build-snap-T461c`, `-j 2`)
1. `taskctl changes T461c`: no REFUSED; stages exactly the 11 reported files (+ the report). Only harness file touched is
   `.claude/skills/axiom-testing/SKILL.md` (a locked file); `.claude/settings.json` untouched (`git diff HEAD` empty).
2. Build: `python tools/build_axiomc.py --out build` exit 0, 0 warnings, fixed point B==C
   (sha256 42a519d7...), stage0 guard OK (log `_workspaces/T461c_qa_build.log`).
3. Code review of `tools/axtest.py` diff (4 hunks, +27/-4):
   - Interpreter: `resolve_exec_tokens` maps `python`/`python3`/`*.py` to `sys.executable`; `find_spec` runs in the runner
     process, i.e. the same interpreter. Verified by reading plus the hidden-module self-test (a `sitecustomize` hiding
     reaches both the runner and the `cmd:` child). Residual (child gets script dir as `sys.path[0]`, `env: PYTHONPATH`)
     is documented in the report; harmless for mpmath.
   - SKIP reason: `python module <name> not importable` (names the module) — seen live below.
   - Malformed: `pymodule`, `pymodule a b`, `pymodule not-a-name`, `pymodule a..b`, unknown kind -> `invalid test file ...
     needs tool <name>, feature <name> or pymodule <dotted.name>` FAIL; run exit != 0 (self-test `malformed_is_error`).
   - Once per name per run: module-level memo `_PYMODULE_MEMO`. My added test `qa_memo_once` counts `find_spec` calls
     (3 calls each for present/absent/ValueError/ImportError names -> exactly 1 lookup each).
   - Stdlib only: only `importlib.util` (lazy import) added.
4. Cache key logic: diff touches neither `axtest_cache.py` nor any key material; tests with `skip-unless` were already
   uncacheable (`uncacheable_reason`, axtest.py:1371). Equivalent reproduction: HEAD runner vs new runner, `axtest.py` file
   hash pinned to a constant (it legitimately changes), separate `--cache-dir`s, over `tools/taskgate_smoke_check` +
   `tools/build_axiomc_fallback`: both `TOTAL 15 PASS 15`, both `STORED 15`, `find . -name '*.json'` path lists identical
   (diff empty).
5. Math checks, real runs with `build/axiomc2.exe`:
   - mpmath visible (1.3.0): `std/math/check_` -> `TOTAL 2 PASS 2 FAIL 0 SKIP 0`.
   - hidden (`sitecustomize.py`: `sys.modules["mpmath"]=None`; `find_spec("mpmath")` printed `None`):
     `SKIP std/math/check_tables.test: python module mpmath not importable` (same for check_vectors),
     `TOTAL 2 PASS 0 FAIL 0 SKIP 2`, exit 0.
6. Mutation: copy of the snapshot's `tests/tools` + `tools/` with HEAD's `tools/axtest.py`: all 5 engineer self-tests and
   my `qa_memo_once` FAIL (`TOTAL 6 PASS 0 FAIL 6`); the old runner rejects the directive. New runner: all pass.
7. `python tools/taskgate.py --task T461c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal
   -j 2` (log `_workspaces/T461c_qa_taskgate.log`): exit 0, `TOTAL 79 PASS 79 FAIL 0`, failing ids none, baseline OK,
   archcheck clean, tool self-tests `axtest` 145 / `gatecheck` 39 / `taskgate` 47 all OK, smoke-check OK, WEAK-NATIVE 0 in
   the task's own/changed tests (3 elsewhere in the smoke draw, pre-existing). Affected-set derivation is reasonable: the
   driver/dep_file `qa_cache_e2e_*` (7) and `tools/taskgate_smoke_check` (6) tests name `tools/axtest.py` in `cache-inputs`,
   the 2 changed math tests, the new self-tests, and the three tool self-test suites that name/change `axtest.py`; no
   UNMATCHED/UNRESOLVED/DEFERRED.
8. Extra full run `axtest ... --no-cache -j 2 std/math tools/`: `TOTAL 90 PASS 90 FAIL 0 SKIP 0 XFAIL 0`.
9. SKILL.md line: accurate (tool gcc, `feature <name>`, `pymodule <dotted.name>`, interpreter = the one running `cmd: python`).
10. Native-evidence (step 4a): not applicable — all touched tests are exec-manifest Python tests with exact `exit:`/`stdout:`
    checks (mutation in step 6 proves them live); no `.ax` run tests added.

### Findings
None blocking.

Notes (not FAILs):
- N1 `tools/axtest.py:294` — the docstring says "any error while looking counts as absent", but only
  `ImportError/ValueError/AttributeError` are caught. For a dotted name whose parent package raises on import (e.g.
  `pymodule badpkg.sub` where `badpkg/__init__.py` raises `RuntimeError`), `find_spec` propagates and the runner crashes
  with a traceback (repro: such a package on `PYTHONPATH`, one test with `skip-unless: pymodule badpkg.sub`). Non-dotted
  names and every real use (mpmath) are unaffected. Suggest `except Exception` in a later touch of the runner.
- N2 `find_spec` of a dotted name imports its parent package into the runner (stdlib semantics); documented.

### Follow-ups
- N1 above, low priority (architect may file a one-line fix task for the owner of `tools/axtest.py`).

## Files changed
- tests/tools/skip_unless_pymodule/qa_memo_once.py
- tests/tools/skip_unless_pymodule/qa_memo_once.test
- _workspaces/reports/T461c-qa.md

VERDICT: PASS round=0
