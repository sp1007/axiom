#!/usr/bin/env python3
"""T799q QA: the indexed pass over the object for Linux still reports the FIRST unsupported reference, once.

Usage: qa_linux_first_error.py <compiler> <tmp>
"""

import os
import subprocess
import sys

# Function values in static tables pass the MIR reach check and are refused by the pass over the object, which stops at
# the first one.
# `aio_*` intrinsics are still refused for x86_64-linux (T651j made `std.thread.yield_now` work there, and foreign
# `extern "C"` declarations are allowed since T066), so they are the refused operation both cases reach.
TABLES = """use std.core.host.aio_create
use std.core.host.aio_destroy

static T: [2]fn() -> i64 = [aio_create, aio_create]

static U: [2]fn(i64) -> i64 = [aio_destroy, aio_destroy]

fn main() -> i32 {
    let _x = T[0]()
    let _y = T[1]()
    let _z = U[0](0i64)
    0
}
"""

# The refused operation is named once, in `make_reactor`; the repeat arrays in `a` and `b` both reach it. The pass
# must report that first reference once, not the second function's reference to it.
REPEAT = """use std.core.host.aio_create

fn make_reactor() -> i64 {
    aio_create()
}

fn a() {
    let t = [make_reactor; 3]
    let _x = t[0]()
}

fn b() {
    let t = [make_reactor; 2]
    let _x = t[1]()
}

fn main() -> i32 {
    b()
    a()
    0
}
"""

# name -> (source, text of the first error, its place, text that must not appear)
CASES = {
    "tables": (TABLES, "`aio_create`", ":4:1", "aio_destroy"),
    "repeat": (REPEAT, "`aio_create`", ":4:5", ".ax:13:"),
}


def main():
    compiler, tmp = os.path.abspath(sys.argv[1]), sys.argv[2]
    ok = True
    for name, (source, first, place, absent) in CASES.items():
        path = os.path.join(tmp, "qa_first_%s.ax" % name)
        out = os.path.join(tmp, "qa_first_%s.elf" % name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(source)
        p = subprocess.run([compiler, "build", "--target", "x86_64-linux", path, "-o", out],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
        text = p.stdout.decode("utf-8", "replace")
        good = (p.returncode == 1 and first in text and name + ".ax" + place in text and absent not in text
                and text.count("error[AX_TARGET_UNSUPPORTED_OP]") == 1 and not os.path.exists(out))
        print("%s first error: %s" % ("OK" if good else "FAIL", name))
        if not good:
            print("exit %d\n%s" % (p.returncode, text[-2000:]))
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
