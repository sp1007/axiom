#!/usr/bin/env python3
"""E16.9 (T652): host independence manifest (SPEC-80 AXS-ELFS-061, ADR-0068 D2/D6).

Builds a fixed set of programs for an explicit target and prints one SHA-256 line per
artifact.  Run it on a Linux host and on a Windows host from the same commit with the
same compiler generation; the two manifests must be identical, diagnostics included.
This script does not compare across hosts by itself: one host cannot prove the other
host's bytes, and the suite never claims it did.

Usage: host_independence.py <compiler> <root> <tmp> [target]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Suite, sha256  # noqa: E402
from elf_structure import PROBE  # noqa: E402


def main():
    target = sys.argv[4] if len(sys.argv) > 4 else "x86_64-linux"
    suite = Suite(sys.argv[:4], "host_independence")
    programs = {
        "elf_probe": PROBE,
        "hello": "module hi\nuse std.io.println\n"
                 "fn main() -> i32 { println(\"Xin chào thế giới\"); 7 }\n",
        "numeric": open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     "programs", "numeric.ax.in"), encoding="utf-8").read(),
    }
    for name in sorted(programs):
        src = suite.write(name + ".ax", programs[name])
        for level in ("-O0", "-O1"):
            exe = suite.build_ok([src], "%s%s" % (name, level[1:]), [level], target=target)
            print("HOST-INDEPENDENCE %s %s %s %s" % (target, name, level, sha256(exe)))
        obj = suite.build_ok([src], name + ".o", ["-O1", "--kind", "obj"], target=target)
        print("HOST-INDEPENDENCE %s %s obj %s" % (target, name, sha256(obj)))
    # Diagnostics are part of the identity: one error, printed verbatim for comparison.
    suite.write("bad.ax", "module bad\nfn main() -> i32 { true }\n")
    # Relative source path, so the diagnostic text itself is host-independent.
    _out, r = suite.build(["bad.ax"], "bad_out", [], target=target, cwd=suite.tmp,
                          expect_fail=True)
    print("HOST-INDEPENDENCE %s diagnostic-exit %d" % (target, r.returncode))
    sys.stdout.buffer.write(r.stdout + r.stderr)


if __name__ == "__main__":
    main()
