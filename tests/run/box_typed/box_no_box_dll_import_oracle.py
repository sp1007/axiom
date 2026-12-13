#!/usr/bin/env python3
"""T514k oracle: native images using `std.alloc.box.box_new` must never import `Box.dll`.

Previously, `std/alloc/box.ax` declared bare `Box` in its signatures so native codegen emitted an unresolved
`Box.dll!drop` import. This oracle builds `box_drop_order.ax` and `box_nested_drop.ax` at -O0 and -O1, parses the PE32+
import directory table to confirm no DLL named `Box.dll` (case-insensitive) is imported, and runs the native image.

Usage: box_no_box_dll_import_oracle.py <compiler> <tmpdir> <root>. Python 3 standard library only.
"""
import struct
import subprocess
import sys
from pathlib import Path

IMAGES = (
    (
        "box_drop_order.ax",
        b"inferred made 7\ndrop 7\ndealloc 1\nexplicit made 9\nmutated 12\ndrop 12\ndealloc 2\ndone drops=2 allocs=2 deallocs=2\n",
    ),
    (
        "box_nested_drop.ax",
        b"nested id=55\ndrop 55\ndealloc size=4\ndealloc size=8\ndone drops=1 allocs=2 deallocs=2\n",
    ),
)
OPT_LEVELS = ([], ["-O1"])


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def rva_to_off(data, pe, rva):
    n_sec = struct.unpack_from("<H", data, pe + 6)[0]
    opt_sz = struct.unpack_from("<H", data, pe + 20)[0]
    sec_off = pe + 24 + opt_sz
    for i in range(n_sec):
        s = sec_off + i * 40
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, s + 8)
        span = max(vsize, rsize)
        if vaddr <= rva < vaddr + span:
            return rptr + (rva - vaddr)
    return None


def pe_imported_dlls(data, what):
    expect(data[:2] == b"MZ", "%s: not an MZ image" % what)
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    expect(data[pe:pe + 4] == b"PE\0\0", "%s: no PE signature" % what)
    opt = pe + 24
    expect(struct.unpack_from("<H", data, opt)[0] == 0x20B, "%s: not PE32+" % what)
    ndir = struct.unpack_from("<I", data, opt + 108)[0]
    if ndir <= 1:
        return []
    imp_rva, imp_size = struct.unpack_from("<II", data, opt + 112 + 8)
    if imp_rva == 0 or imp_size == 0:
        return []
    off = rva_to_off(data, pe, imp_rva)
    expect(off is not None, "%s: cannot map import directory RVA 0x%x" % (what, imp_rva))
    dlls = []
    pos = off
    while pos + 20 <= len(data):
        ilt, ts, fwd, name_rva, iat = struct.unpack_from("<IIIII", data, pos)
        if ilt == 0 and ts == 0 and fwd == 0 and name_rva == 0 and iat == 0:
            break
        name_off = rva_to_off(data, pe, name_rva)
        expect(name_off is not None, "%s: cannot map DLL name RVA 0x%x" % (what, name_rva))
        end = data.find(b"\0", name_off)
        expect(end != -1, "%s: unterminated DLL name" % what)
        dlls.append(data[name_off:end].decode("ascii", "replace"))
        pos += 20
    return dlls


def audit(compiler, tmp, root):
    here = root / "tests" / "run" / "box_typed"
    std = ["--std-root", str(root / "std")]
    count = 0
    for name, expected_stdout in IMAGES:
        src = here / name
        for opt in OPT_LEVELS:
            tag = src.stem + ("-O1" if opt else "")
            exe = tmp / (tag + ".exe")
            cmd = [compiler, "build"] + std + opt + ["-o", str(exe), str(src)]
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            out = (r.stdout + r.stderr).decode("utf-8", "replace")
            expect(r.returncode == 0 and exe.exists(), "build of %s failed: %s" % (tag, out[:800]))
            raw = exe.read_bytes()
            dlls = pe_imported_dlls(raw, tag)
            bad = [d for d in dlls if d.lower() == "box.dll"]
            expect(not bad, "%s: unexpected Box.dll import in %s" % (tag, dlls))
            expect(b"box.dll" not in raw.lower(), "%s: image contains 'box.dll' bytes" % tag)
            run = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            expect(run.returncode == 0, "%s: exit code %d, expected 0" % (tag, run.returncode))
            expect(
                run.stdout == expected_stdout,
                "%s: stdout mismatch:\n  got:  %r\n  want: %r" % (tag, run.stdout, expected_stdout),
            )
            count += 1
    return count


def main(argv):
    if len(argv) != 4:
        print("usage: box_no_box_dll_import_oracle.py <compiler> <tmpdir> <root>")
        return 2
    compiler, tmp, root = argv[1], Path(argv[2]), Path(argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        n = audit(compiler, tmp, root)
    except OracleError as e:
        print("BOX-NO-BOX-DLL FAIL: %s" % e)
        return 1
    print("BOX-NO-BOX-DLL ok (%d images)" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
