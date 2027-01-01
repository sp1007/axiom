"""T066: runtime hooks declared `extern "C"`, 256-bit vectors, by-value results and the inputs of `--kind lib`/`obj`.

Expected values come from C compiled by clang or from arithmetic done by hand. The small helpers are those of
qa_sysv_edge.py.
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_sysv_edge as q  # noqa: E402

# The runtime passes the whole line it prints, `panic: abcde\n`: 13 bytes, byte 0 is `p` and byte 4 is `c`.
HOOK = """
use std.core.panics.panic
@intrinsic unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }
extern "C" { fn pr(x: i64); fn __ax_panic_hook_set(h: usize) -> usize; }
%s fn hook(msg: *const u8, n: usize) -> u32 {
    unsafe { pr(n as i64); pr((*msg) as i64); pr((*(msg + 4)) as i64); }
    0u32
}
fn main() -> i32 {
    let t: [1]%s fn(*const u8, usize) -> u32 = [hook];
    unsafe {
        let _ = __ax_panic_hook_set(*(address_of(t[0]) as *const usize));
    }
    panic("abcde")
    0
}
"""

VEC256_C = """
typedef float f8 __attribute__((vector_size(32)));
typedef struct { f8 v; } S8;
typedef float f4 __attribute__((vector_size(16)));
typedef struct { f4 v; } S4;
long t1(f8 a, long k, f8 b) { return a[0] * 1000 + a[7] * 100 + b[0] * 10 + b[7] + k; }
long t9(f8 a, f8 b, f8 c, f8 d, f8 e, f8 f, f8 g, f8 h, f8 i, long k) { return h[7] * 100 + i[0] * 10 + i[7] + a[0] + k; }
long ts(S8 a, S4 b) { return a.v[0] * 1000 + a.v[7] * 100 + b.v[0] * 10 + b.v[3]; }
"""
VEC256_RET_C = """
f8 rv(float x) { f8 r = { x, x + 1, x + 2, x + 3, x + 4, x + 5, x + 6, x + 7 }; return r; }
extern f8 ax_add(f8 a, long k, f8 b);
long d1(void) {
    f8 r = ax_add(rv(1), 5, rv(2));
    return r[0] * 100 + r[7];
}
"""
VEC256_AX = """
use std.simd.f32x8
use std.simd.f32x4
@repr(C) struct S8 { v: f32x8 }
@repr(C) struct S4 { v: f32x4 }
extern "C" {
    fn pr(x: i64);
    fn t1(a: f32x8, k: i64, b: f32x8) -> i64;
    fn t9(a: f32x8, b: f32x8, c: f32x8, d: f32x8, e: f32x8, f: f32x8, g: f32x8, h: f32x8, i: f32x8, k: i64) -> i64;
    fn ts(a: S8, b: S4) -> i64;
}
fn args() {
    let a = f32x8.from_array([1.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 2.0f32]);
    let b = f32x8.from_array([3.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 0.0f32, 4.0f32]);
    let c = f32x4.from_array([5.0f32, 0.0f32, 0.0f32, 6.0f32]);
    unsafe {
        pr(t1(a, 5000, b));
        pr(t9(a, a, a, a, a, a, a, a, b, 7000));
        pr(ts(S8 { v: b }, S4 { v: c }));
    }
}
"""

RELOCS_C = """
extern long ax_f(long a);
extern long ax_g(long a);
long shared = 7;
extern long shared;
static const char text[] = "ABC";
static long table[4] = { 10, 20, 30, 40 };
typedef long (*F)(long);
static long run(F volatile *f, long a) { return (*f)(a); }
long r1(void) { F volatile f = ax_f; return run(&f, 41); }
long r2(void) { long *volatile p = &shared; return *p; }
long r3(F f) { return f == ax_g; }
long r4(void) { const char *volatile p = text; return p[0]; }
long r5(long i) { return table[i]; }
"""
RELOCS_AX = """
extern "C" { fn pr(x: i64); fn r1() -> i64; fn r2() -> i64; fn r3(f: extern "C" fn(i64) -> i64) -> i64; fn r4() -> i64; fn r5(i: i64) -> i64; }
@no_mangle pub extern "C" fn ax_f(a: i64) -> i64 { a + 1 }
@no_mangle pub extern "C" fn ax_g(a: i64) -> i64 { a + 2 }
fn main() -> i32 { unsafe { pr(r1()); pr(r2()); pr(r3(ax_g)); pr(r4()); pr(r5(2)); }; 0 }
"""

# name: (C source, clang flags, Axiom source, axiomc flags, expected exit code, expected stdout)
CASES = {
    "hook_c": ("", [], HOOK % ('extern "C"', 'extern "C"'), [], 101, "13 112 99 "),
    "hook_axiom": ("", [], HOOK % ("", ""), [], 101, "13 112 99 "),
    # psABI 3.2.3: with AVX a 256-bit vector is one YMM argument or result; the ninth goes to the stack, 32-byte aligned.
    "v256_avx": (VEC256_C + VEC256_RET_C, ["-mavx2"], VEC256_AX + """
extern "C" { fn rv(x: f32) -> f32x8; fn d1() -> i64; }
@no_mangle pub extern "C" fn ax_add(a: f32x8, k: i64, b: f32x8) -> f32x8 { a + b + f32x8.splat(k as f32) }
fn main() -> i32 {
    args();
    let r = unsafe { rv(3.0f32) };
    let l = r.to_array();
    unsafe { pr((l[0] as i64) * 100 + (l[7] as i64)); pr(d1()); }
    0
}
""", ["--target-feature=+avx2"], 0, "6234 7235 3456 310 822 "),
    # Without AVX the same arguments are copied to the stack.
    "v256_sse": (VEC256_C, [], VEC256_AX + "fn main() -> i32 { args(); 0 }\n", [], 0, "6234 7235 3456 "),
    # The ways compiled C refers to a symbol: a GOT slot (address and comparison of an external function), and absolute
    # 32-bit addresses in code that is not position independent.
    "relocs_pic": (RELOCS_C, ["-fPIC"], RELOCS_AX, [], 0, "42 7 1 65 30 "),
    "relocs_nopic": (RELOCS_C, ["-fno-pic", "-fno-pie"], RELOCS_AX, [], 0, "42 7 1 65 30 "),
    # Results built by Axiom, read by C.
    "results": ("""
typedef int v4 __attribute__((vector_size(16)));
extern __int128 ax_i(long a);
extern v4 ax_v(int a);
extern _Float16 ax_h(float a);
long d1(void) { __int128 r = ax_i(4); return (long)(r >> 64) * 100 + (long)r; }
long d2(void) { v4 r = ax_v(4); return r[0] * 1000 + r[1] * 100 + r[2] * 10 + r[3]; }
long d3(void) { return (long)((float)ax_h(2.5f) * 10); }
/* Calls fn(arg) with known values in the six registers that a callee preserves; 0 when they are all intact. */
__asm__(".text\\n.globl keep\\nkeep:\\n push %rbx\\n push %rbp\\n push %r12\\n push %r13\\n push %r14\\n push %r15\\n sub $8, %rsp\\n"
        " mov %rdi, %rax\\n mov %rsi, %rdi\\n mov $1, %rbx\\n mov $2, %rbp\\n mov $4, %r12\\n mov $8, %r13\\n mov $16, %r14\\n mov $32, %r15\\n"
        " call *%rax\\n xor $1, %rbx\\n xor $2, %rbp\\n xor $4, %r12\\n xor $8, %r13\\n xor $16, %r14\\n xor $32, %r15\\n"
        " mov %rbx, %rax\\n or %rbp, %rax\\n or %r12, %rax\\n or %r13, %rax\\n or %r14, %rax\\n or %r15, %rax\\n"
        " setne %al\\n movzbl %al, %eax\\n"
        " add $8, %rsp\\n pop %r15\\n pop %r14\\n pop %r13\\n pop %r12\\n pop %rbp\\n pop %rbx\\n ret\\n");
long keep(void *fn, long arg);
typedef struct { long a, b; } P;
typedef struct { double a; long b; } M;
extern P ax_p(long a);
extern M ax_m(long a);
long d4(void) { return keep(ax_i, 4) + 2 * keep(ax_v, 4) + 4 * keep(ax_p, 4) + 8 * keep(ax_m, 4); }
long d5(void) { P p = ax_p(4); M m = ax_m(4); return p.a * 1000 + p.b * 100 + (long)m.a * 10 + m.b; }
""", ["-mf16c"], """
use std.simd.i32x4
extern "C" { fn pr(x: i64); fn d1() -> i64; fn d2() -> i64; fn d3() -> i64; fn d4() -> i64; fn d5() -> i64; }
@repr(C) struct P { a: i64, b: i64 }
@repr(C) struct M { a: f64, b: i64 }
@no_mangle pub extern "C" fn ax_p(a: i64) -> P { P { a: a, b: a + 1 } }
@no_mangle pub extern "C" fn ax_m(a: i64) -> M { M { a: a as f64, b: a + 2 } }
@no_mangle pub extern "C" fn ax_i(a: i64) -> i128 { ((a as i128) << 64) + 7 }
@no_mangle pub extern "C" fn ax_v(a: i32) -> i32x4 { i32x4.from_array([a, a + 1, a + 2, a + 3]) }
@no_mangle pub extern "C" fn ax_h(a: f32) -> f16 { a as f16 }
fn main() -> i32 { unsafe { pr(d1()); pr(d2()); pr(d3()); pr(d4()); pr(d5()); }; 0 }
""", [], 0, "407 4567 25 0 4546 "),
}

HANDLER = """
@repr(C)
pub struct PanicInfo {
    pub message: str,
    pub file: str,
    pub line: u32,
    pub col: u32,
}
@panic_handler
pub %s fn on_panic(info: view<PanicInfo>) -> never {
    let code = (info.line as i64) + 40;
    unsafe {
        let mut n: i64 = 231;
        unsafe asm("syscall", inout("rax") n, in("rdi") code, clobbers("rcx", "r11", "memory", "flags"));
    }
    loop {}
}
static mut IDX: usize = 7;
static TABLE: [4]u32 = [1u32, 2u32, 3u32, 4u32];
@entry
pub fn _start() -> i32 {
    let i: usize = unsafe { IDX }
    TABLE[i] as i32
}
"""


def call(argv):
    r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "sysv_runtime")
    os.makedirs(out, exist_ok=True)
    build = [compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux"]
    prefix = ["wsl.exe", "--exec"] if os.name == "nt" else []
    bad = []

    def check(name, argv, exe, code, want):
        rc, text = call(build + argv + ["-o", exe])
        if rc != 0:
            bad.append("%s: build: %s" % (name, text[:600]))
            return
        r = subprocess.run(prefix + [q.to_wsl(exe)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        codes = code if isinstance(code, tuple) else (code,)
        if r.returncode not in codes or (want is not None and r.stdout != want.encode()):
            bad.append("%s: exit %d, got %r, want exit %s, %r" % (name, r.returncode, r.stdout[:80], code, want))

    for name, (c, cflags, ax, flags, code, want) in CASES.items():
        base = os.path.join(out, name)
        q.write(base + ".c", q.PR + c)
        q.write(base + ".ax", "module sysv_runtime\n" + ax)
        rc, text = call(["clang", "--target=x86_64-linux-gnu", "-c", "-O1", "-ffreestanding", "-fno-stack-protector",
                         "-mno-red-zone", "-w"] + cflags + [base + ".c", "-o", base + ".o"])
        if rc != 0:
            bad.append("%s: clang: %s" % (name, text[:600]))
            continue
        for opt in ("-O0", "-O1"):
            check(name + " " + opt, flags + [opt, base + ".ax", base + ".o"], base + opt, code, want)

    # A freestanding `@panic_handler` reads PanicInfo with either convention. Both must report the same line.
    for name, abi in (("handler_axiom", ""), ("handler_c", 'extern "C"')):
        src = os.path.join(out, name + ".ax")
        q.write(src, "module handler\n" + HANDLER % abi)
        for opt in ("-O0", "-O1"):
            exe = os.path.join(out, name + opt)
            line = 1 + ("module handler\n" + HANDLER).split("TABLE[i]")[0].count("\n")
            check(name + " " + opt, [opt, "--profile", "freestanding", src], exe, line + 40, "")

    def refused(name, argv, words):
        rc, text = call(build + argv + ["-o", os.path.join(out, "refused.out")])
        if rc == 0 or not all(w in text for w in words):
            bad.append("%s: exit %d, %r does not say %r" % (name, rc, text[:400], words))

    # Compiled code calls the runtime functions with the Axiom convention, so a C definition is refused.
    src = os.path.join(out, "own_panic.ax")
    q.write(src, 'module own_panic\n@no_mangle pub extern "C" fn axiom_panic(p: *const u8, n: usize) -> never { loop {} }\n'
                 "fn main() -> i32 { 0 }\n")
    refused("own axiom_panic", [src], ["AX_TARGET_UNSUPPORTED_OP", "axiom_panic", 'remove `extern "C"`'])

    # `--kind lib` archives the foreign object, and the archive links; other inputs are refused, never dropped.
    src, obj = os.path.join(out, "lib_part.ax"), os.path.join(out, "lib_c.o")
    q.write(src, 'module lib_part\n@no_mangle pub extern "C" fn ax_part(x: i64) -> i64 { x * 2 }\n')
    q.write(obj[:-2] + ".c", "long c_part(long x) { return x + 1; }\n")
    q.clang(obj[:-2] + ".c", obj)
    lib = os.path.join(out, "libparts.a")
    rc, text = call(build + ["--kind", "lib", src, obj, "-o", lib])
    if rc != 0:
        bad.append("--kind lib: %s" % text[:400])
    else:
        use = os.path.join(out, "use_parts.ax")
        q.write(use, 'module use_parts\nextern "C" { fn ax_part(x: i64) -> i64; fn c_part(x: i64) -> i64; }\n'
                     "fn main() -> i32 { unsafe { (ax_part(20) + c_part(1)) as i32 } }\n")
        check("use_parts", [use, "-L", out, "-l", "parts"], os.path.join(out, "use_parts"), 42, "")
        refused("--kind lib with .a", ["--kind", "lib", src, lib], ["archive inputs of a static library"])
    # Since T659 `@link` declarations are accepted on Linux; in a static
    # library the import is deferred to the final link (dynamic mode
    # records DT_NEEDED, static mode reports it unresolved there).
    src = os.path.join(out, "lib_aio.ax")
    q.write(src, 'module lib_aio\n@link("user32")\nextern "system" { fn MessageBeep(k: u32) -> i32; }\n'
                 '@no_mangle pub extern "C" fn ax_beep() -> i32 { unsafe { MessageBeep(0u32) } }\n')
    rc, text = call(build + ["--kind", "lib", src, "-o", os.path.join(out, "libaio.a")])
    if rc != 0:
        bad.append("@link in a library: exit %d, %r" % (rc, text[:400]))
    # A freestanding library that can panic: its panic goes to the handler of the executable, or traps without one.
    src = os.path.join(out, "lib_idx.ax")
    q.write(src, "module lib_idx\nstatic T: [4]i64 = [1, 2, 3, 4]\n"
                 '@no_mangle pub extern "C" fn ax_idx(i: usize) -> i64 { T[i] }\n')
    rc, text = call(build + ["--profile", "freestanding", "--kind", "lib", src, "-o", os.path.join(out, "libidx.a")])
    if rc != 0:
        bad.append("lib_idx: %s" % text[:400])
    # `ud2`: the shell of `wsl.exe --exec` reports the signal SIGILL (4).
    main_ax = 'extern "C" { fn ax_idx(i: usize) -> i64; }\n@entry\npub fn _start() -> i32 { unsafe { ax_idx(%d) as i32 } }\n'
    for name, idx, code in (("idx_ok", 2, 3), ("idx_trap", 9, (4, 132, -4))):
        use = os.path.join(out, name + ".ax")
        q.write(use, "module idx_main\n" + main_ax % idx)
        check(name, ["--profile", "freestanding", use, "-L", out, "-l", "idx"], os.path.join(out, name), code, "")

    refused("--kind obj with .o", ["--kind", "obj", src, obj], ["use --kind lib"])

    # A relocation that cannot be applied is an error (here R_X86_64_GOTTPOFF and R_X86_64_TPOFF32).
    src, obj = os.path.join(out, "tls_use.ax"), os.path.join(out, "tls_c.o")
    q.write(src, 'module tls_use\nextern "C" { fn tls_get() -> i64; }\nfn main() -> i32 { unsafe { tls_get() as i32 } }\n')
    q.write(obj[:-2] + ".c", "extern __thread long tv;\nlong tls_get(void) { return tv; }\n")
    for model, rtype in (("initial-exec", 22), ("local-exec", 23)):
        rc, text = call(["clang", "--target=x86_64-linux-gnu", "-c", "-O1", "-fno-pic", "-ftls-model=" + model, obj[:-2] + ".c", "-o", obj])
        if rc != 0:
            bad.append("tls_c: clang: %s" % text[:400])
        refused(model, [src, obj], ["AX_LINK_BAD_OBJECT", "relocation type %d" % rtype, "tls_c.o", "`__thread`"])

    # The thread-local variables of an Axiom archive still link.
    src, lib = os.path.join(out, "tls_lib.ax"), os.path.join(out, "libaxtls.a")
    q.write(src, """module tls_lib
@thread_local static mut COUNT: i64 = 40
@no_mangle pub extern "C" fn ax_count() -> i64 {
    unsafe {
        COUNT = COUNT + 1
        COUNT
    }
}
""")
    rc, text = call(build + ["--kind", "lib", src, "-o", lib])
    if rc != 0:
        bad.append("tls_lib: %s" % text[:400])
    use = os.path.join(out, "use_axtls.ax")
    q.write(use, 'module use_axtls\nextern "C" { fn ax_count() -> i64; }\n'
                 "fn main() -> i32 { unsafe { let _ = ax_count(); ax_count() as i32 } }\n")
    check("use_axtls", [use, "-L", out, "-l", "axtls"], os.path.join(out, "use_axtls"), 42, "")

    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS sysv_runtime")


if __name__ == "__main__":
    main()
