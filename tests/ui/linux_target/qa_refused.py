#!/usr/bin/env python3
"""QA cases of what `--target x86_64-linux` must refuse (T651b gate, SPEC-80 AXS-ELFS-058).

Usage: qa_refused.py <compiler> <root> <tmp>

Each case must end with exit code 1, AX_TARGET_UNSUPPORTED_OP and the named text, and write no file. Needs no Linux.
"""

import os
import shutil
import subprocess
import sys

PLAIN = """fn main() -> i32 {
    0
}
"""

AT_LET = """@intrinsic unsafe fn address_of_mut<T>(val: T) -> *mut T { 0 as *mut T }

fn main() -> i32 {
    let mut backing: [4]u32 = [10u32, 20u32, 30u32, 40u32]
    let base: usize = unsafe { address_of_mut(backing[0]) } as usize
    unsafe {
        @at(base + 4) let mut header: u32 = 55u32
        header = header + 1u32
    }
    backing[1] as i32
}
"""

ENTRY = """@entry
pub fn _start() -> i32 {
    loop {}
}
"""

# name, source, extra arguments, needle
CASES = (
    ("elf_object", PLAIN, ["extra.o"], b"extra.o"),
    ("elf_shared", PLAIN, ["extra.so"], b"extra.so"),
    ("at_let", AT_LET, [], b"at_let.ax:7:"),
)


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    base = os.path.join(os.path.abspath(sys.argv[3]), "qa_refused")
    shutil.rmtree(base, ignore_errors=True)
    bad = []

    def build(name, text, extra):
        d = os.path.join(base, name)
        os.makedirs(d)
        with open(os.path.join(d, name + ".ax"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        for lib in ("extra.o", "extra.so"):
            with open(os.path.join(d, lib), "wb") as f:
                f.write(b"\x7fELF")
        r = subprocess.run([compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux",
                            name + ".ax"] + extra + ["-o", "out"], cwd=d, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
        out = os.path.join(d, "out")
        image = None
        if os.path.exists(out):
            with open(out, "rb") as f:
                image = f.read()
        return r.returncode, r.stdout, image

    for name, text, extra, needle in CASES:
        code, out, image = build(name, text, extra)
        if code != 1 or b"AX_TARGET_UNSUPPORTED_OP" not in out or needle not in out or image is not None:
            bad.append("%s: exit %d, file written: %s, output %r" % (name, code, image is not None, out[-300:]))

    # `--format bin` asks for a raw image: either refuse it or write one, never an ELF file.
    code, out, image = build("format_bin", ENTRY, ["--profile", "freestanding", "--format", "bin"])
    if code == 0 and (image is None or image[:4] == b"\x7fELF"):
        bad.append("format_bin: exit 0 and an ELF file instead of a raw image")

    for line in bad:
        print("QA-REFUSED FAIL " + line)
    if bad:
        sys.exit(1)
    print("QA-REFUSED PASS %d cases" % (len(CASES) + 1))


if __name__ == "__main__":
    main()
