#!/usr/bin/env python3
"""T651m: text of any length reaches a real console whole (`__ax_host_write`, std/sys/windows/io.ax).

Usage (exec manifest): console_write.py <compiler> <root> <tmp>

The driver leaves its console, allocates a new one with a wide screen buffer, runs the program natively with its
standard output and error on that console, and reads the screen back. The interpreter is not run: it writes through the
provider that is built into the compiler.
"""

import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

PAIR = "\U0001F600"
# All cases together fill fewer than the 30 rows of a new console window, so nothing scrolls away even if the console
# host takes the larger buffer back.
WIDTH = 1000
ROWS = 100


def units(text):
    return len(text.encode("utf-16-le")) // 2


def letters(count, alphabet="abcdefghijklmnopqrstuvwxyz0123456789"):
    """`count` letters in which a lost, repeated or moved piece shows."""
    out = []
    block = 0
    while len(out) < count:
        out.extend(("%d:" % block) + alphabet)
        block += 1
    return "".join(out[:count])


# Each text ends a line. None of them holds a space, so the screen can be compared without the padding of its rows.
CASES = [
    ("511", letters(511)),
    ("512", letters(512)),
    ("513", letters(513)),
    ("5000", letters(5000)),
    ("vietnamese", "Ti\u1ebfng-Vi\u1ec7t-c\u00f3-d\u1ea5u-\u0111\u01b0\u1eddng" * 60),
    # The pair is at units 511 and 512: it does not fit in the first piece.
    ("pair_across", letters(511) + PAIR + letters(100)),
    # The pair ends the first piece exactly.
    ("pair_fits", letters(510) + PAIR + letters(100)),
    ("pairs", (PAIR * 3 + "x") * 300),
]


def die(message):
    sys.stdout.buffer.write(("CONSOLE-WRITE FAIL " + message + "\n").encode("utf-8", "backslashreplace"))
    sys.exit(1)


def program():
    lines = ["use std.io.print", "use std.io.eprint", "", "pub fn main() -> i32 {"]
    for index, (_, text) in enumerate(CASES):
        # Standard error for every second case: it is the same code with another handle.
        write = "eprint" if index % 2 else "print"
        lines.append('    %s("%s\\n");' % (write, text))
    lines += ["    0", "}", ""]
    return "\n".join(lines)


class Coord(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short)]


def run_on_console(exe):
    """Exit code of `exe` and the text of the new console's screen."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.ReadConsoleOutputCharacterW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, Coord,
                                                     ctypes.POINTER(wintypes.DWORD)]
    kernel32.SetConsoleScreenBufferSize.argtypes = [wintypes.HANDLE, Coord]
    kernel32.FreeConsole()
    if not kernel32.AllocConsole():
        die("no console: error %d" % ctypes.get_last_error())
    try:
        # A console window of a terminal program settles its size a moment after it is made.
        time.sleep(1)
        # GENERIC_READ | GENERIC_WRITE, shared, OPEN_EXISTING
        screen = kernel32.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)
        if not kernel32.SetConsoleScreenBufferSize(screen, Coord(WIDTH, ROWS)):
            die("screen size: error %d" % ctypes.get_last_error())
        import msvcrt

        fd = msvcrt.open_osfhandle(screen, os.O_RDWR)
        code = subprocess.run([exe], stdout=fd, stderr=fd, timeout=120).returncode
        rows = []
        row = ctypes.create_unicode_buffer(2 * WIDTH + 1)
        got = wintypes.DWORD()
        for y in range(ROWS):
            if not kernel32.ReadConsoleOutputCharacterW(screen, row, WIDTH, Coord(0, y), ctypes.byref(got)):
                die("read screen: error %d" % ctypes.get_last_error())
            rows.append(row[: got.value])
        os.close(fd)
        return code, "".join(rows).replace(" ", "")
    finally:
        kernel32.FreeConsole()


def main():
    compiler, root, tmp = [os.path.abspath(a) for a in sys.argv[1:4]]
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="console_write_", dir=tmp)
    source = os.path.join(work, "console_write.ax")
    with open(source, "w", encoding="utf-8", newline="\n") as f:
        f.write(program())
    # The screen gives a surrogate pair back as one U+FFFD; a pair cut in two would give two.
    cases = [(name, text.replace(PAIR, "\ufffd")) for name, text in CASES]
    expected = "".join(text for _, text in cases)
    failures = []
    for opt in ("-O0", "-O1"):
        exe = os.path.join(work, "console_write%s.exe" % opt)
        built = subprocess.run([compiler, "build", source, opt, "-o", exe, "--std-root", os.path.join(root, "std")],
                               capture_output=True, timeout=600)
        if built.returncode != 0:
            die("%s: build exit %d: %s" % (opt, built.returncode, built.stderr.decode("utf-8", "replace")[-2000:]))
        code, screen = run_on_console(exe)
        if code != 0:
            failures.append("%s: exit %d (0x%x)" % (opt, code, code & 0xFFFFFFFF))
        if screen != expected:
            at = next((i for i, (a, b) in enumerate(zip(screen, expected)) if a != b), min(len(screen), len(expected)))
            done, case = 0, "after the last"
            for name, text in cases:
                done += len(text)
                if at < done:
                    case = name
                    break
            failures.append("%s: screen of %d characters for %d, first difference in case %s: %r for %r" % (
                opt, len(screen), len(expected), case, screen[at:at + 20], expected[at:at + 20]))
    if failures:
        die("; ".join(failures))
    print("CONSOLE-WRITE PASS")


if __name__ == "__main__":
    main()
