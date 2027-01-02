#!/usr/bin/env python3
"""T461d: compile and run math_fast -O2 perf guard."""
import argparse
import os
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--compiler", required=True)
ap.add_argument("--tmp", required=True)
ap.add_argument("--root", default=".")
a = ap.parse_args()

src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench_math_fast.ax")
exe = os.path.join(a.tmp, "bench_math_fast" + (".exe" if os.name == "nt" else ""))
p = subprocess.run(
    [a.compiler, "build", "-O2", "--std-root", os.path.join(a.root, "std"), src, "-o", exe],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)
if p.returncode != 0:
    print(p.stdout)
    sys.exit(1)

r = subprocess.run([exe], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
print(r.stdout, end="")
if r.returncode != 0:
    sys.exit(r.returncode)
print("OK math_fast_perf")
