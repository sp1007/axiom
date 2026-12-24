#!/usr/bin/env python3
"""What `--target x86_64-linux` refuses (T651b, SPEC-80 AXS-ELFS-058 and AXS-ELFS-059).

Usage: linux_target.py <compiler> <root> <tmp>

Every case runs the compiler under test on a small program and checks the exit code, the diagnostic code, the place it
names and that no output file is written. It needs no Linux.
"""

import os
import shutil
import subprocess
import sys

UNSUPPORTED = b"AX_TARGET_UNSUPPORTED_OP"
LINUX = ["--target", "x86_64-linux"]

PLAIN = """fn main() -> i32 {
    0
}
"""

# name -> (source, extra arguments, text the diagnostics must contain, 1-based line of the reported place or 0)
REFUSED = {
    "thread_local_static": ("""@thread_local
static mut COUNTER: u32 = 0u32

fn main() -> i32 {
    0
}
""", [], "thread_local", 1),
    "thread_intrinsic": ("""use std.core.host.thread_yield

fn main() -> i32 {
    thread_yield()
    0
}
""", [], "std.thread", 4),
    "thread_through_std": ("""use std.thread.yield_now

fn main() -> i32 {
    yield_now()
    0
}
""", [], "std.thread", 4),
    "fiber_intrinsic": ("""use std.core.host.fiber_destroy

fn main() -> i32 {
    let _r = fiber_destroy(0i64)
    0
}
""", [], "fiber", 4),
    "aio_intrinsic": ("""use std.core.host.aio_create

fn main() -> i32 {
    let _r = aio_create()
    0
}
""", [], "aio_", 4),
    "link_declaration": ("""@link("kernel32")
extern "system" {
    fn GetTickCount() -> u32
}

fn main() -> i32 {
    0
}
""", [], "@link", 0),
    "foreign_function": ("""extern "C" {
    fn puts(s: *const u8) -> i32
}

fn main() -> i32 {
    let p = 0 as *const u8
    let _r = unsafe { puts(p) }
    0
}
""", [], "foreign functions", 7),
    "hosted_at": ("""@at(0x4000_1000)
unsafe static REG: u32

fn main() -> i32 {
    let v = unsafe { REG }
    v as i32
}
""", [], "@at", 1),
    "at_binding": ("""fn main() -> i32 {
    unsafe {
        @at(0x20000000) let mut header: u32 = 55u32
        header = header + 1u32
    }
    0
}
""", [], "@at", 3),
    "thread_in_static_table": ("""@intrinsic fn thread_yield() {}

static T: [2]fn() = [thread_yield, thread_yield]

fn main() -> i32 {
    T[0]()
    0
}
""", [], "std.thread", 3),
    "thread_std_in_static_table": ("""use std.thread.yield_now

static T: [2]fn() = [yield_now, yield_now]

fn main() -> i32 {
    T[0]()
    0
}
""", [], "std.thread", 3),
    "thread_in_repeat": ("""use std.thread.yield_now

fn main() -> i32 {
    let t = [yield_now; 3]
    t[0]()
    0
}
""", [], "std.thread", 0),
    "foreign_in_static_table": ("""extern "C" {
    fn puts(s: *const u8) -> i32
}

static T: [1]unsafe extern "C" fn(*const u8) -> i32 = [puts]

fn main() -> i32 {
    let _t = T
    0
}
""", [], "foreign functions", 5),
    "stack_protector": (PLAIN, ["--stack-protector", "strong"], "--stack-protector", 0),
    "hardened": (PLAIN, ["--hardened"], "--stack-protector=none", 0),
    "missing_upper_case_input": (PLAIN, ["absent.SO"], "absent.SO", 0),
    "versioned_library": (PLAIN, ["libabsent.so.6"], "libabsent.so.6", 0),
    "object_input": (PLAIN, ["extra.obj"], "foreign object", 0),
    "library_name": (PLAIN, ["-l", "user32"], "-l", 0),
    "panic_unwind": (PLAIN, ["--panic", "unwind"], "--panic unwind", 0),
    "kind_object": (PLAIN, ["--kind", "obj"], "artifact kinds", 0),
    "kind_library": (PLAIN, ["--kind", "lib"], "artifact kinds", 0),
    "kind_dll": (PLAIN, ["--kind", "dll"], "artifact kinds", 0),
}

ACCEPTED = {
    # An unused import of a module that Linux does not have is not an error.
    "unused_thread_import": """use std.thread.yield_now

fn main() -> i32 {
    0
}
""",
}


def die(message):
    sys.stdout.buffer.write(("LINUX-TARGET FAIL " + message + "\n").encode("utf-8", "replace"))
    sys.exit(1)


def main():
    compiler = os.path.abspath(sys.argv[1])
    root = os.path.abspath(sys.argv[2])
    base = os.path.join(os.path.abspath(sys.argv[3]), "linux_target")
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    std = "--std-root=" + os.path.join(root, "std")

    def source(name, text):
        d = os.path.join(base, name)
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, name + ".ax")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        with open(os.path.join(d, "extra.obj"), "wb") as f:
            f.write(b"\x64\x86" + bytes(18))
        return d, name + ".ax"

    def compile_(args, cwd):
        r = subprocess.run([compiler] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
        return r.returncode, r.stdout + r.stderr

    cases = 0
    for name, (text, extra, needle, line) in sorted(REFUSED.items()):
        d, src = source(name, text)
        code, out = compile_(["build", std] + LINUX + [src] + extra + ["-o", "out"], d)
        place = ("%s:%d:" % (src, line)).encode() if line else b""
        if code != 1 or UNSUPPORTED not in out or needle.encode() not in out or place not in out:
            die("%s: exit %s, output %r" % (name, code, out[-2000:]))
        if os.path.exists(os.path.join(d, "out")) or os.path.exists(os.path.join(d, "out.exe")):
            die("%s: an output file was written" % name)
        cases += 1

    for name, text in sorted(ACCEPTED.items()):
        d, src = source(name, text)
        code, out = compile_(["build", std] + LINUX + [src, "-o", "out"], d)
        if code != 0 or not os.path.isfile(os.path.join(d, "out")):
            die("%s: exit %s, output %r" % (name, code, out[-2000:]))
        cases += 1

    d, src = source("commands", PLAIN)
    code, out = compile_(["run", std] + LINUX + [src], d)
    if code != 2 or UNSUPPORTED not in out or b"build --target x86_64-linux" not in out:
        die("run: exit %s, output %r" % (code, out[-2000:]))
    code, out = compile_(["inspect", std, "--emit=obj"] + LINUX + [src], d)
    if code != 1 or UNSUPPORTED not in out:
        die("inspect --emit=obj: exit %s, output %r" % (code, out[-2000:]))
    code, out = compile_(["build", std] + LINUX + ["--emit=obj", src, "-o", "out.o"], d)
    if code != 1 or UNSUPPORTED not in out or os.path.exists(os.path.join(d, "out.o")):
        die("build --emit=obj: exit %s, output %r" % (code, out[-2000:]))
    cases += 3

    # AXS-ELFS-059: an unknown target lists the short names.
    code, out = compile_(["build", std, "--target", "aarch64-linux", src, "-o", "out"], d)
    want = b"unknown target 'aarch64-linux' (supported: x86_64-windows, x86_64-linux) [AX_DRIVER_UNKNOWN_TARGET]"
    if code != 2 or want not in out:
        die("unknown target: exit %s, output %r" % (code, out))
    # Every name of the list is accepted; the two Linux aliases give the same file as the short name.
    images = []
    for target in ("x86_64-linux", "x86_64-unknown-linux-gnu", "x86_64-unknown-linux-musl"):
        code, out = compile_(["build", std, "--target", target, src, "-o", target], d)
        if code != 0:
            die("target %s: exit %s, output %r" % (target, code, out[-2000:]))
        with open(os.path.join(d, target), "rb") as f:
            images.append(f.read())
    if images[0][:4] != b"\x7fELF" or images[1] != images[0] or images[2] != images[0]:
        die("the Linux target names do not give the same ELF file")
    for target in ("x86_64-windows", "x86_64-pc-windows-msvc"):
        code, out = compile_(["build", std, "--target", target, src, "-o", target + ".exe"], d)
        with open(os.path.join(d, target + ".exe"), "rb") as f:
            if code != 0 or f.read(2) != b"MZ":
                die("target %s: exit %s, output %r" % (target, code, out[-2000:]))
    # AXS-ELFS-035: the default name of a Linux executable has no extension.
    code, out = compile_(["build", std] + LINUX + [src, "--kind", "exe"], d)
    if code != 0 or not os.path.isfile(os.path.join(d, "commands")):
        die("default name: exit %s, output %r" % (code, out[-2000:]))
    cases += 5

    # The target name of the JSON report.
    for target, name in (("x86_64-linux", "x86_64-linux"), ("x86_64-windows", "x86_64-windows")):
        code, out = compile_(["build", std, "--target", target, "--time-passes", "--json", src, "-o", "json-" + name], d)
        if code != 0 or ('"target":"%s"' % name).encode() not in out:
            die("json %s: exit %s, output %r" % (target, code, out[-2000:]))
        cases += 1

    print("LINUX-TARGET PASS %d cases" % cases)


if __name__ == "__main__":
    main()
