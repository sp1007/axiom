#!/usr/bin/env python3
"""T651m: driver of long_paths.ax.in (a path longer than the Windows provider's buffer is an error, not another file).

Usage (exec manifest): long_paths.py <compiler> <root> <tmp>

Runs the program with the MIR interpreter and natively at -O0 and -O1. All files are made inside a fresh directory of
the test below <tmp>; the long paths are `\\\\?\\` paths of real nested directories, because Win32 refuses other paths
above 259 units.

The provider converts to 1024 UTF-16 units and takes a path of at most 1022 of them (1023 when the last character is a
surrogate pair). Each case builds a path that fits exactly and a longer one whose cut form is the first.
"""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

PAIR = "\U0001F600"
# tag, name of the file at the limit (None: there is none), units of its path, the text that makes the path too long
ABOVE = [
    ("ascii", "victim_abc", 1022, "d"),
    ("vietnamese", "t\u1ec7p_d\u1eef_li\u1ec7u", 1022, "\u1ed9"),
    ("pair_at_cut", "victim_abc", 1022, PAIR),
    ("after_pair", "victim_" + PAIR, 1023, "x"),
    ("absent", None, 1022, "d"),
]
LIMIT = [
    ("limit_ascii", "victim_abc", 1022),
    ("limit_vietnamese", "t\u1ec7p_d\u1eef_li\u1ec7u", 1022),
    ("limit_pair", "victim_" + PAIR, 1023),
]
# Bytes that are no path: the provider must not open the file "n", nor any other.
RAW = [
    ("nul", b"n\0x"),
    ("overlong_nul", b"n\xc0\x80x"),
    ("overlong_slash", b"n\xc0\xafx"),
    ("nul_as_continuation", b"n\xc3\0"),
    ("truncated", b"n\xc3"),
    ("bad_continuation", b"n\xc3x"),
    ("surrogate", b"n\xed\xa0\x80"),
    ("above_unicode", b"n\xf4\x90\x80\x80"),
    ("bad_lead", b"n\xff"),
]

REFUSED = ["open", "create", "append", "write_string", "read_to_string", "fs.write", "fs.read", "async.open",
           "async.create", "async.open_append", "async.open_rw"]
# Operation and output after the tag, for a path that fits.
ACCEPTED = [
    "read_to_string Ok keep", "open Ok", "write_string Ok", "append Ok", "read_to_string Ok sync+a", "fs.write Ok",
    "fs.read Ok", "read_to_string Ok fsw", "create Ok", "read_to_string Ok ", "async.create Ok", "async.open_rw Ok",
    "async.open_append Ok", "async.open Ok", "read_to_string Ok +a",
]


def die(message):
    sys.stdout.buffer.write(("LONG-PATHS FAIL " + message + "\n").encode("utf-8", "backslashreplace"))
    sys.exit(1)


def units(text):
    return len(text.encode("utf-16-le")) // 2


def leaf_directory(top, name, total):
    """A chain of directory names below `top` so that the path of `name` in the last one has `total` units."""
    need = total - units(top) - 1 - units(name)
    parts = []
    while need > 150:
        parts.append("d" * 100)
        need -= 101
    if need < 2:
        die("the temporary directory is too long for %d units: %s" % (total, top))
    parts.append("d" * (need - 1))
    return "\\".join([top] + parts)


def literal(text):
    return '"%s"' % text.replace("\\", "\\\\")


class Sandbox:
    def __init__(self, top):
        self.top = top
        self.raw = os.path.join(top, "raw")
        self.cases = []
        self.files = {}  # tag -> (path of the one file or None, content at the end)
        self.expected = []

        for tag, name, total, extra in ABOVE:
            used = name if name is not None else "victim_abc"
            path = "%s\\%s" % (leaf_directory(os.path.join(top, tag), used, total), used)
            if units(path) != total:
                die("%s: path of %d units" % (tag, units(path)))
            self.files[tag] = (path if name is not None else None, path, b"keep")
            self.cases.append("    refused(%s, %s, r);" % (literal(tag), literal(path + extra)))
            self.expected += ["%s %s InvalidHandle" % (tag, op) for op in REFUSED]

        for tag, name, total in LIMIT:
            path = "%s\\%s" % (leaf_directory(os.path.join(top, tag), name, total), name)
            if units(path) != total:
                die("%s: path of %d units" % (tag, units(path)))
            self.files[tag] = (path, path, b"+a")
            self.cases.append("    accepted(%s, %s, r, mut_view(exec));" % (literal(tag), literal(path)))
            self.expected += ["%s %s" % (tag, line) for line in ACCEPTED]

        for tag, data in RAW:
            values = ", ".join("%du8" % b for b in data)
            self.cases.append("    let %s: [%d]u8 = [%s];" % (tag, len(data), values))
            self.cases.append("    raw(%s, unsafe { address_of(%s[0]) }, view(%s), r);" % (literal(tag), tag, tag))
            self.expected += ["%s host.open -4" % tag] * 3 + ["%s async.create_bytes InvalidHandle" % tag]

    def make(self):
        """The files as they are before a run."""
        remove_tree(self.top)
        for tag, (present, path, _) in self.files.items():
            os.makedirs(os.path.dirname(path))
            if present is not None:
                write(present, b"keep")
        os.makedirs(self.raw)
        write(os.path.join(self.raw, "n"), b"keep")

    def check(self, mode):
        """Every directory of a case holds the next one only, and the last one the one file with its content."""
        problems = []
        for tag, (present, path, content) in self.files.items():
            directory = os.path.join(self.top, tag)
            leaf = os.path.dirname(path)
            while directory != leaf:
                names = os.listdir(directory)
                if len(names) != 1:
                    problems.append("%s: stray files beside a directory: %s" % (tag, [n[:20] for n in names]))
                    break
                directory = os.path.join(directory, names[0])
            want = [] if present is None else [os.path.basename(present)]
            names = os.listdir(leaf)
            if sorted(names) != want:
                problems.append("%s: files %s, expected %s" % (tag, names, want))
            if present is not None and os.path.exists(present) and read(present) != content:
                problems.append("%s: content %r, expected %r" % (tag, read(present)[:40], content))
        names = os.listdir(self.raw)
        if names != ["n"]:
            problems.append("raw: files %s, expected ['n']" % names)
        if os.path.exists(os.path.join(self.raw, "n")) and read(os.path.join(self.raw, "n")) != b"keep":
            problems.append("raw: content %r" % read(os.path.join(self.raw, "n"))[:40])
        return ["%s %s" % (mode, p) for p in problems]


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write(path, data):
    with open(path, "wb") as f:
        f.write(data)


def remove_tree(path):
    if os.path.lexists(path):
        shutil.rmtree(path)


def run(command, cwd, timeout):
    return subprocess.run(command, cwd=cwd, capture_output=True, timeout=timeout)


def main():
    compiler, root, tmp = [os.path.abspath(a) for a in sys.argv[1:4]]
    std = ["--std-root", os.path.join(root, "std")]
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="long_paths_", dir=tmp)
    # "\\?\" makes Python and the program use paths above 259 units.
    sandbox = Sandbox("\\\\?\\" + os.path.join(work, "files"))
    with open(os.path.join(HERE, "long_paths.ax.in"), encoding="utf-8") as f:
        source = f.read().replace("//@CASES", "\n".join(sandbox.cases))
    program = os.path.join(work, "long_paths.ax")
    write(program, source.encode("utf-8"))
    expected = "".join(line + "\n" for line in sandbox.expected).encode("utf-8")

    failures = []
    for mode in ("interp", "-O0", "-O1"):
        if mode == "interp":
            command = [compiler, "run", "--interp", program] + std
        else:
            exe = os.path.join(work, "long_paths%s.exe" % mode)
            built = run([compiler, "build", program, mode, "-o", exe] + std, work, 600)
            if built.returncode != 0:
                die("%s: build exit %d: %s" % (mode, built.returncode, built.stderr.decode("utf-8", "replace")[-2000:]))
            command = [exe]
        sandbox.make()
        result = run(command, sandbox.raw, 600)
        output = result.stdout.replace(b"\r\n", b"\n")
        if result.returncode != 0:
            failures.append("%s exit %d: %r" % (mode, result.returncode, result.stderr[-600:]))
        if output != expected:
            got = output.decode("utf-8", "replace").split("\n")
            want = expected.decode("utf-8").split("\n")
            differ = [(i, g, w) for i, (g, w) in enumerate(zip(got, want)) if g != w]
            failures.append("%s stdout: %d lines for %d, %d differ, first %r" % (mode, len(got), len(want),
                                                                                 len(differ), differ[:6]))
        failures += sandbox.check(mode)

    remove_tree("\\\\?\\" + work)
    if failures:
        die("; ".join(failures))
    print("LONG-PATHS PASS")


if __name__ == "__main__":
    main()
