#!/usr/bin/env python3
"""Scenario driver of the T461c tests: `skip-unless: pymodule <name>` in tools/axtest.py.

Usage: driver.py <scenario>. Prints `OK <scenario>` and exits 0 when every assertion held, otherwise prints the failed
expectation on stderr and exits 1.

Each scenario writes a few `.test` files into a scratch repository root and runs the real runner on it as a
subprocess (`--json --no-cache`; exec manifests need no compiler). The `hidden` scenarios hide a module from the
runner AND from its `cmd:` python steps through a `sitecustomize.py` on PYTHONPATH that sets `sys.modules[name] = None`
(what `importlib.util.find_spec` and `import` both treat as "not installed"), so they work on machines that do have the
module. Python 3 standard library only.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
AXTEST = REPO / "tools" / "axtest.py"
NO_SUCH = "axiom_no_such_module_xyz"


class Failure(Exception):
    pass


def expect(cond, what):
    if not cond:
        raise Failure(what)


def write(root, rel, text):
    p = Path(root) / "tests" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))


def run_runner(root, hide=()):
    env = dict(os.environ)
    if hide:
        shadow = Path(root) / "shadow"
        shadow.mkdir(exist_ok=True)
        (shadow / "sitecustomize.py").write_text(
            "import sys\nfor _n in %r:\n    sys.modules[_n] = None\n" % (list(hide),), encoding="utf-8")
        env["PYTHONPATH"] = str(shadow)
    cmd = [sys.executable, str(AXTEST), "--root", str(root), "--compiler", str(Path(root) / "no-compiler"),
           "--json", "--no-cache", "-j", "1"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=str(root))
    try:
        doc = json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        raise Failure("runner output is not JSON (rc=%d): %s %s" % (
            p.returncode, p.stdout.decode("utf-8", "replace")[:300], p.stderr.decode("utf-8", "replace")[:300]))
    res = {}
    for r in doc["results"]:
        res[r["id"] + ((" [%s]" % r["mode"]) if r["mode"] else "")] = (r["state"], r["message"])
    return res, p.returncode


def result(res, key):
    expect(key in res, "missing result %r in %r" % (key, sorted(res)))
    return res[key]


PY = 'cmd: python -c "print(\'ran\')"\nstdout-contains: ran\n'
NOOP = 'cmd: python -c "pass"\n'


def scenario_present_runs(root):
    write(root, "unit/present.test", "skip-unless: pymodule json\n" + PY)
    write(root, "unit/dotted.test", "skip-unless: pymodule os.path\n" + PY)
    res, rc = run_runner(root)
    expect(result(res, "unit/present.test")[0] == "PASS", "present module must run and PASS: %r" % (res,))
    expect(result(res, "unit/dotted.test")[0] == "PASS", "dotted present module must run: %r" % (res,))
    expect(rc == 0, "exit status %d" % rc)


def scenario_absent_skips_with_reason(root):
    write(root, "unit/absent.test", "skip-unless: pymodule %s\ncmd: python -c \"import %s\"\n" % (NO_SUCH, NO_SUCH))
    write(root, "unit/absent_child.test", "skip-unless: pymodule os.%s\ncmd: python -c \"raise SystemExit(7)\"\n" % NO_SUCH)
    write(root, "unit/absent_parent.test", "skip-unless: pymodule %s.sub\ncmd: python -c \"raise SystemExit(7)\"\n" % NO_SUCH)
    res, rc = run_runner(root)
    for k in ("absent", "absent_child", "absent_parent"):
        st, msg = result(res, "unit/%s.test" % k)
        expect(st == "SKIP", "%s must SKIP, got %s %s" % (k, st, msg))
        expect("python module" in msg and NO_SUCH in msg, "SKIP reason must name the module: %r" % msg)
    expect(rc == 0, "a SKIP must not fail the run, exit status %d" % rc)


def scenario_malformed_is_error(root):
    bad = {"noname": "pymodule", "two": "pymodule a b", "badname": "pymodule not-a-name",
           "dotdot": "pymodule a..b", "unknown_kind": "module json"}
    for k, v in bad.items():
        write(root, "unit/%s.test" % k, "skip-unless: %s\n%s" % (v, NOOP))
    res, rc = run_runner(root)
    for k in bad:
        key = "unit/%s.test [directives]" % k
        if key not in res:
            key = "unit/%s.test" % k
        st, msg = result(res, key)
        expect(st == "FAIL" and "invalid test file" in msg and "pymodule" in msg,
               "%s must be an invalid-directive FAIL naming pymodule: %s %r" % (k, st, msg))
    expect(rc != 0, "invalid tests must fail the run")


def scenario_hidden_module(root):
    """A module hidden from the interpreter: the guarded test SKIPs, an unguarded one really fails (the hiding is real)."""
    hidden = "colorsys"
    write(root, "unit/guarded.test", "skip-unless: pymodule %s\ncmd: python -c \"import %s\"\n" % (hidden, hidden))
    write(root, "unit/unguarded.test", "cmd: python -c \"import %s\"\n" % hidden)
    res, _ = run_runner(root, hide=[hidden])
    st, msg = result(res, "unit/guarded.test")
    expect(st == "SKIP" and hidden in msg, "guarded test must SKIP naming the module: %s %r" % (st, msg))
    expect(result(res, "unit/unguarded.test")[0] == "FAIL", "unguarded import must fail while hidden: %r" % (res,))
    res, _ = run_runner(root)
    expect(result(res, "unit/guarded.test")[0] == "PASS", "visible again: guarded test must PASS: %r" % (res,))


def scenario_math_checks(root):
    """The two real generator checks of tests/std/math SKIP with a reason when mpmath is not importable."""
    for name in ("check_vectors", "check_tables"):
        text = (REPO / "tests" / "std" / "math" / (name + ".test")).read_text(encoding="utf-8")
        expect("skip-unless: pymodule mpmath" in text, "%s.test lacks the pymodule directive" % name)
        write(root, "std/math/%s.test" % name, text)
    res, rc = run_runner(root, hide=["mpmath"])
    for name in ("check_vectors", "check_tables"):
        st, msg = result(res, "std/math/%s.test" % name)
        expect(st == "SKIP" and "mpmath" in msg, "%s must SKIP naming mpmath: %s %r" % (name, st, msg))
    expect(rc == 0, "exit status %d" % rc)


SCENARIOS = {n[len("scenario_"):]: f for n, f in list(globals().items()) if n.startswith("scenario_")}


def main(argv):
    if len(argv) != 2 or argv[1] not in SCENARIOS:
        print("usage: driver.py <%s>" % "|".join(sorted(SCENARIOS)), file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="t461c-") as tmp:
        try:
            SCENARIOS[argv[1]](tmp)
        except Failure as e:
            print("FAIL %s: %s" % (argv[1], e), file=sys.stderr)
            return 1
    sys.stdout.buffer.write(("OK %s\n" % argv[1]).encode("ascii"))   # LF on every host
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
