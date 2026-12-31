#!/usr/bin/env python3
"""T599i: an array pattern naming k elements of a [20000]R (R: Drop) compiles in
under 2 s at -O0, for [x, ..], [.., x] and [a, .., b].

Before T599i every element became its own partial-move leaf with its own drop
flag, projection comparisons resolved constant indices by scanning the whole
body, and array drop expansion emitted one block per element: N=800 took 16 s,
N=20000 did not finish. Now the unnamed elements stay together as one range
piece dropped through a loop.

Each shape is compiled twice and the faster wall time must be under the limit
(host-load jitter only ever inflates a sample). Prints `OK array pattern perf`
on success, `FAIL ...` (exit 1) otherwise.
"""

import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

SHAPES = {
    "prefix": "let [x, ..] = a\n x.id as usize",
    "suffix": "let [.., x] = a\n x.id as usize",
    "both": "let [p, .., q] = a\n (p.id + q.id) as usize",
}

TEMPLATE = """struct R { id: usize }
impl Drop for R { fn drop(self: mut_view<R>) { } }
fn f(a: [20000]R) -> usize { %s }
fn main() -> i32 { 0 }
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True)
    ap.add_argument("--tmp", required=True)
    ap.add_argument("--limit", type=float, default=2.0)
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()

    os.makedirs(args.tmp, exist_ok=True)
    std_root = os.path.join(ROOT, "std")
    failed = False
    for name, body in sorted(SHAPES.items()):
        src = os.path.join(args.tmp, "array_pattern_%s.ax" % name)
        with open(src, "w") as fh:
            fh.write(TEMPLATE % body)
        exe = os.path.join(args.tmp, "array_pattern_%s.bin" % name)
        times = []
        for _ in range(2):
            start = time.monotonic()
            try:
                proc = subprocess.run(
                    [args.compiler, "build", src, "-O0", "--std-root", std_root, "-o", exe],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=args.timeout,
                )
            except subprocess.TimeoutExpired:
                print("FAIL array pattern %s: compile exceeded %.0fs" % (name, args.timeout))
                return 1
            times.append(time.monotonic() - start)
            if proc.returncode != 0:
                sys.stdout.write(proc.stdout.decode("utf-8", "replace"))
                print("FAIL array pattern %s: compiler exit %d" % (name, proc.returncode))
                return 1
        best = min(times)
        print("array pattern %s: %.3fs %.3fs (limit %.1fs)" % (name, times[0], times[1], args.limit))
        if best >= args.limit:
            failed = True
    if failed:
        print("FAIL array pattern perf: a shape took >= %.1fs" % args.limit)
        return 1
    print("OK array pattern perf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
