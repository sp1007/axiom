"""T066e: C constructors in a Windows COFF object are refused instead of silently dropped.

usage: c_constructors.py <compiler> <root> <tmp>
Real clang objects (--target=x86_64-windows-msvc / -gnu) when clang is there, plus hand-crafted COFF
objects for every section name. An unused archive member with a constructor still links, a used one is
refused by member name, and `--kind lib` repackaging stays allowed. The Windows exe is only linked here,
never run.
"""
import os
import shutil
import struct
import subprocess
import sys

MAIN_AX = 'module wmain\nextern "C" { fn get() -> i64; }\nfn main() -> i32 { unsafe { get() as i32 } }\n'
CTOR_C = "static volatile long v;\n__attribute__((constructor)) static void f(void) { v = 1; }\n" \
         "long get(void) { return v; }\n"
DTOR_C = "static volatile long v;\n__attribute__((destructor)) static void f(void) { v = 1; }\n" \
         "long get(void) { return v; }\n"
GOOD_C = "long get(void) { return 3; }\n"
SECTIONS = [".ctors", ".ctors.65435", ".dtors", ".CRT$XCA", ".CRT$XCU", ".CRT$XIA", ".CRT$XPA",
            ".CRT$XTA", ".CRT$XTX", ".CRT$XLA", ".init_array", ".init_array.5", ".fini_array",
            ".preinit_array", ".init", ".fini"]
MSG = "object file `%s` has the section `%s`: constructors and destructors of C code are not run; " \
      "call the function from `main`"


def call(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def coff_object(sections):
    """A COFF object defining `get` in .text, plus (name, raw_size, characteristics) sections."""
    text = b"\xb8\x03\x00\x00\x00\xc3"  # mov eax, 3; ret
    secs = [(".text", text, 0x60000020)] + [(n, b"\0" * size, chars) for n, size, chars in sections]
    strtab = b""
    names = []
    for name, _, _ in secs:
        if len(name) <= 8:
            names.append(name.encode().ljust(8, b"\0"))
        else:
            names.append(("/%d" % (4 + len(strtab))).encode().ljust(8, b"\0"))
            strtab += name.encode() + b"\0"
    header_size = 20 + 40 * len(secs)
    offset = header_size
    raw = []
    for _, data, _ in secs:
        raw.append((offset if data else 0, len(data)))
        offset += len(data)
    sym_off = offset
    out = [struct.pack("<HHIIIHH", 0x8664, len(secs), 0, sym_off, 1, 0, 0)]
    for (name, data, chars), name_field, (ptr, size) in zip(secs, names, raw):
        out.append(name_field + struct.pack("<IIIIIIHHI", 0, 0, size, ptr, 0, 0, 0, 0, chars))
    for _, data, _ in secs:
        out.append(data)
    out.append(b"get\0\0\0\0\0" + struct.pack("<IhHBB", 0, 1, 0x20, 2, 0))  # get, section 1, external
    out.append(struct.pack("<I", 4 + len(strtab)) + strtab)
    return b"".join(out)


def archive(members):
    """GNU ar archive of (name, data); a long name goes through the `//` member."""
    longnames = b""
    entries = []
    for name, data in members:
        if len(name) > 15:
            entries.append(("/%d" % len(longnames), data))
            longnames += name.encode() + b"/\n"
        else:
            entries.append((name + "/", data))
    out = [b"!<arch>\n"]
    if longnames:
        out.append(("//".ljust(16) + "0".ljust(12) + "0".ljust(6) + "0".ljust(6) +
                    "100644".ljust(8) + str(len(longnames)).ljust(10) + "`\n").encode() + longnames)
        if len(longnames) % 2:
            out.append(b"\n")
    for name, data in entries:
        out.append((name.ljust(16) + "0".ljust(12) + "0".ljust(6) + "0".ljust(6) +
                    "100644".ljust(8) + str(len(data)).ljust(10) + "`\n").encode() + data)
        if len(data) % 2:
            out.append(b"\n")
    return b"".join(out)


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "c_constructors")
    os.makedirs(out, exist_ok=True)
    build = [compiler, "build", "--std-root=" + os.path.join(root, "std"), "--target", "x86_64-windows"]
    bad = []

    def write(name, data):
        with open(os.path.join(out, name), "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())

    def link(inputs, exe="prog.exe", extra=()):
        return call(build + list(extra) + ["wmain.ax"] + inputs + ["-o", exe], cwd=out)

    def refused(what, inputs, file_name, section):
        rc, msg = link(inputs)
        if rc == 0 or "AX_LINK_BAD_OBJECT" not in msg or (MSG % (file_name, section)) not in msg:
            bad.append("%s: must be refused naming %s/%s, got rc=%d: %s" % (what, file_name, section, rc, msg[:500]))

    def accepted(what, inputs, exe="prog.exe", extra=()):
        rc, msg = link(inputs, exe, extra)
        if rc != 0 or not os.path.exists(os.path.join(out, exe)):
            bad.append("%s: must link, got rc=%d: %s" % (what, rc, msg[:500]))

    write("wmain.ax", MAIN_AX)
    write("good.obj", coff_object([]))
    accepted("plain object (runtime libraries link)", ["good.obj"])

    # Every constructor section name, loadable and non-empty, is refused with the exact message.
    for section in SECTIONS:
        write("ctor.obj", coff_object([(section, 8, 0xC0000040)]))
        refused(section, ["ctor.obj"], "ctor.obj", section)
    # An empty or non-loadable (discarded) section is not refused.
    write("empty.obj", coff_object([(".CRT$XCU", 0, 0xC0000040)]))
    accepted("empty .CRT$XCU", ["empty.obj"])
    write("discard.obj", coff_object([(".CRT$XCU", 8, 0xC0000040 | 0x00000800)]))
    accepted("discarded .CRT$XCU", ["discard.obj"])
    # A section that only looks like one is not refused.
    write("lookalike.obj", coff_object([(".init_arrayfoo", 8, 0xC0000040), (".CRT$XZZ", 8, 0xC0000040)]))
    accepted("lookalike sections", ["lookalike.obj"])
    # Over the 4 MiB streaming threshold the refusal still happens (fallback to the in-memory loader).
    write("big.obj", coff_object([(".rdata", 5 * 1024 * 1024, 0x40000040), (".ctors", 8, 0xC0000040)]))
    refused("big object", ["big.obj"], "big.obj", ".ctors")

    # An unused archive member with a constructor links; a used one is refused by member name.
    ctor = coff_object([(".CRT$XCU", 8, 0xC0000040)])
    write("mixed.lib", archive([("good.obj", coff_object([])), ("ctor.obj", ctor)]))
    accepted("unused archive member", ["mixed.lib"])
    write("onlyctor.lib", archive([("ctor.obj", ctor)]))
    refused("used archive member", ["onlyctor.lib"], "ctor.obj", ".CRT$XCU")
    write("longname.lib", archive([("a_very_long_member_name.obj", ctor)]))
    refused("used long-name archive member", ["longname.lib"], "a_very_long_member_name.obj", ".CRT$XCU")

    # `--kind lib` repackaging does not link the object into an image, so it stays allowed.
    accepted("repackage --kind lib", ["ctor.obj"], exe="repack.lib", extra=("--kind", "lib"))

    # Real clang objects when clang is available.
    if shutil.which("clang"):
        for name, src, target, section in (
                ("msvc_ctor", CTOR_C, "x86_64-windows-msvc", ".CRT$XCU"),
                ("msvc_dtor", DTOR_C, "x86_64-windows-msvc", ".CRT$XTX"),
                ("gnu_ctor", CTOR_C, "x86_64-windows-gnu", ".ctors")):
            write(name + ".c", src)
            rc, msg = call(["clang", "--target=" + target, "-c", "-O1", "-w", name + ".c", "-o", name + ".obj"],
                           cwd=out)
            if rc != 0:
                bad.append("clang %s: %s" % (name, msg[:300]))
            else:
                refused(name, [name + ".obj"], name + ".obj", section)
        write("good.c", GOOD_C)
        rc, msg = call(["clang", "--target=x86_64-windows-msvc", "-c", "-O1", "-w", "good.c", "-o", "goodc.obj"],
                       cwd=out)
        if rc != 0:
            bad.append("clang good.c: %s" % msg[:300])
        else:
            write("mixedc.lib", archive([("goodc.obj", open(os.path.join(out, "goodc.obj"), "rb").read()),
                                         ("msvc_ctor.obj", open(os.path.join(out, "msvc_ctor.obj"), "rb").read())]))
            accepted("unused clang archive member", ["mixedc.lib"])

    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS c_constructors")


if __name__ == "__main__":
    main()
