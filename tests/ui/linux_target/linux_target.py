#!/usr/bin/env python3
"""What `--target x86_64-linux` refuses and accepts (T651b/T659, SPEC-80 AXS-ELFS-058 and AXS-ELFS-059).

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
# Note: threads/TLS supported as of T651j; fiber_* and hosted @at supported as of T651k.
REFUSED = {
    "aio_intrinsic": ("""use std.core.host.aio_create

fn main() -> i32 {
    let _r = aio_create()
    0
}
""", [], "aio_", 4),
    "stack_protector": (PLAIN, ["--stack-protector", "strong"], "--stack-protector", 0),
    "hardened": (PLAIN, ["--hardened"], "--stack-protector=none", 0),
    "missing_upper_case_input": (PLAIN, ["absent.SO"], "absent.SO", 0),
    "versioned_library": (PLAIN, ["libabsent.so.6"], "libabsent.so.6", 0),
    "object_input": (PLAIN, ["extra.obj"], "shared-library or Windows object", 0),
    "panic_unwind": (PLAIN, ["--panic", "unwind"], "--panic unwind", 0),
}

# T659: `--kind dll` is a shared object (ET_DYN) and `@link` declarations are
# accepted (dynamic mode records DT_NEEDED; an unused declaration needs none).
ACCEPTED_EXTRA = {
    "kind_dll": (PLAIN, ["--kind", "dll"]),
    "link_declaration": ("""@link("kernel32")
extern "system" {
    fn GetTickCount() -> u32
}

fn main() -> i32 {
    0
}
""", []),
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

    for name, (text, extra) in sorted(ACCEPTED_EXTRA.items()):
        d, src = source(name, text)
        code, out = compile_(["build", std] + LINUX + [src] + extra + ["-o", "out"], d)
        if code != 0 or not os.path.isfile(os.path.join(d, "out")):
            die("%s: exit %s, output %r" % (name, code, out[-2000:]))
        with open(os.path.join(d, "out"), "rb") as f:
            head = f.read(18)
        if not head.startswith(b"\x7fELF"):
            die("%s: output is not ELF: %r" % (name, head))
        if name == "kind_dll" and head[16:18] != b"\x03\x00":
            die("kind_dll: output is not ET_DYN: %r" % (head,))
        cases += 1

    d, src = source("commands", PLAIN)
    code, out = compile_(["run", std] + LINUX + [src], d)
    if code != 2 or UNSUPPORTED not in out or b"build --target x86_64-linux" not in out:
        die("run: exit %s, output %r" % (code, out[-2000:]))
    # T066: inspect --emit=obj and build --emit=obj now emit ELF64 relocatable objects.
    code, out = compile_(["inspect", std, "--emit=obj"] + LINUX + [src], d)
    if code != 0 or not out.startswith(b"\x7fELF"):
        die("inspect --emit=obj: exit %s, output %r" % (code, out[:64]))
    code, out = compile_(["build", std] + LINUX + ["--emit=obj", src, "-o", "out.o"], d)
    if code != 0 or not os.path.isfile(os.path.join(d, "out.o")):
        die("build --emit=obj: exit %s, output %r" % (code, out[-2000:]))
    with open(os.path.join(d, "out.o"), "rb") as f:
        if f.read(4) != b"\x7fELF":
            die("build --emit=obj: output is not ELF64")
    cases += 3

    # T682: aarch64-linux is a registered target, but native code generation
    # for it does not exist yet, so `build` refuses loudly (exit 2) instead
    # of emitting x86-64 code, and writes no output file.
    code, out = compile_(["build", std, "--target", "aarch64-linux", src, "-o", "out"], d)
    want = b"native code generation is not available for target 'aarch64-linux' yet"
    if code != 2 or want not in out or UNSUPPORTED not in out:
        die("aarch64-linux build: exit %s, output %r" % (code, out))
    if os.path.exists(os.path.join(d, "out")) or os.path.exists(os.path.join(d, "out.exe")):
        die("aarch64-linux build: an output file was written")
    cases += 1
    # AXS-ELFS-059: an unknown target lists the registered short names.
    code, out = compile_(["build", std, "--target", "sparc64-unknown-linux-gnu", src, "-o", "out"], d)
    want = (b"unknown target 'sparc64-unknown-linux-gnu' (supported: x86_64-windows, x86_64-linux, "
            b"aarch64-linux, aarch64-macos, aarch64-android, aarch64-windows, wasm32, riscv64-linux) "
            b"[AX_DRIVER_UNKNOWN_TARGET]")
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

    # T659b: a static link of an @link import names the function and the
    # library the user wrote, never the internal m$sqrt, and says what to
    # write instead; a missing system library says where a cross build
    # puts libc.so.
    d, src = source("link_static", """@link("m")
extern "C" {
    fn sqrt(x: f64) -> f64
}

fn main() -> i32 {
    if sqrt(16.0) == 4.0 { 0 } else { 1 }
}
""")
    code, out = compile_(["build", std] + LINUX + [src, "-o", "out"], d)
    want = (b"error[AX_LINK_UNDEFINED_SYMBOL]: `sqrt` from library `m` (@link(\"m\")) "
            b"cannot be linked statically; build with `--pie -lm` to link it dynamically")
    if code != 1 or want not in out or b"m$sqrt" in out:
        die("link_static: exit %s, output %r" % (code, out[-2000:]))
    if os.path.exists(os.path.join(d, "out")):
        die("link_static: an output file was written")
    cases += 1

    d, src = source("link_missing_libc", PLAIN)
    empty = os.path.join(d, "empty")
    os.makedirs(empty, exist_ok=True)
    code, out = compile_(["build", std] + LINUX + [src, "--pie", "-L", empty, "-lc", "-o", "out"], d)
    # On a Linux host libc is found in the system directories and the
    # build succeeds; the exact text is checked where it is not found.
    if code != 0:
        want = (b"library not found for `-lc`: no libc.so or libc.a in the -L directories "
                b"or system library directories; for a cross build, put `libc.so` in a "
                b"directory given with `-L`")
        if code != 1 or want not in out:
            die("link_missing_libc: exit %s, output %r" % (code, out[-2000:]))
    cases += 1

    print("LINUX-TARGET PASS %d cases" % cases)


if __name__ == "__main__":
    main()
