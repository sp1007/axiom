#!/usr/bin/env python3
"""T528a QA adversarial cases for `@at` placement in freestanding images. Python 3 standard library only.

Usage: qa_image_adversarial_oracle.py <compiler> <tmp> <root> order|many|mixed|container|named|archive|lowfn|intaddr
"""

import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []
FREE = ["--profile", "freestanding"]


def check(ok, what, detail=""):
    if not ok:
        FAILS.append(what)
        print("FAIL: %s %s" % (what, detail))


def build(compiler, sources, out, extra):
    if os.path.exists(out):
        os.remove(out)
    cmd = [compiler, "build"] + sources + ["-o", out] + FREE + extra
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=600)
    return r.returncode, r.stdout + r.stderr


def fixture(name):
    return os.path.join(HERE, "fixtures", name)


def run_pe(path, want, what):
    if os.name != "nt":
        return
    try:
        code = subprocess.run([path], capture_output=True, timeout=60).returncode
    except OSError as e:
        check(False, what, "cannot load: %s" % e)
        return
    check(code == want, what, "exit %d, want %d" % (code, want))


def order(compiler, tmp):
    exe = os.path.join(tmp, "order.exe")
    rc, out = build(compiler, [fixture("qa_order.ax")], exe, [])
    check(rc == 0, "order PE", out)
    if rc == 0:
        run_pe(exe, 401, "order PE result")

    # Same pins below 4 GiB as a raw image: check the bytes at A - A_min.
    src = os.path.join(tmp, "qa_order_low.ax")
    with open(fixture("qa_order.ax"), encoding="utf-8") as f:
        text = f.read().replace("0x1_4", "0x0_0")
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    raw = os.path.join(tmp, "order.bin")
    rc, out = build(compiler, [src], raw, ["--format", "bin"])
    check(rc == 0, "order bin", out)
    if rc == 0:
        data = open(raw, "rb").read()
        base = 0x1000
        check(struct.unpack_from("<I", data, 0)[0] == 40, "lowest static at offset 0")
        table = struct.unpack_from("<QQ", data, 0x01002FF0 - base)
        check(table == (0x03001000, 0x01002000), "relocated static mut", str([hex(v) for v in table]))
        check(struct.unpack_from("<II", data, 0x01003000 - base) == (20, 30), "adjacent statics")

    # Items placed in a second module; --low-memory must agree byte for byte.
    sources = [fixture("qa_mm_main.ax"), fixture("qa_mm_hw.ax")]
    for name, extra in (("mm.exe", []), ("mm.bin", ["--format", "bin"])):
        a = os.path.join(tmp, name)
        b = os.path.join(tmp, "low_" + name)
        rc1, out1 = build(compiler, sources, a, extra)
        rc2, out2 = build(compiler, sources, b, extra + ["--low-memory"])
        check(rc1 == 0 and rc2 == 0, "two modules " + name, out1 + out2)
        if rc1 == 0 and rc2 == 0:
            check(open(a, "rb").read() == open(b, "rb").read(), "--low-memory agrees " + name)
            if name == "mm.exe":
                run_pe(a, 58, "two modules result")


def many(compiler, tmp):
    """Pinned page ranges around the header-page and section-count limits: every image that links must load and run,
    otherwise the link reports `AX_LINK_AT_UNPLACEABLE` (ADR-0065 D2)."""
    for first_rva, step, counts in ((0x1000000, 0x10000, (95,)), (0x1000, 0x1000, range(89, 96)),
                                    (0x2000, 0x1000, range(89, 96))):
        for n in counts:
            lines = ["module qa_many_pins", ""]
            for i in range(n):
                lines += ["@at(%#x)" % (0x140000000 + first_rva + i * step), "unsafe fn f%d() -> u32 {" % i,
                          "    1u32", "}", ""]
            lines += ["@entry", "pub fn _start() -> i32 {", "    let mut s: u32 = 0u32;", "    unsafe {"]
            lines += ["        s = s + f%d();" % i for i in range(n)]
            lines += ["    }", "    s as i32", "}", ""]
            src = os.path.join(tmp, "qa_many_pins.ax")
            with open(src, "w", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines))
            exe = os.path.join(tmp, "many_%x_%d.exe" % (first_rva, n))
            rc, out = build(compiler, [src], exe, [])
            what = "%d pins from RVA %#x" % (n, first_rva)
            if rc == 0:
                run_pe(exe, n, what)
            else:
                check("AX_LINK_AT_UNPLACEABLE" in out, what + " diagnostic", out)


def mixed(compiler, tmp):
    """Pins together with ordinary `@section` items, on both sides of both header-size steps (94/95 and 196/197 sections).
    The program checks every value itself (exit 97); a rejected layout must have its first pin under the section table."""
    kinds = ("fn", "static", "static mut")

    def source(total, first_rva):
        # `.text` and `.rdata`, three pins (one hole of one page, one large hole), the rest ordinary one-item sections.
        pins = [(first_rva, 0), (first_rva + 0x2000, 2), (first_rva + 0x4000010, 1)]
        items = [("@at(%#x)" % (0x140000000 + rva), "unsafe ", k) for (rva, k) in pins]
        items += [('@section(".q%d")' % i, "", i % 3) for i in range(total - 2 - len(pins))]
        lines = ["module qa_mixed", ""]
        checks = []
        for i, (attr, qual, k) in enumerate(items):
            if k == 0:
                lines += [attr, "%sfn it%d() -> u32 {" % (qual, i), "    %du32" % (1000 + i), "}", ""]
            else:
                lines += [attr, "%s%s it%d: [3]u32 = [%du32; 3];" % (qual, kinds[k], i, 1000 + i), ""]
            checks.append("it%d%s != %du32" % (i, "()" if k == 0 else "[2]", 1000 + i))
        lines += ["@entry", "pub fn _start() -> i32 {", "    unsafe {"]
        for c in checks:
            lines += ["        if %s {" % c, "            return 1i32;", "        }"]
        lines += ["    }", "    97i32", "}", ""]
        return "\n".join(lines)

    for total, lowest in ((94, 0x1000), (95, 0x2000), (196, 0x2000), (197, 0x3000)):
        for first_rva in (0x1000, 0x2000, 0x3000):
            src = os.path.join(tmp, "qa_mixed.ax")
            with open(src, "w", encoding="utf-8", newline="\n") as f:
                f.write(source(total, first_rva))
            exe = os.path.join(tmp, "mixed.exe")
            rc, out = build(compiler, [src], exe, [])
            what = "%d sections, first pin at RVA %#x" % (total, first_rva)
            check((rc == 0) == (first_rva >= lowest), what + " accepted or rejected as required", out)
            if rc == 0:
                run_pe(exe, 97, what)
            else:
                check("AX_LINK_AT_UNPLACEABLE" in out and not os.path.exists(exe), what + " diagnostic", out)


HIGH_OVERLAY = """module qa_high_overlay

@at(0x7_0000_0000)
unsafe static REG: u32;

@export("getv")
pub extern "C" fn getv() -> u32 {
    unsafe {
        REG
    }
}
"""

LOAD_DLL = """import ctypes, sys
k = ctypes.windll.kernel32
k.VirtualAlloc.restype = ctypes.c_void_p
k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_uint]
assert k.VirtualAlloc(0x700000000, 4096, 0x3000, 4) == 0x700000000
ctypes.c_uint32.from_address(0x700000000).value = 1234
print(ctypes.CDLL(sys.argv[1]).getv())
"""


def container(compiler, tmp):
    """Addresses of 4 GiB or more in the other artifact kinds."""
    src = os.path.join(tmp, "qa_high_overlay.ax")
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write(HIGH_OVERLAY)
    placed = os.path.join(tmp, "qa_high_placed.ax")
    with open(placed, "w", encoding="utf-8", newline="\n") as f:
        f.write(HIGH_OVERLAY.replace("static REG: u32;", "static REG: u32 = 5u32;"))

    # A failing build always says why (SPEC-55 AXS-ADR-022 item 3).
    for what, path in (("overlay", src), ("placed static", placed)):
        for kind in (["--kind", "lib"], ["--emit", "obj"]):
            dst = os.path.join(tmp, "high.out")
            rc, out = build(compiler, [path], dst, kind)
            if rc != 0 or what != "overlay":
                check(rc != 0 and "AX_LINK_AT_UNPLACEABLE" in out, "%s above 4 GiB with %s has a diagnostic" % (what, " ".join(kind)),
                      "rc=%d output=%r" % (rc, out))

    # ADR-0065 D2: an overlay needs no room in a PE image, so a DLL may use one at any address.
    dll = os.path.join(tmp, "high.dll")
    rc, out = build(compiler, [src], dll, ["--kind", "dll"])
    check(rc == 0, "overlay above 4 GiB in a DLL", out)
    if rc == 0 and os.name == "nt":
        r = subprocess.run([sys.executable, "-c", LOAD_DLL, dll], capture_output=True, text=True, timeout=60)
        check(r.stdout.strip() == "1234", "DLL reads the overlay", r.stdout + r.stderr)


NAMED_OVERLAY = """module qa_named_overlay

extern "C" {
    fn overlay_addr() -> u64;
}

@at(%#x)
@no_mangle
unsafe static REG: u32;

@export("getv")
pub extern "C" fn getv() -> u64 {
    unsafe {
        overlay_addr()
    }
}
"""


def named(compiler, tmp):
    """An extra object names the overlay through a 64-bit absolute relocation. It must get the declared address (SPEC-55
    AXS-ADR-023 item 1: a relocation to an absolute symbol resolves to exactly A) or the build must say that the address does
    not fit (ADR-0065 D8, D3)."""
    asm = os.path.join(tmp, "named.s")
    obj = os.path.join(tmp, "named.obj")
    with open(asm, "w", encoding="ascii", newline="\n") as f:
        f.write(".text\n.globl overlay_addr\noverlay_addr:\n    movabs $REG, %rax\n    ret\n")
    subprocess.run(["as", asm, "-o", obj], check=True, timeout=60)
    src = os.path.join(tmp, "qa_named_overlay.ax")
    load = "import ctypes, sys\nf = ctypes.CDLL(sys.argv[1]).getv\nf.restype = ctypes.c_uint64\nprint(hex(f()))\n"
    entry = "\n@entry\npub fn _start() -> i32 {\n    if getv() == %#xu64 {\n        97i32\n    } else {\n        1i32\n    }\n}\n"
    for addr in (0x20000000, 0x700000000):
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(NAMED_OVERLAY % addr)
        dll = os.path.join(tmp, "named.dll")
        rc, out = build(compiler, [src, obj], dll, ["--kind", "dll"])
        what = "DLL with an object that names the overlay at %#x" % addr
        if rc != 0:
            check(addr >= 1 << 32 and "AX_LINK_AT_UNPLACEABLE" in out and not os.path.exists(dll), what + " diagnostic", out)
        elif os.name == "nt":
            r = subprocess.run([sys.executable, "-c", load, dll], capture_output=True, text=True, timeout=60)
            check(r.stdout.strip() == hex(addr), what + " gets its address", r.stdout + r.stderr[-200:])

        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(NAMED_OVERLAY % addr + entry % addr)
        exe = os.path.join(tmp, "named.exe")
        rc, out = build(compiler, [src, obj], exe, [])
        check(rc == 0, "executable with an object that names the overlay at %#x" % addr, out)
        if rc == 0:
            run_pe(exe, 97, "executable gets the overlay address %#x" % addr)


def archive(compiler, tmp):
    """An overlay named only by an archive member (F6, F7): the member that is linked gets the declared address or
    AX_LINK_AT_UNPLACEABLE, a member that is not linked changes nothing, and a symbol that nothing defines keeps its own
    diagnostic beside a wide overlay."""
    def lib(name, members):
        objs = []
        for i, text in enumerate(members):
            asm = os.path.join(tmp, "%s%d.s" % (name, i))
            with open(asm, "w", encoding="ascii", newline="\n") as f:
                f.write(text)
            subprocess.run(["as", asm, "-o", asm + ".obj"], check=True, timeout=60)
            objs.append(asm + ".obj")
        out = os.path.join(tmp, name + ".lib")
        subprocess.run(["ar", "rcs", out] + objs, check=True, timeout=60)
        return out

    body = ".text\n.globl %s\n%s:\n    movabs $%s, %%rax\n    ret\n"
    used = lib("used", [body % ("overlay_addr", "overlay_addr", "REG")])
    unused = lib("unused", [body % ("overlay_addr", "overlay_addr", "9"), body % ("other", "other", "REG")])
    undefined = lib("undefined", [body % ("overlay_addr", "overlay_addr", "NOWHERE")])
    src = os.path.join(tmp, "qa_named_overlay.ax")
    dll = os.path.join(tmp, "archive.dll")
    load = "import ctypes, sys\nf = ctypes.CDLL(sys.argv[1]).getv\nf.restype = ctypes.c_uint64\nprint(hex(f()))\n"
    for addr in (0x20000000, 0x700000000):
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(NAMED_OVERLAY % addr)
        for what, inp, want in (("used", used, addr), ("unused", unused, 9), ("undefined", undefined, None)):
            if os.path.exists(dll):
                os.remove(dll)
            rc, out = build(compiler, [src, inp], dll, ["--kind", "dll"])
            what = "%s archive member, overlay at %#x" % (what, addr)
            code = "AX_LINK_UNDEFINED_SYMBOL" if want is None else "AX_LINK_AT_UNPLACEABLE" if want >= 1 << 32 else None
            if code:
                check(rc != 0 and code in out and not os.path.exists(dll), what + " gives " + code, out)
                continue
            check(rc == 0, what + " builds", out)
            if rc == 0 and os.name == "nt":
                r = subprocess.run([sys.executable, "-c", load, dll], capture_output=True, text=True, timeout=60)
                check(r.stdout.strip() == hex(want), what + " value", r.stdout + r.stderr[-200:])


def lowfn(compiler, tmp):
    raw = os.path.join(tmp, "low.bin")
    rc, out = build(compiler, [fixture("qa_low_addr_fn.ax")], raw, ["--format", "bin"])
    check(rc == 0, "unreferenced handler at 0x1000", out)
    if rc == 0:
        data = open(raw, "rb").read()
        # `mov`-immediate 40 is the body of the handler; it is the lowest item, so it starts the image.
        check(struct.pack("<I", 40) in data[:0x48], "handler body at offset 0 of the image", "len %d" % len(data))


def intaddr(compiler, tmp):
    """T528b: a placed, unreferenced `fn` whose address decodes as an intrinsic code (also after truncation to 32 bits)
    is in the image. A marker static 0x40 below it fixes the image start, so the body must sit at offset 0x40."""
    low = (0x100, 0x800, 0x1000, 0x1001, 0x1008, 0x1100, 0x1800, 0x2000, 0x2100, 0x3000, 0x3100)
    high = (0x100001000, 0x700002000, 0xFFFF800000001000)
    for addr in low + high:
        name = "int_addr_%x" % addr
        src = os.path.join(tmp, name + ".ax")
        lines = [
            "module qa_int_addr",
            "",
            "@at(0x%x)" % (addr - 0x40),
            "unsafe static mut MARK: u8 = 0xA5u8;",
            "",
            "@at(0x%x)" % addr,
            "pub unsafe fn reset_handler() -> u32 {",
            "    0x5A17C0DEu32",
            "}",
            "",
            "@entry",
            "pub fn _start() -> i32 {",
            "    3i32",
            "}",
        ]
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        raw = os.path.join(tmp, name + ".bin")
        rc, out = build(compiler, [src], raw, ["--format", "bin"])
        check(rc == 0, name + " build", out)
        if rc == 0:
            data = open(raw, "rb").read()
            at = data.find(struct.pack("<I", 0x5A17C0DE))
            check(data[:1] == b"\xa5", name + " image start", "len %d" % len(data))
            check(0x40 <= at < 0x88, name + " handler body at its address", "offset %d, len %d" % (at, len(data)))


def main():
    compiler = os.path.abspath(sys.argv[1])
    tmp = os.path.abspath(sys.argv[2])
    os.makedirs(tmp, exist_ok=True)
    case = sys.argv[4]
    {"order": order, "many": many, "mixed": mixed, "container": container, "named": named, "archive": archive, "lowfn": lowfn, "intaddr": intaddr}[case](compiler, tmp)
    if FAILS:
        print("QA-FIXED-IMAGE %s failed: %d" % (case, len(FAILS)))
        return 1
    print("QA-FIXED-IMAGE %s ok" % case)
    return 0


if __name__ == "__main__":
    sys.exit(main())
