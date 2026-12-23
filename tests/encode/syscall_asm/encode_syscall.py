#!/usr/bin/env python3
"""T651: the bytes `unsafe asm("syscall")` produces are the ones GNU `as` produces (AXS-ELFS-040).

Usage (exec manifest): encode_syscall.py <compiler> <root> <tmp>

An unknown mnemonic produces no bytes and no error, so each template is bracketed by int3 markers and the whole
bracket is compared, at -O0 and -O1.
"""

import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def die(message):
    print("ENCODE-SYSCALL FAIL " + message)
    sys.exit(1)


def run(command, cwd):
    r = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    if r.returncode != 0:
        die("%s: exit %s\n%s" % (command[0], r.returncode, r.stdout.decode("utf-8", "replace")))


def text_bytes(obj, tmp):
    out = obj + ".text"
    run(["objcopy", "-O", "binary", "--only-section=.text", obj, out], tmp)
    with open(out, "rb") as f:
        return f.read()


def assembled(line, tmp, name):
    source = os.path.join(tmp, name + ".s")
    with open(source, "w", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    obj = os.path.join(tmp, name + ".o")
    run(["as", "--64", "-o", obj, source], tmp)
    code = text_bytes(obj, tmp)
    # `as` pads the section; the last int3 ends the wanted bytes.
    return code[:code.rfind(b"\xcc") + 1]


def main():
    compiler, root, tmp = sys.argv[1:4]
    expected = [assembled("int3; syscall; int3", tmp, "alone"),
                assembled("int3; syscall; syscall; int3", tmp, "twice")]
    if expected[0] != b"\xcc\x0f\x05\xcc":
        die("GNU as gives %s for syscall" % expected[0].hex(" "))
    source = os.path.join(tmp, "syscall.ax")
    shutil.copyfile(os.path.join(HERE, "syscall.ax.in"), source)
    for opt in ("-O0", "-O1"):
        obj = os.path.join(tmp, "syscall" + opt + ".obj")
        run([compiler, "build", source, "--emit=obj", opt, "--std-root", os.path.join(root, "std"), "-o", obj], tmp)
        code = text_bytes(obj, tmp)
        for want in expected:
            if code.count(want) != 1:
                die("%s: %s occurs %d times in .text" % (opt, want.hex(" "), code.count(want)))
    print("ENCODE-SYSCALL PASS 4")


if __name__ == "__main__":
    main()
