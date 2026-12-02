#!/usr/bin/env python3
"""T504 QA regression: the hosted fixed-address backing (VirtualQuery/VirtualAlloc, SPEC-50 AXS-UNS-025 item 2) must not leak into
the freestanding / kernel profiles (ADR-0001 section 3: @addr is meant for those profiles), nor into code without @addr.

usage: qa_freestanding_direct.py <compiler> <root> <tmp>
"""
import os
import subprocess
import sys

compiler, root, tmp = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(tmp, exist_ok=True)

MMIO = (
    "@addr(0x4000_1000) unsafe static mut UART_DR: u32;\n"
    "pub fn main() -> i32 {\n"
    "    unsafe { UART_DR = 65u32; }\n"
    "    0\n"
    "}\n"
)
PLAIN = (
    "pub fn main() -> i32 {\n"
    "    let v: u32 = 65u32;\n"
    "    v as i32\n"
    "}\n"
)
BANNED = (b"VirtualQuery", b"VirtualAlloc", b"KERNEL32")


def build_obj(name, src, profile):
    ax = os.path.join(tmp, name + ".ax")
    obj = os.path.join(tmp, name + ".obj")
    with open(ax, "w", newline="\n") as f:
        f.write(src)
    if os.path.exists(obj):
        os.remove(obj)
    cmd = [compiler, "build"]
    if profile:
        cmd.append("--profile=" + profile)
    cmd += ["--emit=obj", "-o", obj, ax]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not os.path.exists(obj):
        print("QA-FREESTANDING FAIL: %s did not build: %s" % (name, (r.stdout + r.stderr)[:400]))
        sys.exit(1)
    with open(obj, "rb") as f:
        return f.read()


fails = []
for name, src, profile in (
    ("mmio_freestanding", MMIO, "freestanding"),
    ("mmio_kernel", MMIO, "kernel"),
    ("plain_hosted", PLAIN, None),
):
    data = build_obj(name, src, profile)
    for b in BANNED:
        if b in data:
            fails.append("%s (profile=%s) object references %s" % (name, profile or "hosted", b.decode()))

# The inspect dumps must show the code the object really contains (round 1): `--emit=lir` has no hosted backing calls and the
# `--emit=mc` bytes of `main` (no relocations in this program) appear verbatim in the `--emit=obj` of the same profile.
for profile in ("freestanding", "kernel"):
    ax = os.path.join(tmp, "mmio_" + profile + ".ax")
    obj = os.path.join(tmp, "mmio_" + profile + ".obj")
    for emit in ("lir", "mc"):
        r = subprocess.run([compiler, "inspect", "--profile=" + profile, "--emit=" + emit, ax], capture_output=True, timeout=300)
        out = r.stdout
        if r.returncode != 0 or not out:
            fails.append("inspect --emit=%s (profile=%s) failed: %s" % (emit, profile, r.stderr[:200]))
            continue
        if emit == "lir":
            for b in BANNED:
                if b in out:
                    fails.append("inspect --emit=lir (profile=%s) shows hosted backing: %s" % (profile, b.decode()))
        else:
            try:
                code = bytes(int(x, 16) for x in out.split())
            except ValueError:
                fails.append("inspect --emit=mc (profile=%s) is not a hex byte list" % profile)
                continue
            with open(obj, "rb") as f:
                if code not in f.read():
                    fails.append("inspect --emit=mc (profile=%s) bytes are not the code of the object" % profile)

if fails:
    for line in fails:
        print("QA-FREESTANDING FAIL: " + line)
    sys.exit(1)
print("QA-FREESTANDING PASS")
