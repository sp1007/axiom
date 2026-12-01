# T461c report — `skip-unless: pymodule <name>` in the test runner

## Design
- `tools/axtest.py`
  - `skip-unless:` now accepts `tool <name>`, `feature <name>` and `pymodule <dotted.name>`. A `pymodule` name must be a
    dotted Python identifier (`a`, `os.path`); anything else (`pymodule`, `pymodule a b`, `pymodule not-a-name`,
    `pymodule a..b`, an unknown kind) is an invalid-directive error (`invalid test file: line n: ... needs tool <name>,
    feature <name> or pymodule <dotted.name>`), which FAILs the test as for the other kinds.
  - New `python_module_available(name)`: `importlib.util.find_spec(name) is not None`, memoised per name in a
    module-level dict, so it is evaluated once per run. `ImportError`/`ValueError`/`AttributeError` while looking count as
    absent. `common_skip` returns `python module <name> not importable` (SKIP reason names the module).
  - A test with any `skip-unless` was already uncacheable (`uncacheable_reason`: "requires/skip-unless host feature"), so
    a SKIP/PASS decided from the host's Python is never cached. Nothing else in the cache pre-material or full key changed.
- `.claude/skills/axiom-testing/SKILL.md`: the directive-list line now mentions `feature <name>` and `pymodule <dotted.name>`.
- `tests/std/math/check_vectors.test`, `check_tables.test`: one line `skip-unless: pymodule mpmath` each (their generators
  `make_vectors.py`/`gen_tables.py` `import mpmath`).

## Which interpreter is checked, and why
`cmd:` python steps are resolved by `resolve_exec_tokens` (tools/axtest.py): a first token `python`/`python3` or `*.py`
becomes `sys.executable`, i.e. the interpreter that runs the runner. `find_spec` in the runner process therefore asks
the very interpreter that will run the step. Residual differences (documented, not defects): the child gets
`sys.path[0]` = its script's directory, and a test `env:` could add `PYTHONPATH`; neither is used by the math checks.

## Results
- New self-tests `tests/tools/skip_unless_pymodule/*.test` (+ `driver.py`, scenarios run the real runner on a scratch root):
  `present_runs` (json, os.path run and PASS), `absent_skips_with_reason` (`axiom_no_such_module_xyz`, `os.<absent>`,
  `<absent>.sub` SKIP, reason names the module, run exit 0), `malformed_is_error` (5 malformed forms FAIL naming
  pymodule, run exit != 0), `hidden_module` (a module hidden via a `sitecustomize.py` that sets `sys.modules[name]=None`:
  guarded test SKIPs, unguarded test really FAILs, visible again PASSes), `math_checks` (the two real files SKIP when
  mpmath is hidden). Each asserts exit code and exact `stdout: OK <scenario>`.
- Live proof: the same five tests against the HEAD `tools/axtest.py` (git archive copy) all FAIL (old runner rejects
  the directive: "needs `tool <name>` or `feature <name>`").
- Acceptance demo on the real tests, mpmath hidden by `PYTHONPATH=<dir with sitecustomize.py: sys.modules["mpmath"]=None>`
  (`find_spec("mpmath")` -> `None`):
  - visible: `python tools/axtest.py --compiler build-snap-T428w/build/axiomc2.exe -v --no-cache std/math/check_` ->
    `TOTAL 2 PASS 2 FAIL 0 SKIP 0 XFAIL 0`
  - hidden: `SKIP std/math/check_vectors.test: python module mpmath not importable` ...
    `TOTAL 2 PASS 0 FAIL 0 SKIP 2 XFAIL 0`
  - unguarded generator under the same hiding: `ModuleNotFoundError: import of mpmath halted; None in sys.modules`
    (shows the hiding reaches the child process, and what the FAIL used to be).
- `python tools/axtest.py --compiler build-snap-T428w/build/axiomc2.exe -j 2 --no-cache std/math tools/skip_unless_pymodule
  tools/build_axiomc_fallback tools/taskgate_smoke_check` -> `TOTAL 89 PASS 89 FAIL 0 SKIP 0 XFAIL 0`
  (main-tree `build/axiomc2.exe` is from Nov 17 and cannot compile `std.math`, so a recent snapshot compiler was used as
  a stand-in; the gate uses its own).
- Runner self-tests: `python -m unittest discover -s tools/tests/axtest -t tools/tests/axtest` -> `Ran 145 tests ... OK`.
- Cache keys unchanged for tests without the directive: ran the HEAD runner and the new runner (both with
  `runner_sha` pinned to a constant so the file hash of axtest.py itself, which legitimately changes, drops out) over
  `tools/taskgate_smoke_check tools/build_axiomc_fallback run/basic std/math/check` with separate `--cache-dir`s:
  32 stored entries each, the `entries/<prekey>/<fullkey>.json` path lists are identical (`diff` empty). The only
  differing outcome was the two math checks, which the HEAD runner (correctly) rejects because of the new directive.
- All test processes started were finished; none left running. Runs used `-j 2`.

## Notes
- Not edited: tools/tests/axtest/test_axtest.py (outside the allowed paths); the runner's behaviour is covered by the
  `tests/tools/skip_unless_pymodule` driver scenarios instead.

## Files changed
- tools/axtest.py
- .claude/skills/axiom-testing/SKILL.md
- tests/std/math/check_vectors.test
- tests/std/math/check_tables.test
- tests/tools/skip_unless_pymodule/driver.py
- tests/tools/skip_unless_pymodule/present_runs.test
- tests/tools/skip_unless_pymodule/absent_skips_with_reason.test
- tests/tools/skip_unless_pymodule/malformed_is_error.test
- tests/tools/skip_unless_pymodule/hidden_module.test
- tests/tools/skip_unless_pymodule/math_checks.test

STATUS: COMPLETE round=0
