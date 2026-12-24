#!/usr/bin/env python3
"""T651e: driver of paths.ax.in (`std.path` and `std.fs` on both systems).

Usage (exec manifest): paths.py <compiler> <root> <tmp> windows|linux

windows: the MIR interpreter, -O0 and -O1.
linux:   COFF objects at -O0 and -O1 with the `std.sys.linux` providers, linked and run in WSL (or here on Linux) as
         tests/run/linux_sys does.

The program only creates and removes the directory `t651e` below a fresh working directory.
"""

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LINUX_SYS = os.path.join(HERE, "..", "..", "run", "linux_sys")

LINUX_USES = """use std.sys.linux.io.__ax_host_open
use std.sys.linux.io.__ax_host_read
use std.sys.linux.io.__ax_host_write
use std.sys.linux.io.__ax_host_close
use std.sys.linux.io.__ax_host_file_size
use std.sys.linux.fs.__ax_host_remove
use std.sys.linux.heap.__ax_host_heap_alloc
use std.sys.linux.heap.__ax_host_heap_realloc
use std.sys.linux.heap.__ax_host_heap_free
"""

# join x6, normalize, parent x5, file_name x3, extension, is_absolute x4, separator, then the tree.
EXPECTED = {
    "windows": [
        "[a\\b]", "[a/b]", "[a\\b]", "[/b]", "[\\b]", "[C:\\b]", "[a\\b\\c\\]",
        "[a/b]", "[a]", "[/]", "[C:\\]", "none",
        "[c.txt]", "none", "[Ti\u1ebfng Vi\u1ec7t]", "none",
        "yes", "yes", "yes", "yes", "no",
        "made", "not written", "written", "t651e/inner\\plain.txt yes", "removed",
    ],
    "linux": [
        "[a/b]", "[a/b]", "[a\\/b]", "[/b]", "[a/\\b]", "[a/C:\\b]", "[a/b\\\\c/]",
        "[a]", "none", "[/]", "none", "none",
        "[b\\c.txt]", "[C:]", "[Ti\u1ebfng Vi\u1ec7t\\]", "[d\\e]",
        "yes", "no", "no", "no", "yes",
        "made", "written", "written", "t651e/inner/plain.txt yes", "t651e/inner/x\\y.txt yes", "removed",
    ],
}


def die(message):
    print("PATHS FAIL " + message)
    sys.exit(1)


def compile_program(compiler, args, cwd):
    r = subprocess.run([compiler] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    if r.returncode != 0:
        die("compile %s: exit %s\n%s" % (args, r.returncode, r.stdout.decode("utf-8", "replace")))


def check(command, cwd, system, label):
    r = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    got = r.stdout.decode("utf-8", "replace").split("\n")[:-1]
    want = EXPECTED[system]
    if r.returncode != 0 or got != want:
        first = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
        die("%s: exit %s, stderr %r; line %d: got %r, expected %r\n%s" %
            (label, r.returncode, r.stderr[-600:], first, got[first:first + 3], want[first:first + 3], "\n".join(got)))


def windows(compiler, root, tmp):
    std = ["--std-root", os.path.join(root, "std")]
    source = os.path.join(tmp, "paths.ax")
    shutil.copyfile(os.path.join(HERE, "paths.ax.in"), source)
    for mode in ("interp", "-O0", "-O1"):
        work = os.path.join(tmp, "run" + mode)
        os.mkdir(work)
        if mode == "interp":
            check([compiler, "run", "--interp", source] + std, work, "windows", mode)
        else:
            exe = os.path.join(tmp, "paths%s.exe" % mode)
            compile_program(compiler, ["build", source, mode, "-o", exe] + std, tmp)
            check([exe], work, "windows", mode)


def wsl_path(path):
    r = subprocess.run(["wsl.exe", "--exec", "wslpath", "-a", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        die("WSL cannot run programs here: " +
            (r.stdout + r.stderr).replace(b"\x00", b"").decode("utf-8", "replace").strip())
    return r.stdout.decode("utf-8").rstrip("\n")


def linux(compiler, root, tmp):
    source = os.path.join(tmp, "paths_linux.ax")
    with open(os.path.join(HERE, "paths.ax.in"), encoding="utf-8") as f:
        program = f.read()
    with open(source, "w", encoding="utf-8", newline="\n") as f:
        f.write(LINUX_USES + program)
    objects = []
    for opt in ("-O0", "-O1"):
        obj = os.path.join(tmp, "paths%s.obj" % opt)
        compile_program(compiler, ["build", source, "--emit=obj", opt, "-o", obj,
                                   "--std-root", os.path.join(root, "std")], tmp)
        objects.append(obj)
    if sys.platform == "win32":
        command = ["wsl.exe", "--exec", "python3", wsl_path(os.path.abspath(__file__)), "--linux-side"]
        command += [wsl_path(o) for o in objects]
    else:
        command = [sys.executable, os.path.abspath(__file__), "--linux-side"] + objects
    r = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    sys.stdout.write(r.stdout.replace(b"\x00", b"").decode("utf-8", "replace"))
    sys.exit(r.returncode)


def linux_side(objects):
    sys.path.insert(0, os.path.abspath(LINUX_SYS))
    import linux_side as recipe
    for obj in objects:
        work = tempfile.mkdtemp(prefix="axiom_t651e_")
        try:
            local = os.path.join(work, "input.obj")
            shutil.copyfile(obj, local)
            exe = recipe.build(os.path.abspath(LINUX_SYS), work, local)
            run = os.path.join(work, "run")
            os.mkdir(run)
            check([exe], run, "linux", os.path.basename(obj))
        finally:
            shutil.rmtree(work)
    print("PATHS linux-side PASS")


def main():
    # Failure texts hold Vietnamese: print them as UTF-8 also on a cp1252 console or pipe.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1] == "--linux-side":
        linux_side(sys.argv[2:])
        return
    compiler, root, tmp, system = sys.argv[1:5]
    if system == "windows":
        windows(compiler, root, tmp)
        print("PATHS windows PASS")
    else:
        linux(compiler, root, tmp)


if __name__ == "__main__":
    main()
