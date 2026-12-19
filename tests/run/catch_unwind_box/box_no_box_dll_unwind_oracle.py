#!/usr/bin/env python3
"""T584 oracle: under `--panic unwind`, native images whose functions own a `Box<T: Drop>` inside an aggregate (a struct
field, an `Option`, a tuple, an array, an enum payload, a `Vec`) must import no DLL other than the known system ones.

Before T584 the unwind cleanup drop of a moved `box_new` temporary called the generic, never instantiated `Box$drop`,
which the PE linker imported as `Box.dll!drop`; the loader then refused to start the image (0xC0000135). This oracle
builds each image with `--panic unwind` at -O0 and -O1, parses the PE32+ import directory table, checks every imported
DLL against an allow-list of Windows system DLLs (and that no `box.dll` bytes are present at all), then runs the image
and compares exit code and stdout exactly.

Usage: box_no_box_dll_unwind_oracle.py <compiler> <tmpdir> <root>. Python 3 standard library only.
"""
import struct
import subprocess
import sys
from pathlib import Path

IMAGES = (
    ("box_in_struct_field_exit_zero.ax", b"drop\n"),
    (
        "box_nested_struct_option_unwind.ax",
        b"built\ndrop tok 2\ndrop tok 1\ncaught division by zero\nbuilt\ndrop tok 2\ndrop tok 1\nok 3\n",
    ),
    (
        "box_in_tuple_array_enum_unwind.ax",
        b"tuple built\ndrop tok 12\ndrop tok 10\ndrop tok 11\ncaught division by zero\n"
        b"array built\ndrop tok 22\ndrop tok 20\ndrop tok 21\ncaught division by zero\n"
        b"enum built\ndrop tok 32\ndrop tok 30\ndrop tok 31\ncaught division by zero\ndone\n",
    ),
)
OPT_LEVELS = ([], ["-O1"])
SYSTEM_DLLS = frozenset(
    (
        "kernel32.dll",
        "ntdll.dll",
        "kernelbase.dll",
        "advapi32.dll",
        "bcrypt.dll",
        "user32.dll",
        "ws2_32.dll",
        "shell32.dll",
        "ole32.dll",
        "synchronization.dll",
        "api-ms-win-core-synch-l1-2-0.dll",
    )
)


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
    here = root / "tests" / "run" / "catch_unwind_box"
    std = ["--std-root", str(root / "std")]
    count = 0
    for name, expected_stdout in IMAGES:
        src = here / name
        for opt in OPT_LEVELS:
            tag = src.stem + ("-O1" if opt else "-O0")
            exe = tmp / (tag + ".exe")
            cmd = [compiler, "build"] + std + ["--panic", "unwind"] + opt + ["-o", str(exe), str(src)]
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            out = (r.stdout + r.stderr).decode("utf-8", "replace")
            expect(r.returncode == 0 and exe.exists(), "build of %s failed: %s" % (tag, out[:800]))
            raw = exe.read_bytes()
            dlls = pe_imported_dlls(raw, tag)
            expect(dlls, "%s: no import directory found" % tag)
            bad = [d for d in dlls if d.lower() not in SYSTEM_DLLS]
            expect(not bad, "%s: non-system DLL import(s) %s in %s" % (tag, bad, dlls))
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
        print("usage: box_no_box_dll_unwind_oracle.py <compiler> <tmpdir> <root>")
        return 2
    compiler, tmp, root = argv[1], Path(argv[2]), Path(argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        n = audit(compiler, tmp, root)
    except OracleError as e:
        print("BOX-NO-BOX-DLL-UNWIND FAIL: %s" % e)
        return 1
    print("BOX-NO-BOX-DLL-UNWIND ok (%d images)" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
