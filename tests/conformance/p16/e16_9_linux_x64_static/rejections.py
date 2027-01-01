#!/usr/bin/env python3
"""E16.9 (T652): what `x86_64-linux` must refuse, and how (SPEC-80 AXS-ELFS-050, -058, -059).

Every case must fail with the named diagnostic code and leave no output file: a feature
that is not available yet is an error, never a silent acceptance, a wrong call or a crash
at run time.  Foreign ELF objects are produced by clang and then mutated one property at
a time (magic, class, data encoding, type, machine, truncation, `SHT_REL`, constructors,
thread-local storage, ifunc, an unknown alloc section, an oversized section alignment, an
unsupported relocation type), so each rejection is attributable to that property.
"""

import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Suite, read_bytes  # noqa: E402

HELLO = "module rej_hello\nuse std.io.println\nfn main() -> i32 { println(\"hi\"); 0 }\n"
UNSUPPORTED = "AX_TARGET_UNSUPPORTED_OP"
BAD_OBJECT = "AX_LINK_BAD_OBJECT"


def expect_reject(suite, what, inputs, flags, code, target="x86_64-linux"):
    out, r = suite.build(inputs, "rej_" + what, flags, target=target, expect_fail=True)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    suite.check(r.returncode != 0, "%s: build succeeded, expected rejection %s" % (what, code))
    suite.check(code in text, "%s: diagnostic lacks %s: %s" % (what, code, text[-600:]))
    suite.check(not os.path.exists(out), "%s: rejected build left an output file" % what)
    return text


def mutate(suite, base_obj, name, fn):
    data = bytearray(read_bytes(base_obj))
    fn(data)
    path = os.path.join(suite.tmp, name)
    with open(path, "wb") as f:
        f.write(bytes(data))
    return path


def section_headers(data):
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    headers = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        name, s_type, flags, addr, offset, size, link, info, align, entsize = \
            struct.unpack_from("<IIQQQQIIQQ", data, off)
        headers.append(dict(index=i, hdr_off=off, name_off=name, type=s_type, flags=flags,
                            addr=addr, offset=offset, size=size, link=link, info=info,
                            align=align, entsize=entsize))
    strtab = headers[e_shstrndx]
    for h in headers:
        start = strtab["offset"] + h["name_off"]
        end = data.find(b"\0", start)
        h["name"] = bytes(data[start:end]).decode("utf-8", "replace")
    return headers


def main():
    suite = Suite(sys.argv, "rejections")
    hello = suite.write("rej_hello.ax", HELLO)

    # --- AXS-ELFS-058: features not available on x86_64-linux yet -----------------------------
    # `--kind dll` is accepted since T659 (SPEC-82 AXS-ELFD-004): an ET_DYN file for x86-64.
    so = read_bytes(suite.build_ok([hello], "rej_hello.so", ["--kind", "dll"]))
    suite.check(so[:4] == b"\x7fELF" and struct.unpack_from("<HH", so, 16) == (3, 62),
                "--kind dll: not an x86-64 ET_DYN file")
    expect_reject(suite, "panic_unwind", [hello], ["--panic", "unwind"], UNSUPPORTED)
    expect_reject(suite, "stack_protector", [hello], ["--stack-protector=strong"], UNSUPPORTED)
    expect_reject(suite, "hardened", [hello], ["--hardened"], UNSUPPORTED)
    expect_reject(suite, "rt_obj", [hello], ["--rt-obj", os.path.join(suite.tmp, "rt.o")],
                  UNSUPPORTED)

    link_src = suite.write("rej_link.ax",
                           "module rej_link\n"
                           "@link(\"m\")\n"
                           "extern \"C\" { fn sqrt(x: f64) -> f64; }\n"
                           "fn main() -> i32 { if unsafe { sqrt(9.0) } == 3.0 { 0 } else { 1 } }\n")
    # Dynamic linking exists since T659 (`--pie -l<name>`); a static link finds no definition (T659b: better text).
    expect_reject(suite, "at_link", [link_src], [], "AX_LINK_UNDEFINED_SYMBOL")

    aio_src = suite.write("rej_aio.ax",
                          "module rej_aio\n"
                          "use std.core.host.aio_create\n"
                          "fn main() -> i32 { let r = aio_create(); if r < 0 { 1 } else { 0 } }\n")
    expect_reject(suite, "aio", [aio_src], [], UNSUPPORTED)

    for sym, sig in (("axiom_panic", "fn axiom_panic(ptr: *const u8, len: usize)"),
                     ("__ax_host_print", "fn __ax_host_print(ptr: *const u8, len: usize)"),
                     ("__ax_host_print_int", "fn __ax_host_print_int(x: i64)")):
        src = suite.write("rej_%s.ax" % sym,
                          "module rej_%s\n@no_mangle\npub extern \"C\" %s { }\n"
                          "fn main() -> i32 { 0 }\n" % (sym, sig))
        expect_reject(suite, "runtime_name_" + sym, [src], [], UNSUPPORTED)

    # Archive/object inputs of --kind lib / --kind obj.
    lib_src = suite.write("rej_lib.ax",
                          "module rej_lib\n@no_mangle\npub extern \"C\" fn rej_add(a: i64) -> i64"
                          " { a + 1 }\n")
    lib = suite.build_ok([lib_src], "librej.a", ["--kind", "lib"])
    expect_reject(suite, "archive_into_lib", [lib_src, lib], ["--kind", "lib"], UNSUPPORTED)

    c_src = suite.write("foreign.c",
                        "long foreign_add(long a) { return a + 41; }\n"
                        "static long table[4] = { 1, 2, 3, 4 };\n"
                        "long foreign_table(long i) { return table[i & 3]; }\n")
    foreign_obj = suite.clang(c_src, os.path.join(suite.tmp, "foreign.o"))
    expect_reject(suite, "object_into_obj", [hello, foreign_obj], ["--kind", "obj"], UNSUPPORTED)

    # Shared-library and Windows inputs.
    so_src = suite.write("shared.c", "long shared_add(long a) { return a + 1; }\n")
    so_path = os.path.join(suite.tmp, "libshared.so")
    r = suite.run(["clang", "--target=x86_64-linux-gnu", "-shared", "-nostdlib", so_src,
                   "-o", so_path])
    if r.returncode == 0:
        expect_reject(suite, "shared_lib_input", [hello, so_path], [], UNSUPPORTED)
    else:
        suite.skip_leg("clang could not build a .so fixture: %s"
                       % (r.stdout + r.stderr)[-200:].decode("utf-8", "replace"))
    win_obj = os.path.join(suite.tmp, "win.obj")
    r = suite.run(["clang", "--target=x86_64-windows-msvc", "-c", c_src, "-o", win_obj])
    if r.returncode == 0:
        expect_reject(suite, "windows_obj_input", [hello, win_obj], [], UNSUPPORTED)
    else:
        suite.skip_leg("clang could not build a COFF fixture: %s"
                       % (r.stdout + r.stderr)[-200:].decode("utf-8", "replace"))

    # --- AXS-ELFS-028/-058: corrupt or unsupported foreign ELF objects -------------------------
    use_foreign = suite.write("use_foreign.ax",
                              "module use_foreign\n"
                              "extern \"C\" { fn foreign_add(a: i64) -> i64; }\n"
                              "fn main() -> i32 { if unsafe { foreign_add(1) } == 42 { 0 }"
                              " else { 1 } }\n")
    # The unmutated object links and runs: every rejection below is the mutation's fault.
    exe = suite.build_ok([use_foreign, foreign_obj], "use_foreign_ok", ["-O1"])
    suite.expect_run("foreign object baseline", suite.execute_linux(exe), 0, b"")

    def set_byte(off, value):
        return lambda d: d.__setitem__(off, value)

    def set_u16(off, value):
        return lambda d: struct.pack_into("<H", d, off, value)

    mutations = [
        ("bad_magic", set_byte(1, ord("X"))),
        ("class32", set_byte(4, 1)),
        ("big_endian", set_byte(5, 2)),
        ("et_dyn", set_u16(16, 3)),
        ("et_exec", set_u16(16, 2)),
        ("wrong_machine", set_u16(18, 0xB7)),  # EM_AARCH64
    ]
    for name, fn in mutations:
        path = mutate(suite, foreign_obj, "mut_%s.o" % name, fn)
        expect_reject(suite, name, [use_foreign, path], [], BAD_OBJECT)
    truncated = os.path.join(suite.tmp, "mut_truncated.o")
    with open(truncated, "wb") as f:
        f.write(read_bytes(foreign_obj)[:40])
    expect_reject(suite, "truncated", [use_foreign, truncated], [], BAD_OBJECT)

    base = read_bytes(foreign_obj)
    headers = section_headers(bytearray(base))
    rela = next((h for h in headers if h["name"].startswith(".rela")), None)
    if rela is not None and rela["size"] >= 24:
        # SHT_REL instead of SHT_RELA.
        path = mutate(suite, foreign_obj, "mut_sht_rel.o",
                      lambda d: struct.pack_into("<I", d, rela["hdr_off"] + 4, 9))
        expect_reject(suite, "sht_rel", [use_foreign, path], [], BAD_OBJECT)
        # An unsupported relocation type (999) in the first entry.
        def bad_reloc(d, rela=rela):
            r_info = struct.unpack_from("<Q", d, rela["offset"] + 8)[0]
            struct.pack_into("<Q", d, rela["offset"] + 8, (r_info & ~0xFFFFFFFF) | 999)
        path = mutate(suite, foreign_obj, "mut_reloc_type.o", bad_reloc)
        expect_reject(suite, "reloc_type", [use_foreign, path], [], BAD_OBJECT)
    else:
        suite.skip_leg("clang fixture has no .rela section to mutate")
    rodata = next((h for h in headers if h["name"] == ".rodata"), None)
    if rodata is not None:
        # Section alignment above 8192.
        path = mutate(suite, foreign_obj, "mut_align.o",
                      lambda d: struct.pack_into("<Q", d, rodata["hdr_off"] + 48, 16384))
        expect_reject(suite, "section_align", [use_foreign, path], [], BAD_OBJECT)
        # An unknown loaded section type: SHT_INIT_ARRAY (14) where .rodata was.
        path = mutate(suite, foreign_obj, "mut_init_array.o",
                      lambda d: struct.pack_into("<I", d, rodata["hdr_off"] + 4, 14))
        expect_reject(suite, "init_array_type", [use_foreign, path], [], BAD_OBJECT)

    # Constructors, TLS and ifunc from real C, each in its own object.
    feature_cases = [
        ("constructors",
         "long ctor_ran;\n"
         "void ctor_init(void) { ctor_ran = 1; }\n"
         "void (*ctor_ptr)(void) __attribute__((section(\".init_array\"), used)) = ctor_init;\n"
         "long foreign_add(long a) { return a + 41 + ctor_ran; }\n"),
        ("c_tls",
         "__thread long tls_counter;\n"
         "long foreign_add(long a) { return a + 41 + tls_counter; }\n"),
        ("ifunc",
         "static long impl(long a) { return a + 41; }\n"
         "static void *resolve(void) { return (void *)impl; }\n"
         "long foreign_add(long a) __attribute__((ifunc(\"resolve\")));\n"),
    ]
    for name, text in feature_cases:
        src = suite.write("feat_%s.c" % name, text)
        obj = os.path.join(suite.tmp, "feat_%s.o" % name)
        r = suite.run(["clang", "--target=x86_64-linux-gnu", "-c", "-O1", "-ffreestanding",
                       "-fno-stack-protector", "-mno-red-zone", src, "-o", obj])
        if r.returncode != 0:
            suite.skip_leg("clang could not build the %s fixture" % name)
            continue
        expect_reject(suite, name, [use_foreign, obj], [], BAD_OBJECT)

    # --- Link resolution and driver diagnostics (AXS-ELFS-035, -036, -050, -059) ----------------
    dup_src = suite.write("dup.c", "long foreign_add(long a) { return a + 1; }\n")
    dup_obj = suite.clang(dup_src, os.path.join(suite.tmp, "dup.o"))
    expect_reject(suite, "duplicate_symbol", [use_foreign, foreign_obj, dup_obj], [],
                  "AX_LINK_DUPLICATE_SYMBOL")
    undef_src = suite.write("undef.ax",
                            "module undef_case\n"
                            "extern \"C\" { fn no_such_function(a: i64) -> i64; }\n"
                            "fn main() -> i32 { if unsafe { no_such_function(1) } == 0 { 0 }"
                            " else { 1 } }\n")
    expect_reject(suite, "undefined_symbol", [undef_src], [], "AX_LINK_UNDEFINED_SYMBOL")
    expect_reject(suite, "library_not_found", [hello],
                  ["-L", suite.tmp, "-l", "no_such_library_e16_9"],
                  "AX_LINK_LIBRARY_NOT_FOUND")
    bad_ar = os.path.join(suite.tmp, "libbad.a")
    with open(bad_ar, "wb") as f:
        f.write(b"not an archive at all, just text padding........")
    expect_reject(suite, "bad_archive", [hello, bad_ar], [], "AX_LINK_BAD_ARCHIVE")
    trunc_ar = os.path.join(suite.tmp, "libtrunc.a")
    with open(trunc_ar, "wb") as f:
        f.write(read_bytes(lib)[:30])
    expect_reject(suite, "truncated_archive", [hello, trunc_ar], [], "AX_LINK_BAD_ARCHIVE")

    text = expect_reject(suite, "unknown_target", [hello], [], "AX_DRIVER_UNKNOWN_TARGET",
                         target="x86_64-linux-typo")
    suite.check("x86_64-linux" in text and "x86_64-windows" in text,
                "unknown-target diagnostic does not list the short names: %s" % text[-400:])

    # Pinned @at overlap and a hosted import in a freestanding build (AXS-ELFS-003, -025).
    overlap_src = suite.write("overlap.ax",
                              "module overlap_case\n"
                              "@at(0x0040_2000)\n"
                              "pub static BLOCK_A: [64]u8 = [0u8; 64]\n"
                              "@at(0x0040_2020)\n"
                              "pub static BLOCK_B: [64]u8 = [1u8; 64]\n"
                              "fn main() -> i32 { 0 }\n")
    out, r = suite.build([overlap_src], "rej_overlap", [], expect_fail=True)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    suite.check(r.returncode != 0 and "overlaps an earlier fixed-address" in text,
                "overlap: expected an overlap diagnostic, exit %s: %s"
                % (r.returncode, text[-400:]))
    if "AX_LINK_AT_OVERLAP" not in text and "AX_UNSAFE_AT_OVERLAP" not in text:
        suite.finding("AXS-ELFS-050: @at overlap is reported as AX_UNSAFE_MISALIGNED_AT, "
                      "not AX_LINK_AT_OVERLAP / AX_UNSAFE_AT_OVERLAP")
    suite.check(not os.path.exists(out), "overlap: rejected build left an output file")

    free_src = suite.write("free_bad.ax",
                           "module free_bad\n"
                           "use std.fs.File\n"
                           "@entry\n"
                           "pub fn _start() -> i32 { 0 }\n")
    out, r = suite.build([free_src], "rej_free_bad", ["--profile", "freestanding"],
                         expect_fail=True)
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    suite.check(r.returncode != 0 and "FREESTANDING" in text,
                "freestanding std.fs import: expected a FREESTANDING diagnostic, exit %s: %s"
                % (r.returncode, text[-400:]))

    # `axiomc run` refuses a target the host cannot run and names the built file (AXS-ELFS-059).
    if os.name != "nt":
        r = suite.run([suite.compiler, "run", suite.std_arg(), "--target", "x86_64-windows",
                       hello], cwd=suite.tmp, timeout=300)
        text = (r.stdout + r.stderr).decode("utf-8", "replace")
        suite.check(r.returncode != 0 and UNSUPPORTED in text,
                    "run --target x86_64-windows on Linux: exit %s: %s"
                    % (r.returncode, text[-400:]))
    else:
        suite.skip_leg("run with a foreign target from a Windows host (WSL may run it)")

    suite.done()


if __name__ == "__main__":
    main()
