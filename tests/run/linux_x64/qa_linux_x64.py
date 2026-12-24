#!/usr/bin/env python3
"""QA cases of `axiomc build --target x86_64-linux` (T651b gate): programs that built without an error and then went wrong.

Usage: qa_linux_x64.py <compiler> <root> <tmp>

Every case runs at -O0 and -O1; all failures are printed. A case that the compiler refuses with
AX_TARGET_UNSUPPORTED_OP passes only where the table allows it.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import linux_x64  # noqa: E402

BUFFER = """use std.io.println

@inline(never)
fn fill(n: usize) -> i32 {
    let mut buf = [0u8; 64]
    let mut i: usize = 0
    while i < n {
        buf[i] = i as u8
        i = i + 1
    }
    buf[n - 1] as i32
}

fn main() -> i32 {
    println("start")
    let r = fill(43)
    println("end")
    r
}
"""

# A function of the program whose name is also a name of kernel32: the call must reach the program's function.
USER_NAME = """use std.io.println

fn ExitProcess(code: u32) -> i32 {
    code as i32 + 1
}

fn main() -> i32 {
    let r = ExitProcess(3u32)
    println("after")
    r
}
"""

# The same for the runtime's panic function, by a function, a static and a function pointer; a real panic still ends with 101.
USER_PANIC_NAME = """use std.io.println

fn axiom_panic(x: i32) -> i32 { x + 1 }
fn twice<T>(x: T) -> T { x }
fn ax_main(n: i32) -> i32 { if n == 0 { 0 } else { ax_main(n - 1) + 1 } }
static __ax_linux_stack0: i32 = 5

fn main() -> i32 {
    let f = axiom_panic
    let c = |x: i32| -> i32 { ax_main(x) + 1 }
    let r = f(1) + twice(axiom_panic)(2) + c(3) + __ax_linux_stack0
    if r == 14 { println("names") }
    let a = [1, 2, 3]
    a[r as usize]
}
"""

# The kernel enters an ELF image with rsp % 16 == 0; a function called with `call` has rsp % 16 == 8.
ENTRY_SIMD = """use std.simd.f32x4

@inline(never)
unsafe fn sys1(number: i64, a1: i64) -> i64 {
    let mut result: i64 = number;
    unsafe asm("syscall", inout("rax") result, in("rdi") a1, clobbers("rcx", "r11", "memory", "flags"));
    result
}

@inline(never)
fn mix(a: f32x4, b: f32x4, c: f32x4) -> f32x4 {
    a + b * c
}

@entry
pub fn _start() -> i32 {
    let v0 = f32x4.from_array([1.0f32, 2.0f32, 3.0f32, 4.0f32])
    let v1 = f32x4.from_array([5.0f32, 6.0f32, 7.0f32, 8.0f32])
    let v2 = mix(v0, v1, v0)
    let r = v0 + v1 + v2
    let a = r.to_array()
    let _e = unsafe { sys1(231i64, (a[0] as i32) as i64) }
    loop {}
}
"""

# name, source, flags, may be refused, exit code, stdout
CASES = (
    ("stack_protector", BUFFER, ["--stack-protector", "strong"], True, 42, b"start\nend\n"),
    ("hardened", BUFFER, ["--hardened"], True, 42, b"start\nend\n"),
    ("user_exit_process", USER_NAME, [], False, 4, b"after\n"),
    ("user_panic_name", USER_PANIC_NAME, [], False, 101, b"names\n"),
    ("entry_simd", ENTRY_SIMD, ["--profile", "freestanding"], False, 12, b""),
)


def main():
    ctx = linux_x64.Ctx(sys.argv[1], sys.argv[2], sys.argv[3])
    bad = []
    try:
        for name, text, flags, may_refuse, code, stdout in CASES:
            src = os.path.join(ctx.tmp, "qa_" + name + ".ax")
            linux_x64.write(src, text)
            for level in linux_x64.LEVELS:
                exe = os.path.join(ctx.tmp, "qa_" + name + level)
                r = subprocess.run([ctx.compiler, "build", ctx.std(), "--target", "x86_64-linux", level] + flags +
                                   [src, "-o", exe], cwd=ctx.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if r.returncode != 0:
                    if not (may_refuse and b"AX_TARGET_UNSUPPORTED_OP" in r.stdout):
                        bad.append("%s %s: build exit %d: %r" % (name, level, r.returncode, r.stdout[-300:]))
                    continue
                got = ctx.execute(exe)
                if got.returncode != code or got.stdout != stdout:
                    bad.append("%s %s: exit %d stdout %r, expected %d %r" % (
                        name, level, got.returncode, got.stdout, code, stdout))
    finally:
        ctx.cleanup()
    for line in bad:
        print("QA-LINUX-X64 FAIL " + line)
    if bad:
        sys.exit(1)
    print("QA-LINUX-X64 PASS %d cases" % len(CASES))


if __name__ == "__main__":
    main()
