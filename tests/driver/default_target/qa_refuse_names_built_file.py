#!/usr/bin/env python3
"""QA (T651f): the refusal of `run` for a foreign target names the file that was really written (AXS-ELFS-059).

Usage: qa_refuse_names_built_file.py <compiler> <root> <tmp>

A package whose `[package] name` differs from its directory gets its default output name from the manifest, so the
message must use that name and not the stem of the directory given on the command line.
"""

import os
import re
import shutil
import subprocess
import sys

WINDOWS = os.name == "nt"
OTHER = "x86_64-linux" if WINDOWS else "x86_64-windows"
MAGIC = b"\x7fELF" if WINDOWS else b"MZ"
SUFFIX = "" if WINDOWS else ".exe"


def die(message):
    sys.stdout.buffer.write(("QA-REFUSE FAIL " + message + "\n").encode("utf-8", "replace"))
    sys.exit(1)


def main():
    compiler = os.path.abspath(sys.argv[1])
    root = os.path.abspath(sys.argv[2])
    base = os.path.join(os.path.abspath(sys.argv[3]), "qa_refuse")
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(os.path.join(base, "pkgdir", "src"))
    std = "--std-root=" + os.path.join(root, "std")

    def write(name, text):
        with open(os.path.join(base, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    write("pkgdir/src/shapes.ax", "module shapes\n\npub fn area(w: i32, h: i32) -> i32 {\n    w * h\n}\n")
    write("pkgdir/src/main.ax", "module main\n\nuse shapes.area\n\nfn main() -> i32 {\n    area(6, 7)\n}\n")
    write("pkgdir/axiom.toml", '[package]\nname = "otherName"\n')

    r = subprocess.run([compiler, "run", std, "--target", OTHER, "pkgdir"], cwd=base, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=600)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    if r.returncode != 2 or "AX_TARGET_UNSUPPORTED_OP" not in text:
        die("exit %s, %r" % (r.returncode, text[-2000:]))
    named = re.search(r"it is built: `([^`]*)`", text)
    if not named:
        die("no file named: %r" % text[-2000:])
    path = os.path.join(base, named.group(1))
    if not os.path.isfile(path):
        die("the message names `%s`, which is not a built file (the output is `otherName%s`)" % (named.group(1), SUFFIX))
    with open(path, "rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            die("`%s` is not a %s image" % (named.group(1), OTHER))
    print("QA-REFUSE PASS")


main()
