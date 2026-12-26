#!/usr/bin/env python3
"""T799q QA: the indexed pass over the object for Linux still reports the FIRST unsupported reference, once.

Usage: qa_linux_first_error.py <compiler> <tmp>
"""

import os
import subprocess
import sys

# Function values in static tables pass the MIR reach check and are refused by the pass over the object, which stops at
# the first one.
TABLES = """use std.thread.yield_now

extern "C" {
    fn puts(s: *const u8) -> i32
}

static A: [3]unsafe extern "C" fn(*const u8) -> i32 = [puts, puts, puts]

static T: [2]fn() = [yield_now, yield_now]

fn main() -> i32 {
    T[0]()
    T[1]()
    let _t = A
    0
}
"""

REPEAT = """use std.thread.yield_now

fn a() {
    let t = [yield_now; 3]
    t[0]()
}

fn b() {
    let t = [yield_now; 2]
    t[1]()
}

fn main() -> i32 {
    b()
    a()
    0
}
"""

# name -> (source, text of the first error, its place, text that must not appear)
CASES = {
    "tables": (TABLES, "`puts`", ":7:1", "thread"),
    "repeat": (REPEAT, "`yield_now`", ":8:1", ".ax:4:"),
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
