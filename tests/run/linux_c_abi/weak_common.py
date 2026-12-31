"""T066e: weak and common symbols on Linux (AXS-ELFS-036), and the diagnostics around them.

usage: weak_common.py <compiler> <root> <tmp>
Clang objects at -O0 and -O1, linked by Axiom at -O0 and -O1 and, for the core cases, by GNU ld from the
same objects; every run must print the exact values below.
"""
import os
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qa_sysv_edge as q  # noqa: E402

GET_AX = 'module get\nextern "C" { fn pr(x: i64); fn get() -> i64; fn via() -> i64; }\n' \
         'fn main() -> i32 { unsafe { pr(get()); pr(via()) }; 0 }\n'
RD_AX = 'module rdmain\nextern "C" { fn pr(x: i64); fn rd() -> i64; }\n' \
        'fn main() -> i32 { unsafe { pr(rd()) }; 0 }\n'
COMMON_AX = 'module cmain\nextern "C" { fn pr(x: i64); fn rd() -> i64; fn rd2() -> i64; fn wr(); }\n' \
            'fn main() -> i32 { unsafe { pr(rd()); wr(); pr(rd()); pr(rd2()) }; 0 }\n'
CHECK_AX = 'module wmain\nextern "C" { fn pr(x: i64); fn check() -> i64; }\n' \
           'fn main() -> i32 { unsafe { pr(check()) }; 0 }\n'

C_SOURCES = {
    "weak1": "__attribute__((weak)) long get(void) { return 1; }\nlong via(void) { return get(); }\n",
    "weak3": "__attribute__((weak)) long get(void) { return 3; }\n",
    "strong": "long get(void) { return 2; }\n",
    "common1": "long buf[13];\n__attribute__((aligned(64))) char big[100];\n"
               "long rd(void) { return buf[12] + big[99]; }\nvoid wr(void) { buf[12] = 7; big[99] = 3; }\n",
    "common2": "long buf[2];\nchar big[10];\nlong rd2(void) { return buf[12] + big[99]; }\n",
    "weakbuf": "__attribute__((weak)) long buf[13] = {0,0,0,0,0,0,0,0,0,0,0,0,5};\n",
    "strongbuf": "long buf[13] = {0,0,0,0,0,0,0,0,0,0,0,0,19};\n",
    "weakbuf_rd": "__attribute__((weak)) long buf[13] = {0,0,0,0,0,0,0,0,0,0,0,0,5};\n"
                  "long rd(void) { return 99; }\n",
    "usebuf": "extern long buf[13];\nlong get(void) { return buf[12]; }\nlong via(void) { return get(); }\n",
    "weakundef": "__attribute__((weak)) extern long extvar;\n__attribute__((weak)) extern long extfn(void);\n"
                 "long check(void) { return (&extvar == 0 && &extfn == 0) ? 7 : 9; }\n",
    "extdefs": "long extvar = 1;\nlong extfn(void) { return 1; }\n",
    "undef": "extern long missing(void);\nlong get(void) { return missing(); }\nlong via(void) { return get(); }\n",
    "prof": "long get(void) { return 5; }\nlong via(void) { return get(); }\n",
    "start": "void pr(long);\nlong get(void);\nlong via(void);\n"
             "void _start(void) { pr(get()); pr(via()); __asm__ volatile(\"syscall\" :: \"a\"(60L), \"D\"(0L)); }\n",
    "startrd": "void pr(long);\nlong rd(void);\n"
               "void _start(void) { pr(rd()); __asm__ volatile(\"syscall\" :: \"a\"(60L), \"D\"(0L)); }\n",
}
NOTE_S = " .text\n .globl get\nget: mov noteval(%rip), %rax\n ret\n .globl via\nvia: jmp get\n" \
         " .section .note.mine,\"a\",@note\n .globl noteval\nnoteval: .quad 123\n"
NOTE_SEC_S = " .text\n .globl get\nget: lea .note.mine(%rip), %rax\n mov (%rax), %rax\n ret\n" \
             " .globl via\nvia: jmp get\n .section .note.mine,\"a\",@note\n .quad 123\n"


def call(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "weak_common")
    os.makedirs(out, exist_ok=True)
    build = [compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-linux"]
    bad = []

    def path(name):
        return os.path.join(out, name)

    def cc(src, obj, flags=()):
        rc, text = call(["clang", "--target=x86_64-linux-gnu", "-c", "-w", "-ffreestanding",
                         "-fno-stack-protector"] + list(flags) + [src, "-o", obj])
        if rc != 0:
            sys.stderr.write("FAIL: clang %s:\n%s\n" % (src, text))
            sys.exit(1)

    def run(exe, want, what):
        w = subprocess.run((["wsl.exe", "--exec"] if os.name == "nt" else []) + [q.to_wsl(exe)],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if w.returncode != 0 or w.stdout != want.encode():
            bad.append("%s: exit %d, got %r, want %r" % (what, w.returncode, w.stdout[:200], want))

    def link(what, ax, objs, want, opts=("-O0", "-O1")):
        for opt in opts:
            exe = path("prog")
            rc, text = call(build + [opt, ax, path("pr.o")] + objs + ["-o", exe])
            if rc != 0:
                bad.append("%s axiom %s: build: %s" % (what, opt, text[:500]))
            else:
                run(exe, want, "%s axiom %s" % (what, opt))

    def gnu_ld(what, start_obj, objs, want):
        exe = path("ldprog")
        rc, text = q.on_linux(["ld", "-o", q.to_wsl(exe), q.to_wsl(start_obj), q.to_wsl(path("pr.o"))] +
                              [q.to_wsl(o) for o in objs]).returncode, ""
        if rc != 0:
            bad.append("%s: GNU ld failed" % what)
        else:
            run(exe, want, "%s GNU ld" % what)

    def archive(name, objs):
        lib = path(name)
        if os.path.exists(lib):
            os.remove(lib)
        rc, text = call((["wsl.exe", "--exec"] if os.name == "nt" else []) +
                        ["ar", "rcs"] + [q.to_wsl(p) for p in [lib] + objs])
        if rc != 0:
            bad.append("ar %s: %s" % (name, text[:300]))
        return lib

    q.write(path("pr.c"), q.PR)
    for name, ax in (("get", GET_AX), ("rdmain", RD_AX), ("cmain", COMMON_AX), ("wmain", CHECK_AX)):
        q.write(path(name + ".ax"), ax)
    for name, src in C_SOURCES.items():
        q.write(path(name + ".c"), src)

    for copt in ("-O0", "-O1"):
        cc(path("pr.c"), path("pr.o"), [copt])
        obj = {}
        for name in C_SOURCES:
            obj[name] = path(name + ".o")
            cc(path(name + ".c"), obj[name], [copt, "-fcommon"])
        tag = "clang %s" % copt
        # Strong beats weak in both orders; the weak object's own getter binds to the winner.
        link(tag + " weak+strong", path("get.ax"), [obj["weak1"], obj["strong"]], "2 2 ")
        link(tag + " strong+weak", path("get.ax"), [obj["strong"], obj["weak1"]], "2 2 ")
        # First weak definition wins.
        link(tag + " weak1+weak3", path("get.ax"), [obj["weak1"], obj["weak3"]], "1 1 ")
        link(tag + " weak3+weak1", path("get.ax"), [obj["weak3"], obj["weak1"]], "3 3 ")
        # Undefined weak is address 0, and does not pull an archive member that defines it.
        link(tag + " weak undef", path("wmain.ax"), [obj["weakundef"]], "7 ")
        link(tag + " weak undef + archive", path("wmain.ax"),
             [obj["weakundef"], archive("libext.a", [obj["extdefs"]])], "7 ")
        # Commons merge to the largest size/alignment, zeroed and writable, in both orders.
        link(tag + " common merge", path("cmain.ax"), [obj["common1"], obj["common2"]], "0 10 10 ")
        link(tag + " common merge rev", path("cmain.ax"), [obj["common2"], obj["common1"]], "0 10 10 ")
        # A common beats a weak definition; a strong definition beats a common. Both orders.
        link(tag + " common+weakbuf", path("rdmain.ax"), [obj["common1"], obj["weakbuf"]], "0 ")
        link(tag + " weakbuf+common", path("rdmain.ax"), [obj["weakbuf"], obj["common1"]], "0 ")
        link(tag + " common+strongbuf", path("rdmain.ax"), [obj["common1"], obj["strongbuf"]], "19 ")
        link(tag + " strongbuf+common", path("rdmain.ax"), [obj["strongbuf"], obj["common1"]], "19 ")
        # Archive extraction: weak definition pulls nothing, common pulls only a strong definition,
        # an undefined strong reference pulls a weak or a common definition.
        link(tag + " weak + archive strong", path("get.ax"),
             [obj["weak1"], archive("libstrong.a", [obj["strong"]])], "1 1 ")
        link(tag + " common + archive strong", path("rdmain.ax"),
             [obj["common1"], archive("libstrongbuf.a", [obj["strongbuf"]])], "19 ")
        link(tag + " common + archive weak", path("rdmain.ax"),
             [obj["common1"], archive("libweakbuf.a", [obj["weakbuf_rd"]])], "0 ")
        link(tag + " undef + archive weak", path("get.ax"),
             [obj["usebuf"], archive("libweakbuf2.a", [obj["weakbuf"]])], "5 5 ")
        link(tag + " undef + archive common", path("get.ax"),
             [obj["usebuf"], archive("libcommon2.a", [obj["common2"]])], "0 0 ")
        if copt == "-O1":
            gnu_ld("weak+strong", obj["start"], [obj["weak1"], obj["strong"]], "2 2 ")
            gnu_ld("weak1+weak3", obj["start"], [obj["weak1"], obj["weak3"]], "1 1 ")
            gnu_ld("weak + archive strong", obj["start"],
                   [obj["weak1"], archive("libstrong.a", [obj["strong"]])], "1 1 ")
            gnu_ld("common+strongbuf", obj["startrd"], [obj["common1"], obj["strongbuf"]], "19 ")
            gnu_ld("common + archive strong", obj["startrd"],
                   [obj["common1"], archive("libstrongbuf.a", [obj["strongbuf"]])], "19 ")
            gnu_ld("common + archive weak", obj["startrd"],
                   [obj["common1"], archive("libweakbuf.a", [obj["weakbuf_rd"]])], "0 ")

    # Duplicate strong and undefined strong stay errors, with the exact messages.
    cc(path("pr.c"), path("pr.o"), ["-O1"])
    cc(path("strong.c"), path("strong.o"), ["-O1"])
    cc(path("undef.c"), path("undef.o"), ["-O1"])
    rc, msg = call(build + [path("get.ax"), path("pr.o"), path("strong.o"), path("strong.o"), "-o", path("bad")])
    if rc == 0 or "AX_LINK_DUPLICATE_SYMBOL" not in msg or "duplicate symbol: get" not in msg:
        bad.append("duplicate strong: rc=%d: %s" % (rc, msg[:500]))
    rc, msg = call(build + [path("get.ax"), path("pr.o"), path("undef.o"), "-o", path("bad")])
    if rc == 0 or "AX_LINK_UNDEFINED_SYMBOL" not in msg or "missing" not in msg:
        bad.append("undefined strong: rc=%d: %s" % (rc, msg[:500]))

    # Relocation type 24 (R_X86_64_PC64): the advice names the options that create it, and removing them links.
    for name, flags in (("prof", ["-fprofile-instr-generate"]),
                        ("xray", ["-fxray-instrument", "-fxray-instruction-threshold=1"])):
        obj = path(name + ".o")
        cc(path("prof.c"), obj, ["-O1"] + flags)
        rc, msg = call(build + [path("get.ax"), path("pr.o"), obj, "-o", path("bad")])
        want = "object file `%s` uses ELF relocation type 24 (R_X86_64_PC64), which this linker does not " \
               "support; remove -fprofile-instr-generate or -fxray-instrument" % obj
        if rc == 0 or "AX_LINK_BAD_OBJECT" not in msg or want not in msg or "-mcmodel=small" in msg:
            bad.append("%s reloc 24: rc=%d: %s" % (name, rc, msg[:500]))
    cc(path("prof.c"), path("prof.o"), ["-O1", "-fcf-protection=full"])
    link("prof without the flag (unreferenced .note.gnu.property)", path("get.ax"), [path("prof.o")], "5 5 ")

    # A relocation against a symbol in a loaded SHT_NOTE section is refused, naming the symbol (or the
    # section and symbol index) and the file.
    for name, src, want in (
            ("note", NOTE_S, "references the symbol `noteval` in a loaded SHT_NOTE section, which this linker "
                             "does not support; move the data to `.rodata` or remove the reference"),
            ("note_sec", NOTE_SEC_S, "references the section `.note.mine` (symbol index 1) in a loaded "
                                     "SHT_NOTE section, which this linker does not support; move the data to "
                                     "`.rodata` or remove the reference")):
        q.write(path(name + ".s"), src)
        obj = path(name + ".o")
        cc(path(name + ".s"), obj)
        rc, msg = call(build + [path("get.ax"), path("pr.o"), obj, "-o", path("bad")])
        if rc == 0 or "AX_LINK_BAD_OBJECT" not in msg or ("object file `%s` " % obj) not in msg or want not in msg:
            bad.append("%s: rc=%d: %s" % (name, rc, msg[:500]))

    # Common validation, on hand-patched copies of a -fcommon object: local, alignment, size.
    cc(path("common1.c"), path("common1.o"), ["-O1", "-fcommon"])
    base = open(path("common1.o"), "rb").read()
    shoff, = struct.unpack_from("<Q", base, 40)
    shnum, = struct.unpack_from("<H", base, 60)
    buf_sym = None
    for i in range(shnum):
        h = shoff + i * 64
        if struct.unpack_from("<I", base, h + 4)[0] != 2:  # SHT_SYMTAB
            continue
        sym_off, sym_size = struct.unpack_from("<QQ", base, h + 24)
        str_h = shoff + struct.unpack_from("<I", base, h + 40)[0] * 64
        str_off, = struct.unpack_from("<Q", base, str_h + 24)
        for j in range(sym_size // 24):
            so = sym_off + j * 24
            name_off, = struct.unpack_from("<I", base, so)
            end = base.index(b"\0", str_off + name_off)
            if base[str_off + name_off:end] == b"buf":
                buf_sym = so
    if buf_sym is None:
        bad.append("common validation: no buf symbol in common1.o")
    else:
        variants = (
            ("local", lambda d: d.__setitem__(buf_sym + 4, d[buf_sym + 4] & 0x0F),
             "has the common symbol `buf`, which is local; a common symbol must be global or weak"),
            ("align3", lambda d: struct.pack_into("<Q", d, buf_sym + 8, 3),
             "has the common symbol `buf` with alignment 3; use a power of two up to 8192"),
            ("align16384", lambda d: struct.pack_into("<Q", d, buf_sym + 8, 16384),
             "has the common symbol `buf` with alignment 16384; use a power of two up to 8192"),
            ("size0", lambda d: struct.pack_into("<Q", d, buf_sym + 16, 0),
             "has the common symbol `buf` with size 0; a common symbol needs a size from 1 to 4294967295 bytes"),
            ("sizebig", lambda d: struct.pack_into("<Q", d, buf_sym + 16, 0x100000000),
             "has the common symbol `buf` with size 4294967296; a common symbol needs a size from 1 to "
             "4294967295 bytes"),
        )
        for name, patch, want in variants:
            data = bytearray(base)
            patch(data)
            obj = path("badcommon_%s.o" % name)
            with open(obj, "wb") as f:
                f.write(data)
            rc, msg = call(build + [path("rdmain.ax"), path("pr.o"), obj, "-o", path("bad")])
            if rc == 0 or "AX_LINK_BAD_OBJECT" not in msg or ("object file `%s` " % obj) not in msg or want not in msg:
                bad.append("common %s: rc=%d: %s" % (name, rc, msg[:500]))

    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS weak_common")


if __name__ == "__main__":
    main()
