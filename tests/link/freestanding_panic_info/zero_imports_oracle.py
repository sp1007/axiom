#!/usr/bin/env python3
"""T514c oracle (ADR-0058 D3, SPEC-52 AXS-FRE-011 item 3, REQ-RT-018): `PanicInfo` forwarding needs no OS and no heap.

1. `fixtures/zero_imports_panic.ax` is built with `--profile freestanding` and `-O0` / `-O1`, the source path given to
   the compiler as the bare file name (cwd = fixtures/), so the expected `PanicInfo.file` is exactly
   `zero_imports_panic.ax`. The PE32+ image must have an empty import directory and IAT and no `KERNEL32` string
   (same audit as tests/std/freestanding_core/zero_os_imports.test). Its handler compares the formatted `PanicInfo`
   byte for byte and raises `int3` (STATUS_BREAKPOINT) on a match, `ud2` (STATUS_ILLEGAL_INSTRUCTION) otherwise.
2. The same source with the expected line number changed (mutation) must end with STATUS_ILLEGAL_INSTRUCTION, which
   proves the check is live.
3. `tests/link/freestanding/fixtures/fs_panic_trap.ax` (no handler) still traps with `ud2` and has no imports.

Usage: zero_imports_oracle.py <compiler> <tmpdir> <root>. Python 3 standard library only.
"""
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

STATUS_BREAKPOINT = 0x80000003
STATUS_ILLEGAL_INSTRUCTION = 0xC000001D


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


def status(rc):
    return rc & 0xFFFFFFFF


def build_and_run(compiler, std, src_dir, name, exe, flags, what):
    cmd = [compiler, "build"] + std + ["--profile", "freestanding"] + flags + ["-o", str(exe), name]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(src_dir), timeout=300)
    expect(r.returncode == 0 and exe.exists(),
           "%s: build failed (rc=%d): %s%s" % (what, r.returncode, r.stdout.decode("utf-8", "replace")[:600],
                                              r.stderr.decode("utf-8", "replace")[:600]))
    pe_imports_empty(exe.read_bytes(), what)
    run = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    return status(run.returncode)


def main(argv):
    if len(argv) != 4:
        print("usage: zero_imports_oracle.py <compiler> <tmpdir> <root>")
        return 2
    compiler, tmp_root, root = str(Path(argv[1]).resolve()), Path(argv[2]), Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="t514c-", dir=str(tmp_root)))
    std = ["--std-root", str(root / "std")]
    fixtures = Path(__file__).resolve().parent / "fixtures"
    try:
        for flags, label in (([], "O0"), (["-O1"], "O1")):
            st = build_and_run(compiler, std, fixtures, "zero_imports_panic.ax", tmp / ("zi_%s.exe" % label), flags,
                               "zero_imports_panic/%s" % label)
            expect(st == STATUS_BREAKPOINT,
                   "zero_imports_panic/%s: status 0x%X, expected STATUS_BREAKPOINT (PanicInfo text matched)" % (label, st))
        # Mutation: a wrong expected line must be detected by the handler.
        mut_dir = tmp / "mut"
        mut_dir.mkdir()
        text = (fixtures / "zero_imports_panic.ax").read_bytes()
        needle = b"zero_imports_panic.ax:46:9: kernel halted"
        expect(text.count(needle) == 1, "fixture no longer contains the expected text %r" % needle)
        (mut_dir / "zero_imports_panic.ax").write_bytes(text.replace(needle, b"zero_imports_panic.ax:47:9: kernel halted"))
        st = build_and_run(compiler, std, mut_dir, "zero_imports_panic.ax", tmp / "zi_mut.exe", [], "zero_imports_panic/mutated")
        expect(st == STATUS_ILLEGAL_INSTRUCTION,
               "zero_imports_panic/mutated: status 0x%X, expected STATUS_ILLEGAL_INSTRUCTION (mismatch detected)" % st)
        # No handler: the panic still lowers to the `ud2` trap stub.
        trap_dir = root / "tests" / "link" / "freestanding" / "fixtures"
        st = build_and_run(compiler, std, trap_dir, "fs_panic_trap.ax", tmp / "trap.exe", [], "fs_panic_trap")
        expect(st == STATUS_ILLEGAL_INSTRUCTION, "fs_panic_trap: status 0x%X, expected STATUS_ILLEGAL_INSTRUCTION" % st)
    except OracleError as e:
        print("T514C-ZERO-IMPORTS FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("T514C-ZERO-IMPORTS ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
