#!/usr/bin/env python3
"""T514 oracle: the freestanding `std.core` / `std.alloc` subset has zero OS dependencies (SPEC-52 AXS-FRE-003/-023).

1. Source audit. Every module of the freestanding closure (`std/core/**`, `std/alloc/**`, `std/mem/**`) must not import
   a hosted layer (`std.core.host`, `std.os`, `std.io`, `std.fs`, `std.net`, `std.process`, `std.thread`, `std.env`,
   `std.time`, `std.async`, `std.future`) and must not declare `@link` / `extern`. The modules that are knowingly
   heap/host bound are listed in HOSTED_ONLY; adding another one makes this test fail on purpose.
2. Image audit. The freestanding tests are built natively with `--profile freestanding`; the PE32+ image must have an
   empty import directory and IAT, no `KERNEL32` string, and the process exit code must be the expected sentinel.

Usage: zero_os_imports_oracle.py <compiler> <tmpdir> <root>. Python 3 standard library only.
"""
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

FORBIDDEN_MODULES = ("std.core.host", "std.os", "std.io", "std.fs", "std.net", "std.process", "std.thread",
                     "std.env", "std.time", "std.async", "std.future")

# Modules inside the audited trees that are hosted-only by design (they use `host.heap_*`); nothing in `std/core`
# (other than `host.ax` intrinsic declarations) may use `host.heap_*`, and nothing in the freestanding closure may
# import them. Kept explicit so a new offender is a test failure, not a silent addition.
HOSTED_ONLY = {
    "std/core/host.ax",
    "std/alloc/host_heap.ax",
    "std/alloc/box.ax",
    "std/alloc/vec.ax",
    "std/alloc/sort.ax",
    "std/alloc/arena.ax",
    "std/alloc/vec_iter.ax",
}

IMAGES = (
    ("core_fmt_layout.ax", 42),
    ("alloc_fixed_arena.ax", 42),
    ("foreign_dma.ax", 42),
    ("global_alloc_static_bump.ax", 42),
    ("spec52_example2_dma.ax", 42),
)


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def audit_sources(root):
    # AXS-FRE-003: no module under std/core (except host.ax itself) may be in HOSTED_ONLY or use host.heap_*.
    for rel in sorted(HOSTED_ONLY):
        if rel.startswith("std/core/"):
            expect(rel == "std/core/host.ax",
                   "%s is under std/core but listed in HOSTED_ONLY (AXS-FRE-003: std.core must be heap-free)" % rel)
    use_re = re.compile(r"^\s*(?:pub\s+)?use\s+([A-Za-z0-9_.]+)", re.M)
    checked = 0
    for tree in ("std/core", "std/alloc", "std/mem"):
        for path in sorted((root / tree).rglob("*.ax")):
            rel = path.relative_to(root).as_posix()
            if rel in HOSTED_ONLY:
                continue
            text = path.read_text(encoding="utf-8")
            code = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("//"))
            for m in use_re.finditer(code):
                target = m.group(1)
                for bad in FORBIDDEN_MODULES:
                    expect(not (target == bad or target.startswith(bad + ".")),
                           "%s imports hosted module %s (freestanding closure must stay OS-free)" % (rel, target))
            expect("@link" not in code, "%s declares @link" % rel)
            expect(not re.search(r"^\s*extern\b", code, re.M), "%s declares an extern block" % rel)
            checked += 1
    expect(checked >= 20, "source audit looked at only %d modules" % checked)
    return checked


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


def audit_images(compiler, tmp, root):
    std = ["--std-root", str(root / "std")]
    for name, code in IMAGES:
        src = root / "tests" / "std" / "freestanding_core" / name
        exe = tmp / (src.stem + ".exe")
        cmd = [compiler, "build"] + std + ["--profile", "freestanding", "-o", str(exe), str(src)]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
        expect(r.returncode == 0 and exe.exists(), "build of %s failed: %s" % (name, r.stdout.decode("utf-8", "replace")[:600]))
        pe_imports_empty(exe.read_bytes(), name)
        run = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        expect(run.returncode == code, "%s: exit code %d, expected %d" % (name, run.returncode, code))


def main(argv):
    if len(argv) != 4:
        print("usage: zero_os_imports_oracle.py <compiler> <tmpdir> <root>")
        return 2
    compiler, tmp, root = argv[1], Path(argv[2]), Path(argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        n = audit_sources(root)
        audit_images(compiler, tmp, root)
    except OracleError as e:
        print("ZERO-OS-IMPORTS FAIL: %s" % e)
        return 1
    print("ZERO-OS-IMPORTS ok (%d modules audited, %d images)" % (n, len(IMAGES)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
