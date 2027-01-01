#!/usr/bin/env python3
"""E16.2: PIE structure — ET_DYN, PT_INTERP/PT_DYNAMIC/RELRO/GNU_STACK,
DF_1_PIE, RELATIVE relocations, no TEXTREL, readelf clean, runs."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (Suite, parse_elf, GREET, MAIN, PT_INTERP, PT_DYNAMIC,
                    PT_GNU_RELRO, PT_GNU_STACK, DT_FLAGS_1, DT_TEXTREL, DF_1_PIE)


def main():
    s = Suite(sys.argv, "pie_structure")
    so = s.build("greet.ax", GREET, "libgreet.so", ["--kind", "dll"])
    exe = s.build("main.ax", MAIN, "prog", ["--pie", "-L", s.tmp, "-lgreet", "-lc"])
    elf = parse_elf(exe)
    s.check(elf["e_type"] == 3, "PIE e_type != ET_DYN")
    s.check(elf["e_machine"] == 62, "PIE e_machine != EM_X86_64")
    types = [p["type"] for p in elf["phdrs"]]
    for want, name in ((PT_INTERP, "PT_INTERP"), (PT_DYNAMIC, "PT_DYNAMIC"),
                       (PT_GNU_RELRO, "PT_GNU_RELRO"), (PT_GNU_STACK, "PT_GNU_STACK")):
        s.check(want in types, "PIE missing " + name)
    interp = [p for p in elf["phdrs"] if p["type"] == PT_INTERP][0]
    interp_str = elf["data"][interp["offset"]:interp["offset"] + interp["filesz"]]
    s.check(b"ld-linux" in interp_str, "PT_INTERP not ld-linux: %r" % interp_str)
    stack = [p for p in elf["phdrs"] if p["type"] == PT_GNU_STACK][0]
    s.check(stack["flags"] & 1 == 0, "PT_GNU_STACK executable")
    s.check(DT_TEXTREL not in elf["dynamic"], "DT_TEXTREL present")
    flags1 = elf["dynamic"].get(DT_FLAGS_1, [0])[0]
    if flags1 & DF_1_PIE:
        s.cases += 1
    else:
        s.finding("DF_1_PIE not set in DT_FLAGS_1 (AXS-ELFD-003)")
    text = s.readelf(exe, ["-d", "-r", "-l", "-W"])
    s.check("JUMP_SLOT" in text or "GLOB_DAT" in text, "no PLT/GOT relocation")
    if "RELATIVE" not in text:
        s.finding("no R_X86_64_RELATIVE in PIE without internal pointer data (AXS-ELFD-003 ASLR leg)")
    s.check("libc.so.6" in text and "libgreet.so" in text, "DT_NEEDED missing")
    s.readelf(so, ["-d", "-r", "-l", "-W"])
    r = s.run_prog(exe)
    s.check(r.returncode == 0 and r.stdout == b"from-printfrom-puts\n",
            "PIE run rc=%d out=%r" % (r.returncode, r.stdout))
    s.done()


if __name__ == "__main__":
    main()
