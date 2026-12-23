#!/usr/bin/env python3
"""T651: run a `std.sys.linux` provider program on Linux.

Usage (exec manifest): linux_sys.py <compiler> <root> <tmp> <program>

Compiles <program>.ax.in with `--emit=obj` at -O0 and -O1, then hands the objects to linux_side.py, which runs on this
machine when it is Linux and in the default WSL distribution when it is Windows.
"""

import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def die(message):
    print("LINUX-SYS FAIL " + message)
    sys.exit(1)


def wsl_path(path):
    r = subprocess.run(["wsl.exe", "--exec", "wslpath", "-a", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        die("WSL cannot run programs here (no usable distribution?): " +
            (r.stdout + r.stderr).replace(b"\x00", b"").decode("utf-8", "replace").strip())
    return r.stdout.decode("utf-8").rstrip("\n")


def main():
    compiler, root, tmp, program = sys.argv[1:5]
    source = os.path.join(tmp, program + ".ax")
    shutil.copyfile(os.path.join(HERE, program + ".ax.in"), source)
    objects = []
    for opt in ("-O0", "-O1"):
        obj = os.path.join(tmp, program + opt + ".obj")
        r = subprocess.run([compiler, "build", source, "--emit=obj", opt, "--std-root", os.path.join(root, "std"),
                            "-o", obj], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=tmp, timeout=300)
        if r.returncode != 0 or not os.path.exists(obj):
            die("compile %s %s: exit %s\n%s" % (program, opt, r.returncode, r.stdout.decode("utf-8", "replace")))
        objects.append(obj)

    if sys.platform == "win32":
        command = ["wsl.exe", "--exec", "python3", wsl_path(os.path.join(HERE, "linux_side.py")),
                   wsl_path(HERE), program] + [wsl_path(o) for o in objects]
    else:
        command = [sys.executable, os.path.join(HERE, "linux_side.py"), HERE, program] + objects
    r = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    sys.stdout.write(r.stdout.replace(b"\x00", b"").decode("utf-8", "replace"))
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
