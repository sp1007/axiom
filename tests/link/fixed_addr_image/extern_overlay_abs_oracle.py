#!/usr/bin/env python3
"""T528c: freestanding `--emit obj` absolute symbol and `--format bin` constant address check for extern fn overlay."""

import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if len(sys.argv) != 4:
        print("usage: extern_overlay_abs_oracle.py <compiler> <tmp> <root>")
        return 2
    compiler, tmp, _root = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(tmp, exist_ok=True)
    src = os.path.join(HERE, "fixtures", "extern_overlay_abs.ax")
    obj = os.path.join(tmp, "extern_overlay_abs.obj")
    img = os.path.join(tmp, "extern_overlay_abs.bin")

    r = subprocess.run([compiler, "build", src, "--profile", "freestanding", "--emit", "obj", "-o", obj],
                       capture_output=True, text=True, errors="replace", timeout=120)
    if r.returncode != 0:
        print("FAIL: --emit obj failed:", r.returncode, r.stdout, r.stderr)
        return 1

    tool = shutil.which("objdump")
    if not tool:
        print("FAIL: objdump not found")
        return 1

    rt = subprocess.run([tool, "-t", obj], capture_output=True, text=True, errors="replace", timeout=60)
    if rt.returncode != 0:
        print("FAIL: objdump -t failed:", rt.stderr)
        return 1

    # Expect an absolute symbol ((sec -1) in COFF, *ABS* in ELF) with value 0x402000 for rom_fn.
    abs_hit = False
    for line in rt.stdout.splitlines():
        if "rom_fn" in line and ("(sec -1)" in line or "*ABS*" in line) and re.search(r"0*402000\b", line, re.I):
            abs_hit = True
            break
    if not abs_hit:
        print("FAIL: rom_fn not found as absolute symbol 0x402000 in objdump -t:\n" + rt.stdout)
        return 1

    rb = subprocess.run([compiler, "build", src, "--profile", "freestanding", "--format", "bin", "-o", img],
                        capture_output=True, text=True, errors="replace", timeout=120)
    if rb.returncode != 0:
        print("FAIL: --format bin failed:", rb.returncode, rb.stdout, rb.stderr)
        return 1

    with open(img, "rb") as f:
        data = f.read()

    # The constant address 0x0040_2000 should appear in the call sequence as little-endian u32 or u64.
    needle32 = struct.pack("<I", 0x00402000)
    needle64 = struct.pack("<Q", 0x00402000)
    if needle32 not in data and needle64 not in data:
        print("FAIL: constant address 0x00402000 not found in --format bin image (%d bytes)" % len(data))
        return 1

    print("EXTERN-OVERLAY-ABS ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
