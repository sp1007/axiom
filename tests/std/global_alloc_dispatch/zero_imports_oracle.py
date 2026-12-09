#!/usr/bin/env python3
"""T514b oracle: a freestanding image whose `Box` / `Vec` go through `@global_allocator` imports nothing.

For each program in IMAGES and each optimisation level, builds `--profile freestanding` natively, checks that the PE32+
image has an empty import directory and IAT, mentions no KERNEL32 and no `__ax_host_heap` symbol, and that the process
exits with the expected code (ADR-0058 D2, SPEC-52 AXS-FRE-012 item 3 / AXS-FRE-021). Same image audit as
`tests/std/freestanding_core/zero_os_imports_oracle.py`.

Usage: zero_imports_oracle.py <compiler> <tmpdir> <root>. Python 3 standard library only.
"""
import struct
import subprocess
import sys
from pathlib import Path

IMAGES = (
    ("freestanding_box_vec.ax", 42),
)
OPT_LEVELS = ([], ["-O1"])


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def pe_imports_empty(data, what):
    expect(data[:2] == b"MZ", "%s: not an MZ image" % what)
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    expect(data[pe:pe + 4] == b"PE\0\0", "%s: no PE signature" % what)
    opt = pe + 24
    expect(struct.unpack_from("<H", data, opt)[0] == 0x20B, "%s: not PE32+" % what)
    ndir = struct.unpack_from("<I", data, opt + 108)[0]
    dirs = [struct.unpack_from("<II", data, opt + 112 + 8 * i) for i in range(ndir)]
    expect(dirs[1] == (0, 0), "%s: import directory not empty: %s" % (what, dirs[1]))
    expect(ndir <= 12 or dirs[12] == (0, 0), "%s: IAT directory not empty: %s" % (what, dirs[12]))
    expect(b"KERNEL32" not in data.upper(), "%s: image mentions KERNEL32" % what)
    expect(b"__ax_host_heap" not in data, "%s: image references the host heap" % what)


def audit(compiler, tmp, root):
    here = root / "tests" / "std" / "global_alloc_dispatch"
    std = ["--std-root", str(root / "std")]
    count = 0
    for name, code in IMAGES:
        src = here / name
        for opt in OPT_LEVELS:
            tag = src.stem + ("-O1" if opt else "")
            exe = tmp / (tag + ".exe")
            cmd = [compiler, "build"] + std + opt + ["--profile", "freestanding", "-o", str(exe), str(src)]
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            out = (r.stdout + r.stderr).decode("utf-8", "replace")
            expect(r.returncode == 0 and exe.exists(), "build of %s failed: %s" % (tag, out[:800]))
            pe_imports_empty(exe.read_bytes(), tag)
            run = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            expect(run.returncode == code, "%s: exit code %d, expected %d" % (tag, run.returncode, code))
            count += 1
    return count


def main(argv):
    if len(argv) != 4:
        print("usage: zero_imports_oracle.py <compiler> <tmpdir> <root>")
        return 2
    compiler, tmp, root = argv[1], Path(argv[2]), Path(argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        n = audit(compiler, tmp, root)
    except OracleError as e:
        print("GLOBAL-ALLOC-ZERO-IMPORTS FAIL: %s" % e)
        return 1
    print("GLOBAL-ALLOC-ZERO-IMPORTS ok (%d images)" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
