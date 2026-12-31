#!/usr/bin/env python3
"""E16.9 (T652): speed of the shared register convention (ADR-0068 "Revisit" D2).

Times the P15 benchmarks (`tools/bench/bench_*.ax`) built at -O1 for `x86_64-linux` and,
when this host can run them, for `x86_64-windows`, on the same machine.  There is no
limit: the numbers are recorded (README, "Benchmark numbers") so the D2 decision can be
revisited with data.  A benchmark that exits non-zero fails the run; timing itself never
fails.  On a Linux host the Windows leg is reported NOT-CHECKED, not estimated.

Usage: bench.py <compiler> <root> <tmp> [repetitions]
"""

import glob
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Suite  # noqa: E402


def time_runs(suite, exe, reps, linux):
    times = []
    for _ in range(reps):
        start = time.perf_counter()
        if linux:
            r = suite.execute_linux(exe, timeout=300)
        else:
            suite.runs += 1
            r = suite.run([exe], timeout=300)
        times.append(time.perf_counter() - start)
        suite.check(r.returncode == 0,
                    "benchmark %s exited %s: %r" % (exe, r.returncode, r.stderr[-300:]))
    return statistics.median(times)


def main():
    reps = int(sys.argv[4]) if len(sys.argv) > 4 else 5
    suite = Suite(sys.argv[:4], "bench")
    sources = sorted(glob.glob(os.path.join(suite.root, "tools", "bench", "bench_*.ax")))
    suite.check(len(sources) >= 7, "expected the P15 benchmarks in tools/bench, found %d"
                % len(sources))
    for src in sources:
        name = os.path.splitext(os.path.basename(src))[0]
        exe = suite.build_ok([src], name + "_linux", ["-O1"], target="x86_64-linux")
        linux_s = time_runs(suite, exe, reps, linux=True)
        if os.name == "nt":
            win_exe = suite.build_ok([src], name + "_windows.exe", ["-O1"],
                                     target="x86_64-windows")
            win_s = time_runs(suite, win_exe, reps, linux=False)
            print("BENCH %s linux %.4fs windows %.4fs (median of %d)"
                  % (name, linux_s, win_s, reps))
        else:
            print("BENCH %s linux %.4fs (median of %d)" % (name, linux_s, reps))
    if os.name != "nt":
        suite.skip_leg("Windows benchmark leg: needs a Windows host (same machine) "
                       "for the ADR-0068 D2 comparison")
    suite.done()


if __name__ == "__main__":
    main()
