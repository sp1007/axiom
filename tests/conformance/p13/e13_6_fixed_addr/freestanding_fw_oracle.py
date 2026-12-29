#!/usr/bin/env python3
"""T529 (E13.6): Freestanding vector table + UART MMIO + ROM extern overlay objdump and --format bin verification."""

import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(ok, what, detail=""):
    if not ok:
        FAILS.append(what)
        print("FAIL: %s %s" % (what, detail))


def sections(dump):
    res = {}
    for m in re.finditer(r"^\s*\d+\s+(\S+)\s+([0-9a-f]{8})\s+([0-9a-f]+)\s", dump, re.M):
        res[m.group(1)] = (int(m.group(2), 16), int(m.group(3), 16))
    return res


def at_section(secs, prefix, name):
    for key, val in secs.items():
        if key.startswith(prefix) and key.endswith(name):
            return val
    return None


def main():
    if len(sys.argv) != 4:
        print("usage: freestanding_fw_oracle.py <compiler> <tmp> <root>")
        return 2
    compiler, tmp, _root = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(tmp, exist_ok=True)
    tool = shutil.which("objdump")
    if not tool:
        print("FAIL: objdump not found")
        return 1

    src = os.path.join(HERE, "fixtures", "freestanding_fw.ax")
    obj = os.path.join(tmp, "freestanding_fw.obj")
    img = os.path.join(tmp, "freestanding_fw.bin")
    # Pinned sections are a PE/COFF property; pin the target so the oracle
    # checks the same artifact on a Linux host (default target x86_64-linux
    # rejects @at pins) as on Windows.
    free = ["--profile", "freestanding", "--target", "x86_64-windows"]

    # 1. --emit obj: verify pinned section VMAs and absolute overlay symbols.
    r = subprocess.run([compiler, "build", src] + free + ["--emit", "obj", "-o", obj],
                       capture_output=True, text=True, errors="replace", timeout=120)
    check(r.returncode == 0, "--emit obj", r.stdout + r.stderr)
    if r.returncode == 0:
        sh = subprocess.run([tool, "-h", obj], capture_output=True, text=True, errors="replace", timeout=60)
        check(sh.returncode == 0, "objdump -h", sh.stderr)
        secs = sections(sh.stdout)
        want = [
            (".at.text.", "reset_handler", 0x08001000),
            (".at.text.", "nmi_handler", 0x08001100),
            (".at.rdata.", "VECTORS", 0x08000000),
            (".at.data.", "COUNTER", 0x08002000),
        ]
        for prefix, name, vma in want:
            got = at_section(secs, prefix, name)
            check(got is not None and got[1] == vma, "pinned %s%s at %#x" % (prefix, name, vma), str(secs))
        vec = at_section(secs, ".at.rdata.", "VECTORS")
        check(vec is not None and vec[0] == 16, "VECTORS size 16 bytes", str(vec))
        check(not any("UART0" in k for k in secs), "UART0 overlay emits no section", str(secs))
        check(not any("rom_crc32" in k for k in secs), "rom_crc32 overlay emits no section", str(secs))

        st = subprocess.run([tool, "-t", obj], capture_output=True, text=True, errors="replace", timeout=60)
        check(st.returncode == 0, "objdump -t", st.stderr)
        syms = st.stdout.splitlines()
        uart_syms = [ln for ln in syms if "UART0" in ln and ("(sec -1)" in ln or "*ABS*" in ln)
                     and re.search(r"0*40001000\b", ln, re.I)]
        rom_syms = [ln for ln in syms if "rom_crc32" in ln and ("(sec -1)" in ln or "*ABS*" in ln)
                    and re.search(r"0*40003000\b", ln, re.I)]
        check(len(uart_syms) == 1, "UART0 absolute symbol at 0x40001000", "\n".join(syms))
        check(len(rom_syms) == 1, "rom_crc32 absolute symbol at 0x40003000", "\n".join(syms))

    # 2. --format bin: verify raw binary layout, vector entries, zero gaps, and overlay constant address.
    rb = subprocess.run([compiler, "build", src] + free + ["--format", "bin", "-o", img],
                        capture_output=True, text=True, errors="replace", timeout=120)
    check(rb.returncode == 0, "--format bin", rb.stdout + rb.stderr)
    if rb.returncode == 0:
        with open(img, "rb") as f:
            data = f.read()
        check(len(data) > 0x2004, "raw image size > 0x2004", str(len(data)))
        if len(data) > 0x2004:
            v0, v1 = struct.unpack_from("<QQ", data, 0)
            check((v0, v1) == (0x08001000, 0x08001100), "vector table entries", "%#x %#x" % (v0, v1))
            check(data[16:0x1000] == bytes(0x1000 - 16), "zero gap before reset_handler")
            check(struct.pack("<I", 40) in data[0x1000:0x1100], "reset_handler code at offset 0x1000")
            check(struct.pack("<I", 2) in data[0x1100:0x1200], "nmi_handler code at offset 0x1100")
            check(struct.unpack_from("<I", data, 0x2000)[0] == 55, "COUNTER initial value 55 at offset 0x2000")
            check(data[0x1200:0x2000] == bytes(0x2000 - 0x1200), "zero gap before COUNTER")
            check(data[:2] != b"MZ" and b".drectve" not in data, "headerless raw binary")
            needle32 = struct.pack("<I", 0x40003000)
            needle64 = struct.pack("<Q", 0x40003000)
            check(needle32 in data or needle64 in data, "rom_crc32 constant address 0x40003000 in bin image")

    # 3. Negative: PE pin below ImageBase rejected with AX_LINK_AT_UNPLACEABLE.
    low_exe = os.path.join(tmp, "low.exe")
    if os.path.exists(low_exe):
        os.remove(low_exe)
    rl = subprocess.run([compiler, "build", src] + free + ["-o", low_exe],
                        capture_output=True, text=True, errors="replace", timeout=120)
    check(rl.returncode != 0 and "AX_LINK_AT_UNPLACEABLE" in rl.stdout + rl.stderr and not os.path.exists(low_exe),
          "PE pin below ImageBase rejected", rl.stdout + rl.stderr)

    # 4. Negative: --format bin outside freestanding/kernel rejected.
    h_bin = os.path.join(tmp, "hosted.bin")
    if os.path.exists(h_bin):
        os.remove(h_bin)
    rh = subprocess.run([compiler, "build", src, "--target", "x86_64-windows", "--format", "bin", "-o", h_bin],
                        capture_output=True, text=True, errors="replace", timeout=120)
    check(rh.returncode != 0 and "AX_DRIVER_FORMAT_UNSUPPORTED" in rh.stdout + rh.stderr and not os.path.exists(h_bin),
          "--format bin in hosted profile rejected", rh.stdout + rh.stderr)

    if FAILS:
        print("E13-6-FREESTANDING-FW failed: %d" % len(FAILS))
        return 1
    print("E13-6-FREESTANDING-FW ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
