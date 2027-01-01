#!/usr/bin/env python3
"""E16.2: lazy PLT vs eager BIND_NOW / full RELRO (AXS-ELFD-023)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (Suite, parse_elf, GREET, MAIN, PT_GNU_RELRO,
                    DT_BIND_NOW, DT_FLAGS, DT_FLAGS_1, DF_BIND_NOW, DF_1_NOW)


def main():
    s = Suite(sys.argv, "binding_policy")
    s.build("greet.ax", GREET, "libgreet.so", ["--kind", "dll"])
    eager = s.build("main.ax", MAIN, "prog_eager",
                    ["--pie", "-L", s.tmp, "-lgreet", "-lc"])
    lazy = s.build("main.ax", MAIN, "prog_lazy",
                   ["--pie", "--lazy-plt", "-L", s.tmp, "-lgreet", "-lc"])
    e = parse_elf(eager)
    if DT_BIND_NOW in e["dynamic"] or e["dynamic"].get(DT_FLAGS, [0])[0] & DF_BIND_NOW \
            or e["dynamic"].get(DT_FLAGS_1, [0])[0] & DF_1_NOW:
        s.cases += 1
    else:
        s.finding("default PIE has no BIND_NOW (full RELRO, AXS-ELFD-023)")
    s.check(any(p["type"] == PT_GNU_RELRO for p in e["phdrs"]),
            "eager PIE missing PT_GNU_RELRO")
    lz = parse_elf(lazy)
    s.check(DT_BIND_NOW not in lz["dynamic"], "lazy PIE still has DT_BIND_NOW")
    s.check(any(p["type"] == PT_GNU_RELRO for p in lz["phdrs"]),
            "lazy PIE missing PT_GNU_RELRO (partial RELRO)")
    for exe in (eager, lazy):
        s.readelf(exe, ["-d", "-r", "-l", "-W"])
        r = s.run_prog(exe)
        s.check(r.returncode == 0 and r.stdout == b"from-printfrom-puts\n",
                "%s rc=%d" % (exe, r.returncode))
    s.done()


if __name__ == "__main__":
    main()
