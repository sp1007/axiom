"""QA (T066 round 2): properties of a foreign object that the link must keep, or refuse with a diagnostic.

The expected values come from the C or assembler source, never from Axiom.
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_sysv_edge as q  # noqa: E402

BSS_AX = """
extern "C" { fn pr(x: i64); fn p1() -> *mut i64; fn p2() -> *mut i64; }
fn main() -> i32 {
    unsafe {
        let a = p1();
        let b = p2();
        let mut i: usize = 0;
        while i < 5000 {
            *(a + i) = 7;
            i = i + 1;
        }
        let mut dirty = 0;
        i = 0;
        while i < 5000 {
            if *(b + i) != 0 { dirty = dirty + 1; }
            i = i + 1;
        }
        pr(dirty);
    }
    0
}
"""
# `first` has a size, the buffer has none: also what `strip --strip-unneeded` leaves of a `static` C array.
BSS_S = """ .text
 .globl %(fn)s
%(fn)s: lea buf(%%rip), %%rax
 ret
 .bss
 .balign 16
 .globl %(first)s
 .type %(first)s, @object
 .size %(first)s, 8
%(first)s: .skip 8
buf: .skip 40000
"""
GET_AX = 'extern "C" { fn pr(x: i64); fn get() -> i64; }\nfn main() -> i32 { unsafe { pr(get()) }; 0 }\n'
ALIGN_C = """
#define N %d
__attribute__((aligned(N))) static char zero[N];
__attribute__((aligned(N))) static char data[8] = {1};
__attribute__((aligned(N))) static const char ro[8] = {1, 2};
__attribute__((aligned(N), noinline)) long code(void) { return 1; }
static long bad(const volatile void *p) { return ((unsigned long)p & (N - 1)) != 0; }
long get(void) {
    char *volatile z = zero; char *volatile d = data; const char *volatile r = ro; long (*volatile f)(void) = code;
    return bad(z) + 2 * bad(d) + 4 * bad(r) + 8 * bad((void *)f);
}
"""

# name: ([(extension, source)], Axiom source, expected stdout, a diagnostic is accepted too)
CASES = {
    # AXS-ELFS-013: a packed struct whose fields are all aligned is not MEMORY for clang and GCC (psABI 3.2.3).
    "packed": ([("c", """
#define P __attribute__((packed))
typedef struct P { int a, b; } A;
typedef struct P { long a, b; } B;
typedef struct P { signed char a; int b; } C;
typedef struct P { double a; int b; } D;
typedef struct { A x; long y; } E;
long ta(A x, long k) { return x.a * 100 + x.b * 10 + k; }
long tb(B x, long k) { return x.a * 100 + x.b * 10 + k; }
long tc(C x, long k) { return x.a * 100 + x.b * 10 + k; }
long td(D x, long k) { return (long)x.a * 100 + x.b * 10 + k; }
long te(E x, long k) { return x.x.a * 1000 + x.x.b * 100 + x.y * 10 + k; }
A ra(long k) { A r = { k, k + 1 }; return r; }
C rc(long k) { C r = { k, k + 1 }; return r; }
""")], """
@repr(packed) struct A { a: i32, b: i32 }
@repr(packed) struct B { a: i64, b: i64 }
@repr(packed) struct C { a: i8, b: i32 }
@repr(packed) struct D { a: f64, b: i32 }
@repr(C) struct E { x: A, y: i64 }
extern "C" {
    fn pr(x: i64);
    fn ta(x: A, k: i64) -> i64;
    fn tb(x: B, k: i64) -> i64;
    fn tc(x: C, k: i64) -> i64;
    fn td(x: D, k: i64) -> i64;
    fn te(x: E, k: i64) -> i64;
    fn ra(k: i64) -> A;
    fn rc(k: i64) -> C;
}
fn main() -> i32 {
    unsafe {
        pr(ta(A { a: 1, b: 2 }, 3));
        pr(tb(B { a: 1, b: 2 }, 3));
        pr(tc(C { a: 1, b: 2 }, 3));
        pr(td(D { a: 1.0, b: 2 }, 3));
        pr(te(E { x: A { a: 1, b: 2 }, y: 3 }, 4));
        let r = ra(5);
        let a = r.a;
        let b = r.b;
        pr((a as i64) * 10 + (b as i64));
        let s = rc(5);
        let c = s.a;
        let d = s.b;
        pr((c as i64) * 10 + (d as i64));
    }
    0
}
""", "123 123 123 123 1234 56 56 ", False),
    # The size of `.bss` is `sh_size`, not the end of the last symbol that has a size.
    "bss_size": ([("s", BSS_S % {"fn": "p1", "first": "first"}), ("s", BSS_S % {"fn": "p2", "first": "second"})],
                 BSS_AX, "0 ", False),
    # A section keeps its alignment, whatever it is: 0 = `.bss`, `.data`, `.rodata` and `.text` are all aligned.
    "align64": ([("c", ALIGN_C % 64)], GET_AX, "0 ", False),
    "align128": ([("c", ALIGN_C % 128)], GET_AX, "0 ", False),
    "align4096": ([("c", ALIGN_C % 4096)], GET_AX, "0 ", False),
    # AXS-ELFS-058: run the constructor and the ifunc resolver, or refuse the object. Never ignore them.
    "constructor": ([("c", """
volatile long v = 1;
__attribute__((noinline)) void set(volatile long *p) { *p = 42; }
__attribute__((constructor)) static void init(void) { set(&v); }
long get(void) { return v; }
""")], GET_AX, "42 ", True),
    "ifunc": ([("c", """
__attribute__((noinline)) static long impl(long x) { return x + 1; }
long (*volatile pick)(long) = impl;
static void *res(void) { return (void *)pick; }
long g(long) __attribute__((ifunc("res")));
long get(void) { return g(41); }
""")], GET_AX, "42 ", True),
    # Two objects with the same private names, a table of functions, and sections with their own names.
    "private_names": ([("c", """
static long hidden(long x) { return x * 2; }
static long n = 5;
__attribute__((section("mydata"))) long md = 5;
__attribute__((section("mytext"), noinline)) long mt(long x) { return x + 1; }
static long (*const tab[2])(long) = { hidden, mt };
long a(long x) { long (*const *volatile t)(long) = tab; n++; md++; return t[0](x) + t[1](x) + n + md; }
"""), ("c", """
static long hidden(long x) { return x * 3; }
static long n = 50;
extern long a(long);
long get(void) { long (*volatile f)(long) = hidden; n++; return a(10) * 1000 + f(10) + n; }
""")], GET_AX, "43081 ", False),
}


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "qa_foreign_objects")
    os.makedirs(out, exist_ok=True)
    build = [compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux"]
    bad = []
    for name, (sources, ax, want, may_refuse) in CASES.items():
        base = os.path.join(out, name)
        q.write(base + ".ax", "module qa_foreign\n" + ax)
        q.write(base + "_pr.c", q.PR)
        q.clang(base + "_pr.c", base + "_pr.o")
        for pic in ("-fPIC", "-fno-pic"):
            objs = [base + "_pr.o"]
            for i, (ext, text) in enumerate(sources):
                src, obj = "%s_%d.%s" % (base, i, ext), "%s_%d.o" % (base, i)
                q.write(src, text)
                r = subprocess.run(["clang", "--target=x86_64-linux-gnu", "-c", "-w"] +
                                   (["-O1", "-ffreestanding", "-fno-stack-protector", pic] if ext == "c" else []) +
                                   [src, "-o", obj], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                if r.returncode != 0:
                    sys.stderr.write("FAIL: clang %s:\n%s\n" % (src, r.stdout.decode("utf-8", "replace")))
                    sys.exit(1)
                objs.append(obj)
            for opt in ("-O0", "-O1"):
                exe = base + opt
                what = "%s %s %s" % (name, pic, opt)
                r = subprocess.run(build + [opt, base + ".ax"] + objs + ["-o", exe], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT)
                if r.returncode != 0:
                    if not (may_refuse and b"AX_LINK_BAD_OBJECT" in r.stdout):
                        bad.append("%s: build: %s" % (what, r.stdout.decode("utf-8", "replace")[:300]))
                    continue
                w = subprocess.run((["wsl.exe", "--exec"] if os.name == "nt" else []) + [q.to_wsl(exe)],
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                if w.returncode != 0 or w.stdout != want.encode():
                    bad.append("%s: exit %d, got %r, want %r" % (what, w.returncode, w.stdout[:80], want))
    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS qa_foreign_objects")


if __name__ == "__main__":
    main()
