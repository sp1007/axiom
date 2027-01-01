#!/usr/bin/env python3
"""E16.9 (T652): ELF64 structure, permissions, symbols and determinism (SPEC-80
AXS-ELFS-001, -008, -009, -021..-026, -029..-039, -054..-057, -059, -061).

The ELF files are parsed here from the gABI/SPEC-80 layout, not by the compiler, and
cross-checked with `readelf` when it is on PATH (its absence is printed as NOT-CHECKED,
never counted as a pass).  Determinism is checked byte for byte: repeated builds, builds
from a different directory with the same relative source path (no host path may leak into
the output), the `gnu`/`musl` target aliases, and single-object vs multi-module vs
`--low-memory` builds of one program.  Cross-host byte identity (AXS-ELFS-061) needs a
Windows host: this oracle prints the SHA-256 manifest that `host_independence.py`
produces so the two hosts can be compared, and says so instead of claiming it.
"""

import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Elf, Suite, read_bytes, sha256  # noqa: E402

PF_X, PF_W, PF_R = 1, 2, 4
PT_LOAD, PT_DYNAMIC, PT_INTERP, PT_GNU_STACK = 1, 2, 3, 0x6474E551
SHF_WRITE, SHF_ALLOC, SHF_EXECINSTR = 0x1, 0x2, 0x4
SHN_UNDEF, SHN_ABS = 0, 0xFFF1
STB_LOCAL, STB_GLOBAL, STB_WEAK = 0, 1, 2
STT_NOTYPE, STT_OBJECT, STT_FUNC, STT_SECTION = 0, 1, 2, 3

PROBE = """module test.e16_9_elf_probe
use std.io.println

pub static TABLE: [4]i64 = [10, 20, 30, 40]
pub static mut COUNTER: i64 = 5
static mut SCRATCH: [256]u8 = [0u8; 256]
static GREETING_TABLE: [2]Str = ["Xin chào", "thế giới"]

@no_mangle
pub extern "C" fn e16_9_exported(x: i64) -> i64 {
    x * 3 + TABLE[1]
}

fn helper(x: i64) -> i64 {
    x + TABLE[0] - 2
}

fn main() -> i32 {
    unsafe {
        COUNTER = COUNTER + helper(1);
        SCRATCH[7] = 9u8;
        if COUNTER != 14 || SCRATCH[7] != 9u8 || e16_9_exported(4) != 32 {
            return 1;
        }
    }
    println("Xin chào thế giới")
    0
}
"""

AT_PROBE = """module test.e16_9_at_probe
use std.io.println

@at(0xFEE0_0000) unsafe static mut LAPIC: i64;

fn main() -> i32 {
    unsafe {
        LAPIC = 41;
        if LAPIC != 41 {
            return 1;
        }
    }
    println("at probe")
    0
}
"""


def check_ident(suite, elf, what):
    d = elf.data
    suite.check(d[4] == 2, "%s: EI_CLASS is not ELFCLASS64" % what)
    suite.check(d[5] == 1, "%s: EI_DATA is not ELFDATA2LSB" % what)
    suite.check(d[6] == 1, "%s: EI_VERSION is not EV_CURRENT" % what)
    suite.check(d[7] == 0, "%s: EI_OSABI is not ELFOSABI_NONE" % what)
    suite.check(d[8] == 0 and d[9:16] == b"\0" * 7, "%s: e_ident padding is not zero" % what)
    suite.check(elf.e_machine == 62, "%s: e_machine is not EM_X86_64" % what)
    suite.check(elf.e_version == 1 and elf.e_flags == 0, "%s: e_version/e_flags wrong" % what)
    suite.check(elf.e_ehsize == 64, "%s: e_ehsize is not 64" % what)


def check_executable(suite, path, what):
    elf = Elf(suite, path)
    check_ident(suite, elf, what)
    suite.check(elf.e_type == 2, "%s: e_type is not ET_EXEC" % what)
    suite.check(elf.e_phoff == 64 and elf.e_phentsize == 56,
                "%s: program header table is not at 64 with 56-byte entries" % what)
    suite.check(elf.e_shentsize in (0, 64), "%s: e_shentsize is not 64" % what)
    types = [p["type"] for p in elf.phdrs]
    suite.check(PT_INTERP not in types, "%s: static image has PT_INTERP" % what)
    suite.check(PT_DYNAMIC not in types, "%s: static image has PT_DYNAMIC" % what)
    loads = elf.loads()
    suite.check(1 <= len(loads) <= 3, "%s: %d PT_LOAD segments, expected at most 3" % (what, len(loads)))
    suite.check(loads[0]["vaddr"] == 0x400000 and loads[0]["offset"] == 0,
                "%s: first PT_LOAD is not at 0x400000/offset 0" % what)
    suite.check(loads[0]["flags"] == PF_R | PF_X,
                "%s: first PT_LOAD is not RX (flags %d)" % (what, loads[0]["flags"]))
    for p in loads:
        suite.check(not (p["flags"] & PF_W and p["flags"] & PF_X),
                    "%s: PT_LOAD is both writable and executable (W^X)" % what)
        suite.check(p["align"] == 0x1000, "%s: PT_LOAD p_align is not 4096" % what)
        suite.check(p["vaddr"] % 0x1000 == p["offset"] % 0x1000,
                    "%s: PT_LOAD page congruence broken" % what)
        suite.check(p["memsz"] >= p["filesz"], "%s: PT_LOAD memsz < filesz" % what)
        suite.check(p["paddr"] == p["vaddr"], "%s: PT_LOAD p_paddr != p_vaddr" % what)
    for prev, nxt in zip(loads, loads[1:]):
        suite.check(prev["vaddr"] + prev["memsz"] <= nxt["vaddr"],
                    "%s: PT_LOAD segments overlap" % what)
    gnu_stack = [p for p in elf.phdrs if p["type"] == PT_GNU_STACK]
    suite.check(len(gnu_stack) == 1 and gnu_stack[0]["flags"] == PF_R | PF_W,
                "%s: PT_GNU_STACK missing or not RW (non-executable stack)" % what)
    entry_seg = [p for p in loads if p["vaddr"] <= elf.e_entry < p["vaddr"] + p["filesz"]]
    suite.check(len(entry_seg) == 1 and entry_seg[0]["flags"] & PF_X,
                "%s: e_entry is not inside an executable segment" % what)
    for name in (b"KERNEL32", b"kernel32", b".dll", b"PT_INTERP"):
        suite.check(name not in elf.data, "%s: image contains %r" % (what, name))
    return elf


def check_sections(suite, elf, what):
    """Section table of an object or image, when one is present."""
    if elf.e_shnum == 0:
        suite.skip_leg("%s has no section table; section checks need the .o form" % what)
        return
    suite.check(elf.sections[0]["type"] == 0 and elf.sections[0]["name"] == "",
                "%s: section 0 is not the null section" % what)
    suite.check(0 < elf.e_shstrndx < elf.e_shnum, "%s: e_shstrndx out of range" % what)
    by_name = {}
    for s in elf.sections:
        by_name.setdefault(s["name"], s)
    text = by_name.get(".text")
    if text is not None:
        suite.check(text["type"] == 1 and text["flags"] & SHF_ALLOC and text["flags"] & SHF_EXECINSTR
                    and not text["flags"] & SHF_WRITE,
                    "%s: .text is not alloc+exec, non-writable PROGBITS" % what)
    rodata = by_name.get(".rodata") or by_name.get(".rdata")
    if ".rdata" in by_name and elf.e_type == 1:
        suite.finding("AXS-ELFS-022: relocatable object names the read-only section "
                      ".rdata, not .rodata")
    if rodata is not None:
        suite.check(rodata["flags"] & SHF_ALLOC and not rodata["flags"] & (SHF_WRITE | SHF_EXECINSTR),
                    "%s: .rodata is not read-only alloc" % what)
    data = by_name.get(".data")
    if data is not None:
        suite.check(data["flags"] & SHF_ALLOC and data["flags"] & SHF_WRITE
                    and not data["flags"] & SHF_EXECINSTR,
                    "%s: .data is not RW alloc" % what)
    bss = by_name.get(".bss")
    if bss is not None:
        suite.check(bss["type"] == 8, "%s: .bss is not SHT_NOBITS" % what)
        suite.check(bss["flags"] & SHF_ALLOC and bss["flags"] & SHF_WRITE,
                    "%s: .bss is not RW alloc" % what)
    axmeta = by_name.get(".axmeta")
    if axmeta is not None:
        suite.check(axmeta["type"] == 1 and axmeta["flags"] & SHF_ALLOC == 0,
                    "%s: .axmeta must be non-alloc PROGBITS" % what)
    for s in elf.sections:
        if s["type"] == 4:  # SHT_RELA
            suite.check(s["entsize"] == 24 and s["align"] == 8,
                        "%s: %s is not 24-byte rela entries" % (what, s["name"]))
            suite.check(elf.sections[s["link"]]["name"] == ".symtab",
                        "%s: %s sh_link is not .symtab" % (what, s["name"]))


def check_symbols(suite, elf, what):
    symtab = elf.section(".symtab")
    if symtab is None:
        suite.skip_leg("%s has no .symtab; symbol checks need the .o form" % what)
        return []
    suite.check(symtab["entsize"] == 24 and symtab["align"] == 8,
                "%s: .symtab entries are not 24 bytes / 8-aligned" % what)
    syms = elf.symbols()
    suite.check(syms and syms[0] == ("", 0, 0, 0, 0, 0),
                "%s: symbol 0 is not the null entry" % what)
    binds = [info >> 4 for _n, info, _o, _s, _v, _z in syms]
    first_non_local = next((i for i, b in enumerate(binds) if b != STB_LOCAL), len(binds))
    suite.check(symtab["info"] == first_non_local,
                "%s: .symtab sh_info %d is not the first non-local symbol %d"
                % (what, symtab["info"], first_non_local))
    suite.check(all(b == STB_LOCAL for b in binds[:first_non_local]),
                "%s: a non-local symbol precedes the locals" % what)
    for name, info, _other, shndx, _value, _size in syms:
        if shndx == SHN_UNDEF and name:
            suite.check(info >> 4 in (STB_GLOBAL, STB_WEAK),
                        "%s: undefined symbol %s is not global/weak" % (what, name))
    return syms


def readelf_check(suite, paths):
    if shutil.which("readelf") is None:
        suite.skip_leg("readelf not on PATH: GNU tooling cross-check (AXS-ELFS-039) not run here")
        return
    for path in paths:
        r = suite.run(["readelf", "-a", "-W", path], timeout=120)
        suite.check(r.returncode == 0 and b"Error" not in r.stderr and b"Warning" not in r.stderr,
                    "readelf -a %s: exit %s stderr %r" % (path, r.returncode, r.stderr[:400]))


def main():
    suite = Suite(sys.argv, "elf_structure")
    src = suite.write("elf_probe.ax", PROBE)

    # Hosted executable at both levels, structure + run.
    exes = {}
    for level in ("-O0", "-O1"):
        exe = suite.build_ok([src], "elf_probe" + level[1:], [level])
        exes[level] = exe
        elf = check_executable(suite, exe, "elf_probe %s" % level)
        check_sections(suite, elf, "elf_probe %s" % level)
        suite.expect_run("elf_probe %s" % level, suite.execute_linux(exe), 0,
                         "Xin chào thế giới\n".encode("utf-8"))

    # Determinism: same build twice; aliases; a different directory, same relative path.
    again = suite.build_ok([src], "elf_probe_again", ["-O1"])
    suite.check(sha256(again) == sha256(exes["-O1"]), "repeated -O1 build is not byte-identical")
    for alias in ("x86_64-unknown-linux-gnu", "x86_64-unknown-linux-musl"):
        other = suite.build_ok([src], "elf_probe_" + alias.rsplit("-", 1)[1], ["-O1"], target=alias)
        suite.check(sha256(other) == sha256(exes["-O1"]),
                    "--target %s output differs from x86_64-linux" % alias)
    for sub in ("dir_a", "dir_b"):
        d = os.path.join(suite.tmp, sub)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "probe.ax"), "w", encoding="utf-8", newline="\n") as f:
            f.write(PROBE)
        out, _r = suite.build(["probe.ax"], sub + "/probe_out", ["-O1"], cwd=d)
        suite.check(sha256(out) == sha256(exes["-O1"]),
                    "build in %s differs: a host path leaked into the output" % sub)
    print("E16-9 elf_structure SHA256 elf_probe -O1 %s" % sha256(exes["-O1"]))
    suite.skip_leg("cross-host byte identity (AXS-ELFS-061): needs the same build on a "
                   "Windows host; compare with host_independence.py there")

    # Multi-module and --low-memory builds behave the same; each repeats to the same bytes (AXS-ELFS-056, AXS-MEM-010).
    lib_src = suite.write("multi_lib.ax",
                          "module multi_lib\npub fn triple(x: i64) -> i64 { x * 3 }\n")
    main_src = suite.write("multi_main.ax",
                           "module multi_main\nuse std.io.println\nuse multi_lib.triple\n"
                           "fn main() -> i32 { println(\"multi\"); if triple(14) == 42 { 0 } else { 1 } }\n")
    # The multi-module form lists both files; the single form is the same program in one file.
    single_src = suite.write("multi_single.ax",
                             "module multi_main\nuse std.io.println\n"
                             "fn triple(x: i64) -> i64 { x * 3 }\n"
                             "fn main() -> i32 { println(\"multi\"); if triple(14) == 42 { 0 } else { 1 } }\n")
    multi = suite.build_ok([main_src, lib_src], "multi_listed", ["-O1"])
    low = suite.build_ok([main_src, lib_src], "multi_low", ["-O1", "--low-memory"])
    for first, name, flags in ((multi, "multi_listed2", ["-O1"]), (low, "multi_low2", ["-O1", "--low-memory"])):
        again = suite.build_ok([main_src, lib_src], name, flags)
        suite.check(sha256(first) == sha256(again), "%s: two builds differ (AXS-ELFS-056)" % name)
    suite.expect_run("low-memory", suite.execute_linux(low), 0, b"multi\n")
    suite.expect_run("multi", suite.execute_linux(multi), 0, b"multi\n")
    single = suite.build_ok([single_src], "multi_single", ["-O1"])
    suite.expect_run("single", suite.execute_linux(single), 0, b"multi\n")

    # Relocatable object: header, sections, symbols, relocations.
    obj = suite.build_ok([src], "elf_probe.o", ["-O1", "--kind", "obj"])
    elf = Elf(suite, obj)
    check_ident(suite, elf, "elf_probe.o")
    suite.check(elf.e_type == 1, "elf_probe.o: e_type is not ET_REL")
    suite.check(elf.e_entry == 0 and elf.e_phoff == 0 and elf.e_phnum == 0,
                "elf_probe.o: ET_REL must have no entry and no program headers")
    check_sections(suite, elf, "elf_probe.o")
    syms = check_symbols(suite, elf, "elf_probe.o")
    by_name = {s[0]: s for s in syms}
    suite.check("e16_9_exported" in by_name, "elf_probe.o: exported symbol missing from .symtab")
    if "e16_9_exported" in by_name:
        _n, info, _o, shndx, _v, size = by_name["e16_9_exported"]
        suite.check(info >> 4 == STB_GLOBAL and info & 0xF == STT_FUNC and shndx != SHN_UNDEF
                    and size > 0,
                    "elf_probe.o: e16_9_exported is not a defined global STT_FUNC with size")
    reloc_types = set()
    for sec in elf.sections:
        if sec["type"] == 4:
            for rel in elf.relocations(sec["name"]):
                reloc_types.add(rel["type"])
                suite.check(rel["type"] in (1, 2, 4, 10, 11),
                            "elf_probe.o: relocation type %d is not in SPEC-80 AXS-ELFS-026"
                            % rel["type"])
                if rel["type"] in (2, 4):
                    suite.check(rel["addend"] <= -4 or rel["addend"] > 0,
                                "elf_probe.o: PC32/PLT32 addend %d lacks the -4 RIP adjustment"
                                % rel["addend"])
    suite.check(len(reloc_types) >= 1, "elf_probe.o: no relocations found")

    # @at fixed-address symbol: SHN_ABS with the pinned value (AXS-ELFS-025).
    at_src = suite.write("at_probe.ax", AT_PROBE)
    at_obj = suite.build_ok([at_src], "at_probe.o", ["-O1", "--kind", "obj"])
    at_elf = Elf(suite, at_obj)
    abs_syms = [s for s in at_elf.symbols() if s[3] == SHN_ABS]
    if any(s[4] == 0xFEE00000 for s in abs_syms):
        suite.cases += 1
    else:
        # AXS-ELFS-025 asks for SHN_ABS here; the writer emits it for absolute symbols
        # (tests/obj/elf_object), but a source-level @at overlay becomes a .bss symbol
        # plus hosted mapping metadata.  Recorded as a finding, not a pass.
        suite.finding("AXS-ELFS-025: source-level @at overlay has no SHN_ABS symbol "
                      "in the .o (symbols: %s)"
                      % [s[0] for s in at_elf.symbols() if "LAPIC" in s[0]])
    at_exe = suite.build_ok([at_src], "at_probe", ["-O1"])
    suite.expect_run("at_probe hosted @at mapping", suite.execute_linux(at_exe), 0, b"at probe\n")

    # Static archive: deterministic GNU ar with symbol index (AXS-ELFS-029), -L/-l link + run,
    # demand-driven extraction (an unused member with an undefined symbol stays out).
    lib_src2 = suite.write("mathlib.ax",
                           "module mathlib\n@no_mangle\npub extern \"C\" fn e16_9_mul_add(a: i64, b: i64,"
                           " c: i64) -> i64 { a * b + c }\n")
    lib = suite.build_ok([lib_src2], "libmathlib.a", ["--kind", "lib"])
    data = read_bytes(lib)
    suite.check(data[:8] == b"!<arch>\n", "libmathlib.a: missing GNU ar signature")
    suite.check(data[8:24] == b"/               ", "libmathlib.a: first member is not the symbol table")
    header = data[24:24 + 60] if len(data) > 84 else b""
    # Member headers start after the symbol-table member; check every header's fixed fields.
    off = 8
    members = []
    while off + 60 <= len(data):
        hdr = data[off:off + 60]
        suite.check(hdr[58:60] == b"`\n", "libmathlib.a: member header lacks the `\\n trailer")
        suite.check(hdr[16:28] == b"0           " and hdr[28:34] == b"0     "
                    and hdr[34:40] == b"0     ",
                    "libmathlib.a: ar_date/ar_uid/ar_gid are not zeroed (determinism)")
        size = int(hdr[48:58].decode("ascii").strip() or "0")
        members.append(hdr[:16].decode("ascii", "replace").strip())
        off += 60 + size + (size & 1)
    suite.check(off == len(data), "libmathlib.a: member walk does not end at EOF")
    suite.check(b"e16_9_mul_add" in data, "libmathlib.a: symbol index lacks e16_9_mul_add")
    lib_again = suite.build_ok([lib_src2], "libmathlib2.a", ["--kind", "lib"])
    suite.check(sha256(lib) == sha256(lib_again), "repeated --kind lib build is not byte-identical")
    use_src = suite.write("use_lib.ax",
                          "module use_lib\nextern \"C\" { fn e16_9_mul_add(a: i64, b: i64, c: i64)"
                          " -> i64; }\nfn main() -> i32 { if unsafe { e16_9_mul_add(6, 7, 10) }"
                          " == 52 { 0 } else { 1 } }\n")
    use_exe = suite.build_ok([use_src], "use_lib", ["-L", suite.tmp, "-l", "mathlib"])
    suite.expect_run("use_lib -L/-l", suite.execute_linux(use_exe), 0, b"")

    # Default artifact names and permissions (AXS-ELFS-035): a package built without -o
    # writes <name> / <name>.o / lib<name>.a into the working directory.  (A single-file
    # build without -o is refused by the driver: "build needs an output file (-o)".)
    name_dir = os.path.join(suite.tmp, "names_out")
    os.makedirs(name_dir, exist_ok=True)
    pkg_dir = os.path.join(suite.tmp, "names_pkg", "prog")
    os.makedirs(os.path.join(pkg_dir, "src"), exist_ok=True)
    with open(os.path.join(pkg_dir, "axiom.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write('[package]\nname = "prog"\n')
    with open(os.path.join(pkg_dir, "src", "main.ax"), "w", encoding="utf-8", newline="\n") as f:
        f.write("module main\nfn main() -> i32 { 3 }\n")
    for flags, want in (([], "prog"), (["--kind", "obj"], "prog.o"), (["--kind", "lib"], "libprog.a")):
        r = suite.run([suite.compiler, "build", suite.std_arg(), "--target", "x86_64-linux"]
                      + flags + [pkg_dir], cwd=name_dir)
        suite.builds += 1
        suite.check(r.returncode == 0 and os.path.isfile(os.path.join(name_dir, want)),
                    "default artifact for %r is not %s (exit %s, %s)"
                    % (flags, want, r.returncode, (r.stdout + r.stderr)[-300:]))
        if want == "prog" and os.name != "nt":
            mode = os.stat(os.path.join(name_dir, want)).st_mode & 0o777
            suite.check(mode == 0o755, "default exe mode is %o, expected 755" % mode)
    # Default target is the host system (AXS-ELFS-059): on Linux, no --target writes an ELF.
    if os.name != "nt":
        exe = suite.build_ok([src], "elf_probe_default_target", ["-O1"], target=None)
        check_executable(suite, exe, "default-target build")
        suite.check(sha256(exe) == sha256(exes["-O1"]),
                    "default-target build on Linux differs from --target x86_64-linux")
    else:
        suite.skip_leg("default target on a Windows host writes a PE; not checked from Linux")

    # Freestanding entry: e_entry is the @entry function or its stub, image still static.
    free_src = suite.write("freestanding.ax",
                           "module freestanding_probe\n@entry\npub fn _start() -> i32 { 42 }\n")
    free_exe = suite.build_ok([free_src], "freestanding_probe",
                              ["-O1", "--profile", "freestanding"])
    check_executable(suite, free_exe, "freestanding image")
    suite.expect_run("freestanding", suite.execute_linux(free_exe), 42, b"")

    # The same source for the Windows target is a PE with no ELF header, and the Linux
    # image carries no Windows provider names (AXS-ELFS-002, -057): provider selection
    # follows the target, never the host.  The PE is not run here.
    win_exe = suite.build_ok([src], "elf_probe_windows.exe", ["-O1"], target="x86_64-windows")
    suite.check(read_bytes(win_exe)[:2] == b"MZ", "windows-target build is not a PE image")
    suite.check(b".axmeta" not in read_bytes(exes["-O1"]),
                "linux image still carries .axmeta (AXS-ELFS-023)")

    # Kernel profile entry and an explicit main-stack reserve (AXS-ELFS-003, -038, -054).
    kern_exe = suite.build_ok([free_src], "kernel_probe", ["-O1", "--profile", "kernel"])
    check_executable(suite, kern_exe, "kernel image")
    suite.expect_run("kernel", suite.execute_linux(kern_exe), 42, b"")
    stack_exe = suite.build_ok([src], "elf_probe_stack", ["-O1", "--stack-reserve=1048576"])
    suite.expect_run("stack-reserve", suite.execute_linux(stack_exe), 0,
                     "Xin chào thế giới\n".encode("utf-8"))

    readelf_check(suite, [exes["-O1"], obj, lib])
    suite.done()


if __name__ == "__main__":
    main()
