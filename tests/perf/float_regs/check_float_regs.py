#!/usr/bin/env python3
"""T798a: glass_timed at -O1/-O2 must contain no movq r,xmm; mov e,e; movq xmm,r group."""
import argparse, os, re, subprocess, sys
ap = argparse.ArgumentParser()
ap.add_argument("--compiler", required=True)
ap.add_argument("--tmp", required=True)
ap.add_argument("--root", default=".")
a = ap.parse_args()
src = os.path.join(a.root, "_workspaces/reports/ui-speed/glass_timed.ax")
# movq gpr,xmm (66 48 0f 7e /r) ; mov e32,e32 (89 /r, mod=11, same reg) ; movq xmm,gpr (66 48 0f 6e /r)
pat = re.compile(rb"\x66\x48\x0f\x7e([\xc0-\xff])\x89([\xc0-\xff])\x66\x48\x0f\x6e([\xc0-\xff])")
for opt in ("O1", "O2"):
    out = os.path.join(a.tmp, "glass_" + opt + (".exe" if os.name == "nt" else ""))
    p = subprocess.run([a.compiler, "build", "-" + opt, "--std-root", os.path.join(a.root, "std"), src, "-o", out],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode != 0:
        print(p.stdout.decode("utf-8", "replace")); sys.exit(1)
    data = open(out, "rb").read()
    n = 0
    for m in pat.finditer(data):
        # same GPR in all three, xmm may differ
        if (m.group(1)[0] & 7) == (m.group(2)[0] & 7) == ((m.group(2)[0] >> 3) & 7) == (m.group(3)[0] & 7):
            n += 1
    print(f"float_regs {opt} group={n}")
    if n != 0:
        sys.exit(1)
print("OK float_regs")
