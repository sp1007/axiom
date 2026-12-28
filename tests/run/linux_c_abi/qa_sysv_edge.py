"""QA (T066 round 1): SysV argument classes that the main test does not cover, one small program per case.

Every expected value comes from the C source compiled by clang, or from arithmetic done by hand, never from Axiom.
"""
import os
import subprocess
import sys

PR = """
static long sysw(long n, long a, long b, long c) {
    long r;
    __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c) : "rcx", "r11", "memory");
    return r;
}
void pr(long x) {
    char b[24];
    int i = 24, neg = x < 0;
    unsigned long u = neg ? -(unsigned long)x : x;
    b[--i] = ' ';
    do { b[--i] = '0' + u % 10; u /= 10; } while (u);
    if (neg) b[--i] = '-';
    sysw(1, 1, (long)(b + i), 24 - i);
}
void *memcpy(void *d, const void *s, unsigned long n) {
    void *r = d;
    __asm__ volatile("rep movsb" : "+D"(d), "+S"(s), "+c"(n) : : "memory");
    return r;
}
"""

# name: (C source, Axiom source, expected stdout)
CASES = {
    # AXS-ELFS-012: i128 takes two consecutive GPRs, or goes whole to the stack.
    "i128_c_calls_axiom": ("""
extern long ax_hi(__int128 a);
extern long ax_stk(long a, long b, long c, long d, long e, __int128 x, long f);
long d1(void) { return ax_hi(((__int128)7 << 64) + 9); }
long d2(void) { return ax_stk(0, 0, 0, 0, 0, ((__int128)7 << 64) + 9, 3); }
""", """
extern "C" { fn pr(x: i64); fn d1() -> i64; fn d2() -> i64; }
@no_mangle pub extern "C" fn ax_hi(a: i128) -> i64 { ((a >> 64) as i64) * 10 + (a as i64) }
@no_mangle pub extern "C" fn ax_stk(a: i64, b: i64, c: i64, d: i64, e: i64, x: i128, f: i64) -> i64 {
    ((x >> 64) as i64) * 100 + (x as i64) * 10 + f + a + b + c + d + e
}
fn main() -> i32 {
    unsafe { pr(d1()); pr(d2()); }
    0
}
""", "79 793 "),
    "i128_axiom_calls_c": ("""
long hi2(long x, __int128 a) { return (long)(a >> 64) * 100 + (long)a * 10 + x; }
long stk(long a, long b, long c, long d, long e, __int128 x, long f) { return (long)(x >> 64) * 100 + (long)x * 10 + f; }
""", """
extern "C" {
    fn pr(x: i64);
    fn hi2(x: i64, a: i128) -> i64;
    fn stk(a: i64, b: i64, c: i64, d: i64, e: i64, x: i128, f: i64) -> i64;
}
fn main() -> i32 {
    let seven: i128 = 7;
    let v: i128 = (seven << 64) + 9;
    unsafe { pr(hi2(3, v)); pr(stk(0, 0, 0, 0, 0, v, 3)); }
    0
}
""", "793 793 "),
    # The same class for `str` and slices; Axiom on both sides, so this worked before T066.
    "fat_pointers": ("", """
struct SV { ptr: *const u8, len: usize }
@intrinsic unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }
extern "C" { fn pr(x: i64); }
extern "C" fn e_str(s: str, k: i64) -> i64 {
    let v = unsafe { *(address_of(s) as *const SV) };
    (v.len as i64) * 10 + k
}
extern "C" fn e_strs(a: i64, b: i64, c: i64, d: i64, e: i64, s: str, k: i64) -> i64 { e_str(s, k) + a + b + c + d + e }
extern "C" fn e_slice(v: view<[i64]>, k: i64) -> i64 { v[0] * 100 + v[1] * 10 + k }
fn main() -> i32 {
    let arr: [2]i64 = [4, 5];
    unsafe {
        pr(e_str("hello", 3));
        pr(e_strs(1, 1, 1, 1, 1, "hello", 3));
        pr(e_slice(view(arr), 6));
    }
    0
}
""", "53 58 456 "),
    # AXS-ELFS-011: a 128-bit vector is one SSE argument in one XMM register.
    "v128": ("""
typedef int v4 __attribute__((vector_size(16)));
typedef float f4 __attribute__((vector_size(16)));
long tv(v4 a, v4 b) { return a[0] * 1000 + a[3] * 100 + b[0] * 10 + b[3]; }
long tf(double q, f4 a, double z) { return (long)(q * 1000 + a[0] * 100 + a[3] * 10 + z); }
f4 rv(float x) { f4 r = { x, x + 1, x + 2, x + 3 }; return r; }
""", """
use std.simd.i32x4
use std.simd.f32x4
extern "C" {
    fn pr(x: i64);
    fn tv(a: i32x4, b: i32x4) -> i64;
    fn tf(q: f64, a: f32x4, z: f64) -> i64;
    fn rv(x: f32) -> f32x4;
}
fn main() -> i32 {
    let a = i32x4.from_array([1, 2, 3, 4]);
    let b = i32x4.from_array([5, 6, 7, 8]);
    let f = f32x4.from_array([1.0f32, 2.0f32, 3.0f32, 4.0f32]);
    unsafe { pr(tv(a, b)); pr(tf(2.0, f, 3.0)); }
    let r = unsafe { rv(3.0f32) };
    let l = r.to_array();
    unsafe { pr((l[0] as i64) * 10 + (l[3] as i64)); }
    0
}
""", "1458 2143 36 "),
    "f16": ("""
long th(_Float16 a, long b) { return (long)((float)a * 2) * 10 + b; }
_Float16 rh(int x) { return (_Float16)1.5f; }
""", """
extern "C" { fn pr(x: i64); fn th(a: f16, b: i64) -> i64; fn rh(x: i32) -> f16; }
fn main() -> i32 {
    let h: f16 = 1.5;
    unsafe { pr(th(h, 7)); pr(((rh(1) as f32) * 2.0f32) as i64); }
    0
}
""", "37 3 "),
    # AXS-ELFS-007: the whole aggregate is copied, whatever its size (4088, 4096 and 4800 bytes).
    "large_by_value": ("""
typedef struct { long a[511]; } B1;
typedef struct { long a[512]; } B2;
typedef struct { long a[600]; } B3;
long t1(B1 b) { return b.a[0] + b.a[510]; }
long t2(B2 b) { return b.a[0] + b.a[511]; }
long t3(long x, B3 b, long y) { return x + b.a[0] + b.a[599] + y; }
extern long ax3(long x, B3 b, long y);
long d3(void) {
    B3 b;
    for (int i = 0; i < 600; i++) b.a[i] = i + 5;
    return ax3(1, b, 2);
}
""", """
@repr(C) struct B1 { a: [511]i64 }
@repr(C) struct B2 { a: [512]i64 }
@repr(C) struct B3 { a: [600]i64 }
extern "C" {
    fn pr(x: i64);
    fn t1(b: B1) -> i64;
    fn t2(b: B2) -> i64;
    fn t3(x: i64, b: B3, y: i64) -> i64;
    fn d3() -> i64;
}
@no_mangle pub extern "C" fn ax3(x: i64, b: B3, y: i64) -> i64 { x + b.a[0] + b.a[599] + y }
fn main() -> i32 {
    let mut p = B1 { a: [0; 511] };
    p.a[0] = 3;
    p.a[510] = 4;
    let mut q = B2 { a: [0; 512] };
    q.a[0] = 3;
    q.a[511] = 4;
    let mut r = B3 { a: [0; 600] };
    r.a[0] = 3;
    r.a[599] = 4;
    unsafe { pr(t1(p)); pr(t2(q)); pr(t3(1, r, 2)); pr(d3()); }
    0
}
""", "7 7 10 612 "),
    # AXS-ELFS-010: narrow integers are extended to 32 bits by the caller; values come from wrapped arithmetic.
    "narrow_ints": ("""
int ws(signed char a, short b) { return a * 1000 + b; }
int wu(unsigned char a, unsigned short b) { return a * 1000 + b; }
extern signed char ax_i8(int);
extern int ax_arg(signed char, unsigned short, _Bool);
long dn(void) { return ax_i8(200) * 1000L + ax_arg(-3, 65535, 1); }
""", """
extern "C" { fn pr(x: i64); fn ws(a: i8, b: i16) -> i32; fn wu(a: u8, b: u16) -> i32; fn dn() -> i64; }
@no_mangle pub extern "C" fn ax_i8(x: i32) -> i8 { x as i8 }
@no_mangle pub extern "C" fn ax_arg(a: i8, b: u16, c: bool) -> i32 { (a as i32) + (b as i32) + (if c { 1 } else { 0 }) }
fn hide(n: i64) -> i64 {
    let mut s = 0;
    let mut i = 0;
    while i < n { s = s + 1; i = i + 1; }
    s
}
fn main() -> i32 {
    let k = hide(200);
    unsafe {
        pr(ws(k as i8, (k * 300) as i16) as i64);
        pr(wu((k * 3) as u8, (k * 1000) as u16) as i64);
        pr(dn());
    }
    0
}
""", "-61536 91392 9533 "),
    # The runtime stubs of `compiler/elf/start.ax` are declared `extern "C"` in std and must use the same registers.
    "runtime_stub": ("", """
extern "C" { fn pr(x: i64); fn __ax_panic_hook_set(h: usize) -> usize; }
fn main() -> i32 {
    unsafe {
        __ax_panic_hook_set(1234);
        pr(__ax_panic_hook_set(0) as i64);
    }
    0
}
""", "1234 "),
}


def to_wsl(path):
    p = os.path.abspath(path).replace("\\", "/")
    return "/mnt/" + p[0].lower() + p[2:] if p[1:2] == ":" else p


def on_linux(argv):
    prefix = ["wsl.exe", "--exec"] if os.name == "nt" else []
    return subprocess.run(prefix + argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def clang(src, obj):
    r = subprocess.run(["clang", "--target=x86_64-linux-gnu", "-c", "-O1", "-ffreestanding", "-fno-stack-protector",
                        "-mno-red-zone", "-mf16c", "-w", src, "-o", obj], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        sys.stderr.write("FAIL: clang %s:\n%s\n" % (src, r.stdout.decode("utf-8", "replace")))
        sys.exit(1)


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    compiler = os.path.abspath(sys.argv[1])
    root = os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "qa_sysv_edge")
    os.makedirs(out, exist_ok=True)
    build = [compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux"]
    bad = []
    for name, (c, ax, want) in CASES.items():
        base = os.path.join(out, name)
        write(base + ".c", PR + c)
        write(base + ".ax", "module qa_edge\n" + ax)
        clang(base + ".c", base + ".o")
        for opt in ("-O0", "-O1"):
            exe = base + opt
            r = subprocess.run(build + [opt, base + ".ax", base + ".o", "-o", exe], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT)
            if r.returncode != 0:
                bad.append("%s %s: build: %s" % (name, opt, r.stdout.decode("utf-8", "replace")[:400]))
                continue
            w = on_linux([to_wsl(exe)])
            if w.returncode != 0 or w.stdout != want.encode():
                bad.append("%s %s: exit %d, got %r, want %r" % (name, opt, w.returncode, w.stdout[:80], want))

    # `--kind lib` keeps a foreign object that is named on the command line, as the Windows target does.
    lib = os.path.join(out, "liball.a")
    r = subprocess.run(build + ["--kind", "lib", os.path.join(out, "narrow_ints.ax"),
                                os.path.join(out, "v128.o"), "-o", lib], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode == 0:
        t = on_linux(["ar", "t", to_wsl(lib)])
        if b"v128.o" not in t.stdout:
            bad.append("--kind lib: exit 0 but the foreign object is missing: %r" % t.stdout)

    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS qa_sysv_edge")


if __name__ == "__main__":
    main()
