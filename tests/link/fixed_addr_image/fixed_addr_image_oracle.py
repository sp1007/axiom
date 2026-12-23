#!/usr/bin/env python3
"""T528a: `@at` / `@addr` items of a freestanding build, from `.ax` source through the CLI.

Checks: `--emit obj` pinned sections and absolute overlay symbols (GNU objdump), `--format bin` bytes, PE placement at
`A - ImageBase` (the image is also executed), and the negative diagnostics. Python 3 standard library only.
Usage: fixed_addr_image_oracle.py <compiler> <tmp> <root>
"""

import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(ok, what, detail=""):
    if not ok:
        FAILS.append(what)
        print("FAIL: %s %s" % (what, detail))


def build(compiler, src, out, extra):
    if os.path.exists(out):
        os.remove(out)
    cmd = [compiler, "build", os.path.join(HERE, "fixtures", src), "-o", out] + extra
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=600)
    return r.returncode, r.stdout + r.stderr


def objdump(tool, args, path):
    r = subprocess.run([tool] + args + [path], capture_output=True, text=True, errors="replace", timeout=120)
    check(r.returncode == 0, "objdump %s %s" % (" ".join(args), path), r.stderr)
    return r.stdout


def sections(dump):
    """name -> (size, vma) from `objdump -h`."""
    res = {}
    for m in re.finditer(r"^\s*\d+\s+(\S+)\s+([0-9a-f]{8})\s+([0-9a-f]+)\s", dump, re.M):
        res[m.group(1)] = (int(m.group(2), 16), int(m.group(3), 16))
    return res


def at_section(secs, prefix, name):
    for key, val in secs.items():
        if key.startswith(prefix) and key.endswith(name):
            return val
    return None


def align_up(v, a):
    return (v + a - 1) // a * a


IMAGE_BASE = 0x140000000
IMAGE_LIMIT = 0x77000000  # largest SizeOfImage the Windows loader maps


def first_rva(count):
    """First page after the smallest file-aligned header block of a PE32+ image with `count` sections."""
    return align_up(align_up(328 + 40 * count, 0x200), 0x1000)


def loads(path):
    """Exit code of the image, or None when Windows refuses to load it."""
    try:
        return subprocess.run([path], capture_output=True, timeout=60).returncode
    except OSError:
        return None


def loader_probe(tmp):
    """The placement limits used below, measured on hand-made images that do not come from the linker under test."""
    def probe(count, rva, image_size=None):
        end = rva + count * 0x1000 if image_size is None else image_size
        head = align_up(328 + 40 * count, 0x200)
        blob = b"MZ" + bytes(58) + struct.pack("<I", 64) + b"PE\0\0"
        blob += struct.pack("<HHIIIHH", 0x8664, count, 0, 0, 0, 240, 0x222)
        blob += struct.pack("<HBBIIIII", 0x20B, 0, 0, 0x200, 0, 0, rva, rva)
        blob += struct.pack("<QIIHHHHHHIIIIHHQQQQII", IMAGE_BASE, 0x1000, 0x200, 6, 0, 0, 0, 6, 0, 0, end, head, 0, 3, 0x100,
                            1 << 20, 4096, 1 << 20, 4096, 0, 16) + bytes(128)
        for i in range(count):
            at = rva + i * 0x1000
            size = end - at if i == count - 1 else 0x1000
            blob += struct.pack("<8sIIIIIIHHI", b"s", size, at, 0x200, head, 0, 0, 0, 0, 0x60000020)
        blob += bytes(head - len(blob)) + (b"\xb8\x2a\0\0\0\xc3").ljust(0x200, b"\0")
        path = os.path.join(tmp, "probe.exe")
        with open(path, "wb") as f:
            f.write(blob)
        return loads(path) == 42

    for count, edge in ((94, 0x1000), (95, 0x2000), (196, 0x2000), (197, 0x3000)):
        check(first_rva(count) == edge and probe(count, edge), "loader takes %d sections from RVA %#x" % (count, edge))
        for other in (edge - 0x1000, edge + 0x1000):
            if other:
                check(not probe(count, other), "loader refuses %d sections from RVA %#x" % (count, other))
    check(probe(1, 0x1000, IMAGE_LIMIT), "loader takes SizeOfImage %#x" % IMAGE_LIMIT)
    check(not probe(1, 0x1000, IMAGE_LIMIT + 0x1000), "loader refuses SizeOfImage above %#x" % IMAGE_LIMIT)


def pe_layout(path, what):
    """Checks the loader invariant on the file; returns [(name, rva)] of the section table and whether SizeOfHeaders is padded."""
    with open(path, "rb") as f:
        data = f.read()
    count, = struct.unpack_from("<H", data, 70)
    image, head = struct.unpack_from("<II", data, 144)
    secs = []
    nxt = align_up(head, 0x1000)
    ok = head >= 328 + 40 * count and head % 0x200 == 0 and head <= len(data)
    for i in range(count):
        name, size, rva, raw, ptr = struct.unpack_from("<8sIIII", data, 328 + 40 * i)
        ok = ok and size > 0 and rva == nxt and (raw == 0 or (ptr >= head and ptr + raw <= len(data)))
        nxt = rva + align_up(size, 0x1000)
        secs.append((name.rstrip(b"\0").decode("ascii", "replace"), rva))
    check(ok and image == nxt and image <= IMAGE_LIMIT, what + " satisfies the loader invariant",
          "%d sections, SizeOfHeaders %#x, SizeOfImage %#x" % (count, head, image))
    return secs, head > align_up(328 + 40 * count, 0x200)


def pins_source(rvas, variant):
    """Placed functions at `rvas`, called by `_start`, which returns their number. Variant "entry": `_start` is placed too, in the
    page after the last of them. Variant "large": `.text` and `.rdata` take several pages, so neither fits a one-page hole."""
    pinned_entry = variant == "entry"
    lines = ["module t528a_pins", ""]
    for i, rva in enumerate(rvas):
        lines += ["@at(%#x)" % (IMAGE_BASE + rva), "unsafe fn f%d() -> u32 {" % i, "    1u32", "}", ""]
    if variant == "large":
        lines += ["static TABLE: [2048]u32 = [5u32; 2048];", "", "fn large(x: u32) -> u32 {", "    let mut y: u32 = x;"]
        lines += ["    y = (y ^ %du32) + (x & %du32);" % (i * 7919 % 65536, i) for i in range(400)]
        lines += ["    y + TABLE[(x & 7u32) as usize]", "}", ""]
    lines += ["@at(%#x)" % (IMAGE_BASE + rvas[-1] + 0x1000)] if pinned_entry else []
    lines += ["@entry", "pub unsafe fn _start() -> i32 {" if pinned_entry else "pub fn _start() -> i32 {", "    let mut s: u32 = 0u32;", "    unsafe {"]
    lines += ["        s = s + f%d();" % i for i in range(len(rvas))]
    lines += ["    }"]
    lines += ["    if large(s) == 123456789u32 {", "        s = 0u32;", "    }"] if variant == "large" else []
    lines += ["    s as i32", "}", ""]
    return "\n".join(lines)


def section_table(compiler, tmp):
    """ADR-0065 D2, swept over pin count and first pin around both header-size steps: what links has every pin in place, meets
    the loader invariant and runs; what is rejected has a pin under the smallest section table the image can have."""
    closed = set()  # how the hole after the headers was closed

    def link(rvas, variant, what):
        src = os.path.join(tmp, "pins.ax")
        exe = os.path.join(tmp, "pins.exe")
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(pins_source(rvas, variant))
        if os.path.exists(exe):
            os.remove(exe)
        r = subprocess.run([compiler, "build", src, "-o", exe, "--profile", "freestanding"],
                           capture_output=True, text=True, errors="replace", timeout=600)
        if r.returncode != 0:
            check("AX_LINK_AT_UNPLACEABLE" in r.stdout + r.stderr and not os.path.exists(exe), what + " diagnostic", r.stdout + r.stderr)
            return None
        secs, padded = pe_layout(exe, what)
        closed.add("headers" if padded else "section" if ".axpad" in [name for (name, _) in secs] else "")
        have = set(rva for (_, rva) in secs)
        check(all(rva in have for rva in rvas), what + " has every pin in place")
        if os.name == "nt":
            code = loads(exe)
            check(code == len(rvas), what + " runs", "exit %s" % code)
        return secs

    if os.name == "nt":
        loader_probe(tmp)

    for variant in ("plain", "entry", "large"):
        # Sections other than one per placed function and the optional pad.
        secs = link([0x100000], variant, "one pin")
        if secs is None:
            check(False, "one pin links")
            continue
        fixed = len([1 for (name, _) in secs if name != ".axpad"]) - 1
        edges = [94 - fixed, 196 - fixed]  # most pins for a first section at 0x1000 / 0x2000
        counts = [1] + [e + d for e in edges for d in (-2, -1, 0, 1, 2)]
        seen = set()
        for n in counts:
            for first in (0x1000, 0x2000, 0x3000, 0x4000, 0x20000):
                what = "%s: %d pins from RVA %#x" % (variant, n, first)
                placeable = first >= first_rva(n + fixed)
                got = link([first + i * 0x1000 for i in range(n)], variant, what)
                check((got is not None) == placeable, what + (" is placeable" if placeable else " is not placeable"))
                seen.add((first, placeable))
        check((0x1000, False) in seen and (0x2000, False) in seen and (0x1000, True) in seen and (0x2000, True) in seen,
              "sweep covers both sides of both steps", str(sorted(seen)))

    check(closed == {"", "section", "headers"}, "sweep closes the first hole both ways", str(closed))

    # The end of the address range: the last loadable page, and the page after it.
    check(link([IMAGE_LIMIT - 0x1000], "plain", "pin in the last page") is not None, "pin in the last page is placeable")
    check(link([IMAGE_LIMIT], "plain", "pin past the last page") is None, "pin past the last page is not placeable")


def extra_inputs(compiler, tmp, tool):
    """ADR-0065 D5: extra `.obj` / `.lib` inputs do not change where pins land."""
    asm = shutil.which("as")
    ar = shutil.which("ar")
    check(bool(asm and ar), "GNU as and ar available")
    if not (asm and ar):
        return
    src = os.path.join(tmp, "helper.s")
    with open(src, "w", encoding="ascii", newline="\n") as f:
        f.write(".text\n.globl helper_value\nhelper_value:\n    movl $7, %eax\n    ret\n")
    helper = os.path.join(tmp, "helper.obj")
    lib = os.path.join(tmp, "helper.lib")
    if os.path.exists(lib):
        os.remove(lib)
    r1 = subprocess.run([asm, src, "-o", helper], capture_output=True, text=True, timeout=120)
    r2 = subprocess.run([ar, "rcs", lib, helper], capture_output=True, text=True, timeout=120)
    check(r1.returncode == 0 and r2.returncode == 0, "assemble helper", r1.stderr + r2.stderr)

    for name, extra in (("ux_obj.exe", helper), ("ux_lib.exe", lib)):
        exe = os.path.join(tmp, name)
        rc, out = build(compiler, "ux.ax", exe, ["--profile", "freestanding", extra])
        check(rc == 0, "pin with extra input " + name, out)
        if rc != 0:
            continue
        secs = sections(objdump(tool, ["-h"], exe))
        check(0x141000000 in [v for (_, v) in secs.values()], "pin keeps its address " + name, str(secs))
        if os.name == "nt":
            r = subprocess.run([exe], capture_output=True, timeout=60)
            check(r.returncode == 47, "exit code from pin and helper " + name, str(r.returncode))

    dup = os.path.join(tmp, "dup.exe")
    rc, out = build(compiler, "ux_dup.ax", dup, ["--profile", "freestanding", helper])
    check(rc != 0 and "AX_LINK_DUPLICATE_SYMBOL" in out and not os.path.exists(dup), "duplicate symbol across inputs", out)

    raw = os.path.join(tmp, "ux.bin")
    rc, out = build(compiler, "ux.ax", raw, ["--profile", "freestanding", "--format", "bin", helper])
    check(rc == 0, "--format bin with an extra object", out)
    rc, out = build(compiler, "ux.ax", raw, ["--profile", "freestanding", "--format", "bin", lib])
    check(rc != 0 and "AX_DRIVER_FORMAT_UNSUPPORTED" in out, "--format bin refuses a library", out)


HIGH_LIB = """module t528a_lib

@at(%s)
unsafe static %sREG: u32%s;

@no_mangle
pub extern "C" fn reg_read() -> u32 {
    unsafe {
        REG
    }
}
"""

HIGH_FN = """module t528a_lib

@at(0x7_0000_0000)
unsafe fn handler() -> u32 {
    1u32
}

@no_mangle
pub extern "C" fn reg_read() -> u32 {
    unsafe {
        handler()
    }
}
"""

MM_MAIN = """module t528a_mm_main

use t528a_mm_hw.hw_read

@no_mangle
pub extern "C" fn reg_read() -> u32 {
    hw_read()
}
"""

MM_HW = """module t528a_mm_hw

@at(%s)
unsafe static %sREG: u32%s;

pub fn hw_read() -> u32 {
    unsafe {
        REG
    }
}
"""

DLL_OVER_LIB = """module t528a_dll

extern "C" {
    fn reg_read() -> u32;
}

@export("getv")
pub extern "C" fn getv() -> u32 {
    unsafe {
        reg_read()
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


def containers(compiler, tmp, tool):
    """ADR-0065 D8: an overlay of 4 GiB or more builds in every artifact kind (its COFF symbol is left out); a placed item
    there is refused with a diagnostic and no output file."""
    def write(name, text):
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def run(sources, outname, extra):
        out = os.path.join(tmp, outname)
        if os.path.exists(out):
            os.remove(out)
        r = subprocess.run([compiler, "build"] + sources + ["-o", out] + extra,
                           capture_output=True, text=True, errors="replace", timeout=600)
        return r.returncode, r.stdout + r.stderr, out

    kinds = (("lib", ["--kind", "lib"]), ("kobj", ["--kind", "obj"]), ("eobj", ["--emit", "obj"]), ("dll", ["--kind", "dll"]))
    for profile in ("freestanding", "kernel"):
        flags = ["--profile", profile]
        overlay = write("c_overlay.ax", HIGH_LIB % ("0xFFFF_8000_FEE0_0000", "", ""))
        low = write("c_low.ax", HIGH_LIB % ("0xFFFF_FFFC", "", ""))
        mm = [write("t528a_mm_main.ax", MM_MAIN), write("t528a_mm_hw.ax", MM_HW % ("0xFFFF_8000_FEE0_0000", "", ""))]
        placed_static = write("c_static.ax", HIGH_LIB % ("0x7_0000_0000", "mut ", " = 5u32"))
        placed_fn = write("c_fn.ax", HIGH_FN)

        for kind, extra in kinds:
            builds = [("one module", [overlay]), ("two modules", mm)] if kind == "lib" else [("one module", [overlay])]
            for what, sources in builds:
                rc, out, path = run(sources, "c_%s.%s" % (kind, "out"), flags + extra)
                what = "%s overlay above 4 GiB, %s, %s" % (profile, kind, what)
                check(rc == 0 and os.path.exists(path), what, out)
                if rc == 0 and kind.endswith("obj"):
                    syms = objdump(tool, ["-t"], path)
                    check("REG" not in syms, what + " has no symbol for it", syms)
            for what, src in (("placed static", placed_static), ("placed fn", placed_fn)):
                rc, out, path = run([src], "c_placed.out", flags + extra)
                check(rc != 0 and "AX_LINK_AT_UNPLACEABLE" in out and not os.path.exists(path),
                      "%s %s above 4 GiB, %s" % (profile, what, kind), "rc=%d %r" % (rc, out))

        rc, out, path = run([low], "c_low.obj", flags + ["--emit", "obj"])
        check(rc == 0, profile + " overlay at 0xFFFFFFFC", out)
        if rc == 0:
            reg = [ln for ln in objdump(tool, ["-t"], path).splitlines() if "REG" in ln]
            check(len(reg) == 1 and "(sec -1)" in reg[0] and "fffffffc" in reg[0].lower(),
                  profile + " overlay below 4 GiB keeps its absolute symbol", str(reg))

        # A DLL that links such a library reads the mapped value.
        mapped = write("c_mapped.ax", HIGH_LIB % ("0x7_0000_0000", "", ""))
        rc, out, lib = run([mapped], "c_mapped.lib", flags + ["--kind", "lib"])
        check(rc == 0, profile + " library with a mapped overlay", out)
        if rc == 0:
            rc, out, dll = run([write("c_dll.ax", DLL_OVER_LIB), lib], "c_over_lib.dll", flags + ["--kind", "dll"])
            check(rc == 0, profile + " DLL over the library", out)
            if rc == 0 and os.name == "nt":
                r = subprocess.run([sys.executable, "-c", LOAD_DLL, dll], capture_output=True, text=True, timeout=60)
                check(r.stdout.strip() == "1234", profile + " DLL reads the overlay", r.stdout + r.stderr)


NAMED = """module t528a_named

extern "C" {
    fn probe() -> u64;
}
%s
@export("getv")
pub extern "C" fn getv() -> u64 {
    unsafe {
        probe()
    }
}
"""

NAMED_REG = """
@at(%s)
@no_mangle
unsafe static REG: u32;
"""

HOSTED_PLACED = """module t528a_hosted

@at(%s)
unsafe %s

@export("getv")
pub extern "C" fn getv() -> u32 {
    unsafe {
        %s
    }
}
"""

# The preferred base 0x180000000 is taken first, so the loader has to rebase the image.
LOAD_REBASED = """import ctypes, sys
k = ctypes.windll.kernel32
k.VirtualAlloc.restype = ctypes.c_void_p
k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_uint]
k.VirtualAlloc(0x180000000, 0x10000, 0x2000, 1)
d = ctypes.CDLL(sys.argv[1])
assert d._handle != 0x180000000
d.getv.restype = ctypes.c_uint64
print(hex(d.getv()))
"""


def named_inputs(compiler, tmp):
    """Extra objects that name a fixed address in a DLL or library: it is that address after rebasing (SPEC-55 AXS-ADR-023),
    4 GiB or more is `AX_LINK_AT_UNPLACEABLE` (ADR-0065 D8), and addresses inside the image are still rebased. A hosted DLL
    cannot have a placed item (D7)."""
    def write(name, text):
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def obj(name, text):
        src = write(name + ".s", text)
        out = os.path.join(tmp, name + ".obj")
        r = subprocess.run(["as", src, "-o", out], capture_output=True, text=True, timeout=120)
        check(r.returncode == 0, "assemble " + name, r.stderr)
        return out

    def run(sources, outname, extra):
        out = os.path.join(tmp, outname)
        if os.path.exists(out):
            os.remove(out)
        r = subprocess.run([compiler, "build"] + sources + ["-o", out] + extra,
                           capture_output=True, text=True, errors="replace", timeout=600)
        return r.returncode, r.stdout + r.stderr, out

    def value(sources, what, want):
        rc, out, dll = run(sources, "n.dll", ["--kind", "dll", "--profile", "freestanding"])
        check(rc == 0, what, out)
        if rc == 0 and os.name == "nt":
            r = subprocess.run([sys.executable, "-c", LOAD_REBASED, dll], capture_output=True, text=True, timeout=60)
            check(r.stdout.strip() == hex(want), what + " value", r.stdout + r.stderr[-300:])

    probe_reg = obj("n_reg", ".text\n.globl probe\nprobe:\n    movabs $REG, %rax\n    ret\n")
    overlay = write("n_reg.ax", NAMED % (NAMED_REG % "0x2000_0000"))
    value([overlay, probe_reg], "overlay named by an extra object", 0x20000000)

    plain = write("n_plain.ax", NAMED % "")
    const = obj("n_const", ".globl K\n.set K, 0x12345000\n")
    probe_k = obj("n_k", ".text\n.globl probe\nprobe:\n    movabs $K, %rax\n    ret\n")
    value([plain, probe_k, const], "absolute symbol of a second extra object", 0x12345000)

    # One absolute target and one target inside the image: only the second is rebased.
    mixed = obj("n_mixed", ".data\ncell:\n    .quad 77\n.text\n.globl probe\nprobe:\n    movabs $cell, %rax\n"
                           "    mov (%rax), %rax\n    movabs $REG, %rdx\n    add %rdx, %rax\n    ret\n")
    value([overlay, mixed], "rebased slot beside an absolute one", 0x20000000 + 77)

    high = write("n_high.ax", NAMED % (NAMED_REG % "0x7_0000_0000"))
    for kind in ("dll", "lib"):
        rc, out, path = run([high, probe_reg], "n_high." + kind, ["--kind", kind, "--profile", "freestanding", "--json"])
        check(rc != 0 and "AX_LINK_AT_UNPLACEABLE" in out and '"REG"' in out and not os.path.exists(path),
              "overlay above 4 GiB named by an extra object, " + kind, "rc=%d %r" % (rc, out))

    other = obj("n_other", ".text\n.globl probe\nprobe:\n    movabs $MISSING, %rax\n    ret\n")
    rc, out, path = run([high, other], "n_undef.dll", ["--kind", "dll", "--profile", "freestanding"])
    check(rc != 0 and "AX_LINK_UNDEFINED_SYMBOL" in out and "MISSING" in out and not os.path.exists(path),
          "a symbol that nothing defines stays undefined", out)
    rc, out, path = run([high, other], "n_undef.lib", ["--kind", "lib", "--profile", "freestanding"])
    check(rc == 0, "library with an unresolved extra object", out)

    for what, decl, use in (("static", "static mut V: u32 = 55u32;", "V"), ("fn", "fn isr() -> u32 {\n    7u32\n}", "isr()")):
        src = write("n_hosted.ax", HOSTED_PLACED % ("0x2000_0000", decl, use))
        rc, out, path = run([src], "n_hosted.dll", ["--kind", "dll"])
        check(rc != 0 and "AX_LINK_AT_UNPLACEABLE" in out and not os.path.exists(path),
              "placed %s in a hosted DLL" % what, "rc=%d %r" % (rc, out))


def main():
    compiler = os.path.abspath(sys.argv[1])
    tmp = os.path.abspath(sys.argv[2])
    os.makedirs(tmp, exist_ok=True)
    tool = shutil.which("objdump")
    if not tool:
        print("FAIL: objdump not found")
        return 1
    free = ["--profile", "freestanding"]

    # 1. relocatable object: pinned sections and absolute overlays.
    obj = os.path.join(tmp, "image.obj")
    rc, out = build(compiler, "image.ax", obj, free + ["--emit", "obj"])
    check(rc == 0, "emit obj", out)
    if rc == 0:
        secs = sections(objdump(tool, ["-h"], obj))
        want = [(".at.text.", "reset_handler", 0x08001000), (".at.text.", "nmi_handler", 0x08001100),
                (".at.rdata.", "VECTORS", 0x08000000), (".at.data.", "COUNTER", 0x08002000)]
        for prefix, name, vma in want:
            got = at_section(secs, prefix, name)
            check(got is not None and got[1] == vma, "pinned section %s%s at %#x" % (prefix, name, vma), str(secs))
        check(at_section(secs, ".at.rdata.", "VECTORS") is not None and at_section(secs, ".at.rdata.", "VECTORS")[0] == 16,
              "vector table size 16", str(secs))
        check(not any("UART_DATA" in k for k in secs), "overlay has no section", str(secs))
        syms = objdump(tool, ["-t"], obj)
        uart = [ln for ln in syms.splitlines() if "UART_DATA" in ln]
        check(len(uart) == 1 and "(sec -1)" in uart[0] and "0x0000000040001000" in uart[0],
              "overlay is an absolute symbol", str(uart))
        # placed items are defined only in their pinned sections.
        index = {}
        for m in re.finditer(r"^\s*(\d+)\s+(\S+)\s+[0-9a-f]{8}\s", objdump(tool, ["-h"], obj), re.M):
            index[int(m.group(1)) + 1] = m.group(2)
        for name in ("reset_handler", "nmi_handler", "VECTORS", "COUNTER"):
            homes = []
            for ln in syms.splitlines():
                m = re.match(r"^\[\s*\d+\]\(sec\s+(\d+)\)", ln)
                if m and ln.rstrip().endswith(name) and int(m.group(1)) > 0:
                    homes.append(index.get(int(m.group(1)), "?"))
            check(len(homes) > 0 and all(h.startswith(".at.") for h in homes),
                  "%s is not emitted in .text/.data/.rdata" % name, str(homes))

    # 2. raw binary image.
    raw = os.path.join(tmp, "image.bin")
    rc, out = build(compiler, "image.ax", raw, free + ["--format", "bin"])
    check(rc == 0, "--format bin", out)
    if rc == 0:
        data = open(raw, "rb").read()
        check(len(data) > 0x2004, "raw image length", str(len(data)))
        if len(data) > 0x2004:
            v0, v1 = struct.unpack_from("<QQ", data, 0)
            check((v0, v1) == (0x08001000, 0x08001100), "vector entries", "%#x %#x" % (v0, v1))
            check(data[16:0x1000] == bytes(0x1000 - 16), "gap before reset_handler is zero")
            check(struct.pack("<I", 40) in data[0x1000:0x1100], "reset_handler bytes at A - A_min")
            check(struct.pack("<I", 2) in data[0x1100:0x1200], "nmi_handler bytes at A - A_min")
            check(struct.unpack_from("<I", data, 0x2000)[0] == 55, "initialised static at A - A_min")
            check(data[0x1200:0x2000] == bytes(0x2000 - 0x1200), "gap before COUNTER is zero")
            check(data[:2] != b"MZ" and b".drectve" not in data and b"/EXPORT" not in data, "no headers or directives")

    # 3. PE with representable pins: sections at A - ImageBase, and the program runs.
    exe = os.path.join(tmp, "pe_high.exe")
    rc, out = build(compiler, "pe_high.ax", exe, free)
    check(rc == 0, "PE with high pins", out)
    if rc == 0:
        secs = sections(objdump(tool, ["-h"], exe))
        vmas = sorted(v for (_, v) in secs.values())
        for vma in (0x141000000, 0x142000000, 0x143000000):
            check(vma in vmas, "PE section at %#x" % vma, str(secs))
        if os.name == "nt":
            r = subprocess.run([exe], capture_output=True, timeout=60)
            check(r.returncode == 97, "pinned PE exit code 97", str(r.returncode))

    # 4. negatives.
    def expect(name, src, outname, extra, code, needle=""):
        path = os.path.join(tmp, outname)
        rc, out = build(compiler, src, path, extra)
        check(rc != 0 and code in out and needle in out and not os.path.exists(path), name, "rc=%d %s" % (rc, out))

    expect("PE pin below ImageBase", "image.ax", "low.exe", free, "AX_LINK_AT_UNPLACEABLE", "--format bin")
    big = os.path.join(tmp, "big.obj")
    expect("COFF address >= 4 GiB", "pe_high.ax", big, free + ["--emit", "obj"], "AX_LINK_AT_UNPLACEABLE")
    expect("overlay inside a placed fn", "overlay_in_fn.ax", "ov.exe", free, "AX_LINK_AT_OVERLAP")
    expect("overlay inside a placed fn (raw)", "overlay_in_fn.ax", "ov.bin", free + ["--format", "bin"], "AX_LINK_AT_OVERLAP")
    expect("overlay on a placed static", "overlay_on_static.ax", "ovs.bin", free + ["--format", "bin"], "overlap")
    expect("--format bin hosted", "image.ax", "h.bin", ["--format", "bin"], "AX_DRIVER_FORMAT_UNSUPPORTED")
    expect("--format bin with --emit obj", "image.ax", "e.bin", free + ["--format", "bin", "--emit", "obj"],
           "AX_DRIVER_FORMAT_UNSUPPORTED")

    # 5. kernel profile and determinism.
    a = os.path.join(tmp, "k1.bin")
    b = os.path.join(tmp, "k2.bin")
    rc1, out1 = build(compiler, "image.ax", a, ["--profile", "kernel", "--format", "bin"])
    rc2, out2 = build(compiler, "image.ax", b, ["--profile", "kernel", "--format", "bin", "--low-memory"])
    check(rc1 == 0 and rc2 == 0, "kernel profile --format bin", out1 + out2)
    if rc1 == 0 and rc2 == 0:
        check(open(a, "rb").read() == open(b, "rb").read(), "--low-memory agrees")

    section_table(compiler, tmp)
    extra_inputs(compiler, tmp, tool)
    containers(compiler, tmp, tool)
    named_inputs(compiler, tmp)

    if FAILS:
        print("FIXED-ADDR-IMAGE failed: %d" % len(FAILS))
        return 1
    print("FIXED-ADDR-IMAGE ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
