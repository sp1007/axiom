#!/usr/bin/env python3
"""The default target is the host, and `run` refuses a target that the host cannot run (T651f, AXS-ELFS-059).

Usage: default_target.py <compiler> <root> <tmp>

The same cases on Windows and Linux: "host" is the system this script runs on, "other" the other one. It also checks
that `--mem-report` reports the OS counters, which come from `host.process_memory`, and that `--low-memory`, which
starts one child per module with `host.process_run_self`, gives a program that runs.
"""

import os
import re
import shutil
import stat
import subprocess
import sys

WINDOWS = os.name == "nt"
HOST = "x86_64-windows" if WINDOWS else "x86_64-linux"
OTHER = "x86_64-linux" if WINDOWS else "x86_64-windows"
MAGIC = {"x86_64-windows": b"MZ", "x86_64-linux": b"\x7fELF"}
SUFFIX = {"x86_64-windows": ".exe", "x86_64-linux": ""}
GREETING = "Xin chào thế giới".encode("utf-8")

HELLO = """use std.io.println

fn main() -> i32 {
    println("Xin chào thế giới")
    7
}
"""

SHAPES = """module shapes

pub fn area(w: i32, h: i32) -> i32 {
    w * h
}
"""

MAIN = """module main

use shapes.area

fn main() -> i32 {
    area(6, 7)
}
"""


def die(message):
    sys.stdout.buffer.write(("DEFAULT-TARGET FAIL " + message + "\n").encode("utf-8", "replace"))
    sys.exit(1)


def main():
    compiler = os.path.abspath(sys.argv[1])
    root = os.path.abspath(sys.argv[2])
    base = os.path.join(os.path.abspath(sys.argv[3]), "default_target")
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    std = "--std-root=" + os.path.join(root, "std")

    def write(name, text):
        with open(os.path.join(base, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def call(args):
        r = subprocess.run(args, cwd=base, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
        return r.returncode, r.stdout, r.stderr

    def compile_(args):
        return call([compiler] + args)

    def magic(name):
        with open(os.path.join(base, name), "rb") as f:
            return f.read(len(MAGIC["x86_64-linux"]))

    def check_image(name, target):
        if not magic(name).startswith(MAGIC[target]):
            die("%s is not a %s file: %r" % (name, target, magic(name)))

    write("hello.ax", HELLO)
    cases = 0

    # No --target: the file is one of the host, and it runs as it is (on Linux the compiler makes it executable).
    name = "plain" + SUFFIX[HOST]
    code, out, err = compile_(["build", std, "hello.ax", "-o", name])
    if code != 0:
        die("build without --target: exit %s, %r" % (code, (out + err)[-2000:]))
    check_image(name, HOST)
    if not WINDOWS and stat.S_IMODE(os.stat(os.path.join(base, name)).st_mode) & 0o111 == 0:
        die("the built file has no execute permission")
    code, out, err = call([os.path.join(base, name)])
    if code != 7 or out.strip() != GREETING:
        die("the built program: exit %s, %r" % (code, out))
    cases += 1

    for target in (HOST, OTHER):
        name = "named_" + target + SUFFIX[target]
        code, out, err = compile_(["build", std, "--target", target, "hello.ax", "-o", name])
        if code != 0:
            die("build --target %s: exit %s, %r" % (target, code, (out + err)[-2000:]))
        check_image(name, target)
        cases += 1

    for extra in ([], ["--target", HOST]):
        code, out, err = compile_(["run", std] + extra + ["hello.ax"])
        if code != 7 or out.strip() != GREETING:
            die("run %s: exit %s, %r %r" % (extra, code, out, err))
        cases += 1

    # A target that this host cannot run: the file is built, named and not started.
    built = "hello" + SUFFIX[OTHER]
    code, out, err = compile_(["run", std, "--target", OTHER, "hello.ax"])
    text = out + err
    if code != 2 or b"AX_TARGET_UNSUPPORTED_OP" not in text or ("`%s`" % built).encode() not in text:
        die("run --target %s: exit %s, %r" % (OTHER, code, text[-2000:]))
    if GREETING in text:
        die("run --target %s started the program" % OTHER)
    check_image(built, OTHER)
    cases += 1

    write("broken.ax", "fn main() -> i32 {\n    missing()\n}\n")
    code, out, err = compile_(["run", std, "--target", OTHER, "broken.ax"])
    if code != 1 or b"missing" not in out + err or b"it is built" in out + err:
        die("run of a broken program: exit %s, %r" % (code, (out + err)[-2000:]))
    if os.path.exists(os.path.join(base, "broken" + SUFFIX[OTHER])):
        die("run of a broken program wrote a file")
    cases += 1

    # aarch64-linux is a registered target (T682), but native code generation
    # for it does not exist yet, so `run` refuses loudly instead of emitting
    # x86-64 code or starting the program.
    code, out, err = compile_(["run", std, "--target", "aarch64-linux", "hello.ax"])
    if code != 2 or b"AX_TARGET_UNSUPPORTED_OP" not in out + err or GREETING in out + err:
        die("run --target aarch64-linux: exit %s, %r" % (code, (out + err)[-2000:]))
    cases += 1

    # T682z guard (CI red at T682): the same refusal for `build`, and an
    # unregistered target lists every registered short name. This runs on
    # both hosts, so a stale target list fails locally instead of only in
    # the Windows hosted subset (tests/ui/linux_target is windows-only).
    code, out, err = compile_(["build", std, "--target", "aarch64-linux", "hello.ax", "-o", "aarch64-out"])
    if code != 2 or b"AX_TARGET_UNSUPPORTED_OP" not in out + err:
        die("build --target aarch64-linux: exit %s, %r" % (code, (out + err)[-2000:]))
    if os.path.exists(os.path.join(base, "aarch64-out")) or os.path.exists(os.path.join(base, "aarch64-out.exe")):
        die("build --target aarch64-linux wrote a file")
    cases += 1
    code, out, err = compile_(["build", std, "--target", "sparc64-unknown-linux-gnu", "hello.ax", "-o", "sparc-out"])
    want = (b"unknown target 'sparc64-unknown-linux-gnu' (supported: x86_64-windows, x86_64-linux, "
            b"aarch64-linux, aarch64-macos, aarch64-android, aarch64-windows, wasm32, riscv64-linux) "
            b"[AX_DRIVER_UNKNOWN_TARGET]")
    if code != 2 or want not in out + err:
        die("build --target sparc64-unknown-linux-gnu: exit %s, %r" % (code, (out + err)[-2000:]))
    cases += 1

    # The OS counters of --mem-report.
    code, out, err = compile_(["build", std, "--mem-report", "hello.ax", "-o", "mem" + SUFFIX[HOST]])
    total = re.search(rb"^mem: total .*ws_peak=(\d+\.\d) commit_peak=(\d+\.\d) peak_rss=(\d+\.\d)", out + err, re.M)
    if code != 0 or not total:
        die("--mem-report: exit %s, %r" % (code, (out + err)[-2000:]))
    if float(total.group(1)) <= 0.0 or float(total.group(2)) <= 0.0:
        die("--mem-report: the OS counters are zero: %r" % total.group(0))
    cases += 1

    # One child per module. Linux output is a single object, so the children are for the Windows target.
    os.makedirs(os.path.join(base, "multi", "src"))
    write("multi/src/shapes.ax", SHAPES)
    write("multi/src/main.ax", MAIN)
    write("multi/axiom.toml", '[package]\nname = "multi"\n')
    images = []
    for name, extra in (("whole.exe", []), ("low.exe", ["--low-memory"])):
        code, out, err = compile_(["build", std, "--target", "x86_64-windows"] + extra + ["multi", "-o", name])
        if code != 0:
            die("build %s: exit %s, %r" % (extra, code, (out + err)[-2000:]))
        check_image(name, "x86_64-windows")
        if WINDOWS:
            code, out, err = call([os.path.join(base, name)])
            if code != 42:
                die("%s: exit %s" % (name, code))
        images.append(name)
        cases += 1

    # No -o and a default name that is the package directory itself (no extension on Linux): the file goes into it.
    code, out, err = compile_(["build", std, "--target", "x86_64-linux", "multi"])
    if code != 0:
        die("build of a package without -o: exit %s, %r" % (code, (out + err)[-2000:]))
    check_image(os.path.join("multi", "multi"), "x86_64-linux")
    cases += 1

    print("DEFAULT-TARGET PASS %d cases (host %s)" % (cases, HOST))


main()
