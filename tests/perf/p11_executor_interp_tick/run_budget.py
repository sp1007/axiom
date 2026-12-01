#!/usr/bin/env python3
"""Deterministic MIR-step budget of the std/async executor tick under the MIR interpreter (T449c).

The wall time of `tests/std/async/waker/cancel_self_waking.ax` under `run --interp` grew from 60 s to 144 s when its
bundle moved to the live executor (reactor, timer wheel and I/O polled on every tick). This test pins the cost of an
executor tick in interpreter steps, not seconds, so a loaded machine cannot flake it and a regression is caught.

Each workload in `src/` (1000 ticks that poll one self-waking task and do no I/O and no timer work) is bundled with the
live std sources it imports (the same scheme as `tests/std/async/*`: the import closure from
`tests/std/async/structured/bundle_closure.py`, built into the temp directory on every run, so there is no committed
bundle that can go stale), run with `run --interp --step-limit <budget>`, and must print its exact stdout and exit 0.
The interpreter counts one step per executed MIR basic block and per statement, over all threads; the scheduler is
deterministic, so the count is reproducible.

  run_budget.py <compiler> <root> <tmp>            check every workload against its budget (the test)
  run_budget.py <compiler> <root> <tmp> --measure  bisect the exact step count of every workload (for the budgets)
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "std", "async", "structured"))
from bundle_closure import bundle_sources  # noqa: E402

SEEDS = [
    "std/async/waker.ax",
    "std/async/task.ax",
    "std/async/executor.ax",
]

# name -> (expected stdout, step budget, timeout seconds)
# The budget is the measured step count after T449c plus ~12% headroom (see _workspaces/reports/T449c-report.md).
WORKLOADS = {
    "local_empty_ticks": ("OK local_empty_ticks 1000\n", 630000, 600),
    "pool_empty_ticks": ("OK pool_empty_ticks 1000\n", 1470000, 900),
}

MAX_STEP_LIMIT = 2000000000  # `--step-limit` is an i32


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def build_bundle(root, name):
    program = read_text(os.path.join(HERE, "src", name + ".axsrc")).strip()
    parts = []
    for rel in bundle_sources(root, SEEDS, program):
        parts.append(read_text(os.path.join(root, rel.replace("/", os.sep))).strip())
    parts.append(program)
    return "\n\n".join(parts) + "\n"


def run(compiler, root, path, limit, timeout):
    cmd = [compiler, "run", "--interp", "--std-root", os.path.join(root, "std"), "--step-limit", str(limit), path]
    env = dict(os.environ)
    env["AXIOM_STD"] = os.path.join(root, "std")
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, "", "timeout after %d s" % timeout
    return p.returncode, p.stdout.decode("utf-8", "replace").replace("\r\n", "\n"), p.stderr.decode("utf-8", "replace")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    measure = "--measure" in sys.argv[1:]
    only = [a for a in sys.argv[1:] if a.startswith("--only=")]
    if len(args) != 3:
        print("usage: run_budget.py <compiler> <root> <tmp> [--measure]", file=sys.stderr)
        return 2
    compiler, root, tmp = args
    os.makedirs(tmp, exist_ok=True)
    failed = False
    for name in sorted(WORKLOADS):
        if only and name != only[0][len("--only="):]:
            continue
        expected, budget, timeout = WORKLOADS[name]
        path = os.path.join(tmp, name + ".ax")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(build_bundle(root, name))
        if measure:
            # Smallest limit under which the program finishes: exponential search then bisection.
            lo, hi = 0, 100000
            while True:
                rc, out, err = run(compiler, root, path, hi, timeout)
                if rc == 0 and out == expected:
                    break
                if rc != 124:
                    print("%s: unexpected rc=%s stdout=%r stderr=%s" % (name, rc, out, err[:300]))
                    return 1
                lo = hi
                hi = hi * 2
                if hi > MAX_STEP_LIMIT:
                    print("%s: more than %d steps" % (name, MAX_STEP_LIMIT))
                    return 1
            while hi - lo > 64:
                mid = (lo + hi) // 2
                rc, out, err = run(compiler, root, path, mid, timeout)
                if rc == 0 and out == expected:
                    hi = mid
                else:
                    lo = mid
            print("STEPS %s %d" % (name, hi))
            continue
        rc, out, err = run(compiler, root, path, budget, timeout)
        if rc == 124 and "step limit" in err:
            print("FAIL %s: more than %d MIR steps for 1000 ticks (budget exceeded)" % (name, budget))
            failed = True
        elif rc != 0 or out != expected:
            print("FAIL %s: rc=%s stdout=%r stderr=%s" % (name, rc, out, err[:400]))
            failed = True
        else:
            print("OK %s within %d steps" % (name, budget))
    if failed:
        return 1
    if not measure:
        print("OK executor tick step budgets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
