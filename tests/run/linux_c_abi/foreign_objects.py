"""T066 round 3: packed structs in registers, and objects that the link refuses instead of losing a part of them.

usage: foreign_objects.py <compiler> <root> <tmp>
C (clang) and Axiom check each other: every field is compared with a literal on the side that receives it.
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_sysv_edge as q  # noqa: E402

CT = {"i8": "signed char", "i16": "short", "i32": "int", "i64": "long", "f32": "float", "f64": "double", "f16": "_Float16"}
VALUES = {"i8": -7, "i16": -1234, "i32": 305419896, "i64": 1234567890123456789, "f32": 1.5, "f64": -2.25, "f16": 0.5}
# name: field types; `P8` is a nested packed `{ i32, i32 }`. All are packed but the ones in REPR_C.
STRUCTS = {
    "S5": ["i32", "i8"],
    "S9": ["i64", "i8"],
    "S13": ["i64", "i32", "i8"],
    "S6": ["f32", "i16"],
    "S11": ["f64", "i16", "i8"],
    "H6": ["f16", "f16", "f16"],
    "H14": ["f64", "f16", "f16", "f16"],
    "U9": ["i8", "f64"],            # unaligned: MEMORY
    "OA": ["P8", "i64"],            # the inner struct is aligned: registers
    "OU": ["i8", "P8"],             # the inner struct is not: MEMORY
    "OP": ["P8", "i32", "i8"],
}
REPR_C = {"OA"}

SYS_C = """
static long sys6(long n, long a, long b, long c, long d, long e, long f) {
    long r;
    register long r10 __asm__("r10") = d; register long r8 __asm__("r8") = e; register long r9 __asm__("r9") = f;
    __asm__ volatile("syscall" : "=a"(r) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10), "r"(r8), "r"(r9) : "rcx", "r11", "memory");
    return r;
}
/* the end of a page; the next page cannot be read or written */
static char *page_end(void) {
    char *p = (char *)sys6(9, 0, 8192, 3, 0x22, -1, 0);
    sys6(10, (long)p + 4096, 4096, 0, 0, 0, 0);
    return p + 4096;
}
"""


def leaves(st, c):
    """(path, type) of the scalar fields."""
    for i, t in enumerate(STRUCTS[st]):
        if t == "P8":
            yield "f%d.f0" % i, "i32"
            yield "f%d.f1" % i, "i32"
        else:
            yield "f%d" % i, t


def value(t, i, c):
    v = VALUES[t]
    if t == "f16":
        return "(_Float16)%s" % v if c else "(%sf32 as f16)" % v
    if t[0] == "f":
        return "%s%s" % (v, "f" if c and t == "f32" else "") if c else "%s%s" % (v, t)
    return "%d%s" % (v + i, "L" if c and t == "i64" else "")


def fill(st, c):
    out = []
    for i, t in enumerate(STRUCTS[st]):
        if t == "P8":
            pair = value("i32", i, c), value("i32", i + 1, c)
            text = "{ %s, %s }" % pair if c else "P8 { f0: %s, f1: %s }" % pair
        else:
            text = value(t, i, c)
        out.append(text if c else "f%d: %s" % (i, text))
    return "%s{ %s }" % ("" if c else st + " ", ", ".join(out))


def checks(st, c, var):
    """Statements that return 0 when a field is wrong."""
    lits = []
    for i, t in enumerate(STRUCTS[st]):
        lits += [value("i32", i, c), value("i32", i + 1, c)] if t == "P8" else [value(t, i, c)]
    out = []
    for k, ((path, t), lit) in enumerate(zip(leaves(st, c), lits)):
        if c and t == "f16":
            out.append("{ _Float16 e = %s; if (*(unsigned short *)&%s.%s != *(unsigned short *)&e) return 0; }" % (lit, var, path))
        elif c:
            out.append("if (%s.%s != %s) return 0;" % (var, path, lit))
        elif t == "f16":
            out.append("let v%d = %s.%s; if (v%d as f32) != %sf32 { return 0; }" % (k, var, path, k, VALUES[t]))
        else:
            out.append("let v%d = %s.%s; if v%d != %s { return 0; }" % (k, var, path, k, lit))
    return " ".join(out) if c else "\n    ".join(out) + "\n   "


def packed_sources():
    c = ["#define P __attribute__((packed))", "typedef struct P { int f0, f1; } P8;", SYS_C]
    ax = ["module packed", "@derive(Copy)\n@repr(packed) struct P8 { f0: i32, f1: i32 }"]
    decl, body = ["fn pr(x: i64);"], []
    for st, fields in STRUCTS.items():
        attr = "" if st in REPR_C else "P "
        c.append("typedef struct %s{ %s } %s;" % (attr, " ".join("%s f%d;" % (CT.get(t, t), i) for i, t in enumerate(fields)), st))
        c.append("typedef struct P { unsigned char lo; %s s; unsigned char hi; } G%s;" % (st, st))
        # Argument and result, C side. `a` and `z` are the neighbours in the register sequence.
        c.append("long take_%s(long a, %s s, double d, long z) { %s return a == 11 && d == 3.5 && z == 22; }" % (st, st, checks(st, True, "s")))
        c.append("%s give_%s(void) { %s r = %s; return r; }" % (st, st, st, fill(st, True)))
        c.append("%s *edge_%s(void) { %s *p = (%s *)page_end() - 1; %s r = %s; *p = r; return p; }" % (st, st, st, st, st, fill(st, True)))
        c.append("extern long ax_take_%s(long a, %s s, double d, long z);\nextern %s ax_give_%s(void);" % (st, st, st, st))
        c.append("""long back_%s(void) {
    %s r = %s;
    if (!ax_take_%s(11, r, 3.5, 22)) return 0;
    volatile G%s g; g.lo = 0xA5; g.hi = 0x5A;
    *(%s *)&g.s = ax_give_%s();
    if (g.lo != 0xA5 || g.hi != 0x5A) return 0;
    %s t = *(%s *)&g.s;
    %s
    return 1;
}""" % (st, st, fill(st, True), st, st, st, st, st, st, checks(st, True, "t")))
        ax.append("@derive(Copy)\n%s struct %s { %s }" % ("@repr(C)" if st in REPR_C else "@repr(packed)", st,
                                            ", ".join("f%d: %s" % (i, t) for i, t in enumerate(fields))))
        ax.append("@repr(packed) struct G%s { lo: u8, s: %s, hi: u8 }" % (st, st))
        decl.append("fn take_%s(a: i64, s: %s, d: f64, z: i64) -> i64; fn give_%s() -> %s; fn edge_%s() -> *mut %s; fn back_%s() -> i64;"
                    % (st, st, st, st, st, st, st))
        ax.append('@no_mangle pub extern "C" fn ax_take_%s(a: i64, s: %s, d: f64, z: i64) -> i64 { %s if a == 11 && d == 3.5 && z == 22 { 1 } else { 0 } }'
                  % (st, st, checks(st, False, "s")))
        ax.append('@no_mangle pub extern "C" fn ax_give_%s() -> %s { %s }' % (st, st, fill(st, False)))
        ax.append("fn chk_%s(s: %s) -> i64 { %s 1 }" % (st, st, checks(st, False, "s")))
        ax.append("""fn guard_%s() -> i64 {
    let mut g = G%s { lo: 165u8, s: %s, hi: 90u8 };
    g.s = unsafe { give_%s() };
    let lo = g.lo;
    let hi = g.hi;
    if lo != 165u8 || hi != 90u8 { return 0; }
    let mut arr: [3]%s = [%s, %s, %s];
    arr[1] = unsafe { give_%s() };
    if chk_%s(arr[0]) + chk_%s(arr[1]) + chk_%s(arr[2]) != 3 { return 0; }
    chk_%s(g.s)
}""" % (st, st, fill(st, False), st, st, fill(st, False), fill(st, False), fill(st, False), st, st, st, st, st))
        body.append("        pr(take_%s(11, %s, 3.5, 22)); pr(guard_%s()); pr(back_%s());" % (st, fill(st, False), st, st))
        body.append("        let p_%s = edge_%s(); pr(take_%s(11, *p_%s, 3.5, 22)); *p_%s = give_%s(); pr(chk_%s(*p_%s));" % ((st,) * 8))
    ax.append('extern "C" {\n    %s\n}' % "\n    ".join(decl))
    ax.append("fn main() -> i32 {\n    unsafe {\n%s\n    }\n    0\n}" % "\n".join(body))
    return "\n".join(c) + "\n", "\n".join(ax) + "\n", "1 " * (5 * len(STRUCTS))


GET_AX = 'module get\nextern "C" { fn pr(x: i64); fn get() -> i64; }\nfn main() -> i32 { unsafe { pr(get()) }; 0 }\n'
GET_S = " .text\n .globl get\nget: mov $42, %eax\n ret\n"
CTOR = "constructors and destructors of C code are not run; call the function from `main`"
# name: (extension, source, texts of the diagnostic)
REFUSED = {
    "init_array": ("c", "static volatile long v; __attribute__((constructor)) static void f(void) { v = 1; }\nlong get(void) { return v; }\n", [CTOR, "`.init_array"]),
    "fini_array": ("s", GET_S + ' .section .fini_array,"aw",@fini_array\n .quad get\n', [CTOR, "`.fini_array`"]),
    "init_progbits": ("s", GET_S + ' .section .init_array.5,"aw",@progbits\n .quad get\n', [CTOR, "`.init_array.5`"]),
    "ctors": ("s", GET_S + ' .section .ctors,"aw",@progbits\n .quad get\n', [CTOR, "`.ctors`"]),
    "ctors_prio": ("s", GET_S + ' .section .ctors.65435,"aw",@progbits\n .quad get\n', [CTOR, "`.ctors.65435`"]),
    "init": ("s", GET_S + ' .section .init,"ax",@progbits\n call get\n', [CTOR, "`.init`"]),
    "ifunc": ("s", GET_S + " .globl pick\n .type pick, @gnu_indirect_function\npick: lea get(%rip), %rax\n ret\n", ["ifunc `pick`", "function pointer"]),
    "align": ("s", GET_S + " .data\n .balign 16384\n .quad 1\n", ["`.data`", "up to 8192"]),
    "huge_bss": ("s", GET_S + " .bss\n .skip 0x100000000\n", ["`.bss`", "4 GiB"]),
    "type": ("s", GET_S + ' .section odd,"a",@0x60000001\n .quad 1\n', ["`odd`", "type 1610612737"]),
}
# Accepted: a section that only looks like one of these, and the largest alignment and sections without a size.
ACCEPTED = {
    "init_name": GET_S + ' .section .init.text,"ax",@progbits\n nop\n',
    "init_empty": GET_S + ' .section .init_array,"aw",@init_array\n',
    "align_max": GET_S + " .data\n .balign 8192\n .quad 1\n",
}


def call(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "foreign_objects")
    os.makedirs(out, exist_ok=True)
    build = [compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux"]
    bad = []

    def path(name):
        return os.path.join(out, name)

    def cc(src, obj, flags=()):
        rc, text = call(["clang", "--target=x86_64-linux-gnu", "-c", "-w"] + list(flags) + [src, "-o", obj])
        if rc != 0:
            sys.stderr.write("FAIL: clang %s:\n%s\n" % (src, text))
            sys.exit(1)

    def link(what, args, exe, want):
        rc, text = call(build + args + ["-o", exe])
        if rc != 0:
            bad.append("%s: build: %s" % (what, text[:500]))
            return
        w = subprocess.run((["wsl.exe", "--exec"] if os.name == "nt" else []) + [q.to_wsl(exe)], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL)
        if w.returncode != 0 or w.stdout != want.encode():
            bad.append("%s: exit %d, got %r, want %r" % (what, w.returncode, w.stdout[:200], want))

    q.write(path("pr.c"), q.PR)
    q.clang(path("pr.c"), path("pr.o"))

    c, ax, want = packed_sources()
    q.write(path("packed.c"), c)
    q.write(path("packed.ax"), ax)
    for copt in ("-O0", "-O2"):
        cc(path("packed.c"), path("packed.o"), [copt, "-ffreestanding", "-fno-stack-protector", "-mf16c"])
        for opt in ("-O0", "-O1"):
            link("packed clang %s axiom %s" % (copt, opt), [opt, path("packed.ax"), path("pr.o"), path("packed.o")], path("packed" + opt), want)

    q.write(path("get.ax"), GET_AX)
    for name, (ext, text, texts) in REFUSED.items():
        src, obj = path("bad_%s.%s" % (name, ext)), path("bad_%s.o" % name)
        q.write(src, text)
        cc(src, obj, ["-O1", "-ffreestanding", "-fno-stack-protector"] if ext == "c" else [])
        rc, msg = call(build + [path("get.ax"), path("pr.o"), obj, "-o", path("bad")])
        if rc == 0 or any(t not in msg for t in ["AX_LINK_BAD_OBJECT", "bad_%s.o" % name] + texts):
            bad.append("%s: must be refused with %s, got rc=%d: %s" % (name, texts, rc, msg[:500]))
    for name, text in ACCEPTED.items():
        q.write(path(name + ".s"), text)
        cc(path(name + ".s"), path(name + ".o"))
        link(name, [path("get.ax"), path("pr.o"), path(name + ".o")], path(name), "42 ")

    # A member that the link does not need is not checked; one that it needs is.
    q.write(path("good.s"), GET_S)
    cc(path("good.s"), path("good.o"))
    q.write(path("other.s"), GET_S.replace("get", "other") + ' .section .init_array,"aw",@init_array\n .quad other\n')
    cc(path("other.s"), path("other.o"))
    lib = path("libmixed.a")
    if os.path.exists(lib):
        os.remove(lib)
    rc, text = call((["wsl.exe", "--exec"] if os.name == "nt" else []) + ["ar", "rcs"] + [q.to_wsl(p) for p in (lib, path("good.o"), path("other.o"))])
    if rc != 0:
        bad.append("ar: %s" % text[:300])
    link("unused member", [path("get.ax"), path("pr.o"), lib], path("unused"), "42 ")
    q.write(path("get2.ax"), GET_AX.replace("module get", "module get2").replace("get()", "other()"))
    rc, msg = call(build + [path("get2.ax"), path("pr.o"), lib, "-o", path("bad")])
    if rc == 0 or CTOR not in msg or "other.o" not in msg:
        bad.append("used member: must be refused, got rc=%d: %s" % (rc, msg[:500]))

    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS foreign_objects")


if __name__ == "__main__":
    main()
