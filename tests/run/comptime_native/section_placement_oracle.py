#!/usr/bin/env python3
"""T554: native placement of comptime-generated storage (SPEC-60 COMPTIME-24..25, AGLOBAL-109..145).

Builds `placement_probe.ax.in` natively (-O0 and -O1), runs it and inspects the linked PE32+ image and the COFF object:

  * `const` tables and immutable `static` tables are in `.rdata` (read-only section); a `const` may be merged with an
    identical `const` (1 or 2 copies), every immutable `static` keeps its own storage (two identical statics = 2 copies,
    distinct addresses);
  * a non-zero `static mut` is in `.data` (writable, initialised); an all-zero `static mut` (also one built by a
    `comptime fn`) is in `.bss` (SizeOfRawData = 0, no bytes in the file, zero-fill by the loader);
  * `Str` text of a static record is read-only data;
  * the image carries no comptime machinery: no VM / interpreter strings or symbols, only `kernel32` imports, `.text` does not hold the generated tables as immediates;
  * both builds print the interpreter-equal result and two builds of the same source are byte-identical.

Prints `COMPTIME-NATIVE-PLACEMENT-OK` when every check passes (checks are listed on stderr on failure).
"""

from __future__ import annotations

import os
import pathlib
import struct
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent

IMAGE_SCN_CNT_CODE = 0x00000020
IMAGE_SCN_CNT_INITIALIZED_DATA = 0x00000040
IMAGE_SCN_CNT_UNINITIALIZED_DATA = 0x00000080
IMAGE_SCN_MEM_EXECUTE = 0x20000000
IMAGE_SCN_MEM_READ = 0x40000000
IMAGE_SCN_MEM_WRITE = 0x80000000

EXPECTED_STDOUT = "174\n"

# (name, seed): first two elements of a `comptime fn` table: seed + 0, seed + 1 (little-endian u64).
CONST_A = 0xC0DE000000000100
STATIC_RO = 0x5A71C00000000200
STATIC_DUP = 0x5A71C00000000300
STATIC_RW = 0xDA7A000000000400

FORBIDDEN_IMAGE_STRINGS = [b"comptime", b"interp", b"ctm_", b"AX_CTM", b"zz_ctm", b"oracle", b"MirBody", b"HirItem"]
# Compiler-internal evaluator names must never reach an object. (User `comptime fn` bodies are still emitted as ordinary
# unreferenced functions today; the report lists that as a follow-up, so their names are not checked here.)
FORBIDDEN_SYMBOL_PARTS = ["interp", "oracle", "evaluator", "comptime_vm", "ctm_session", "mirbody", "ax_ctm", "axiom_ctm"]
STR_MARK_ONE = b"ZZ-placement-string-one"
STR_MARK_TWO = b"ZZ-placement-string-two"


def run_cmd(args, cwd=None, timeout=600):
    return subprocess.run(args, cwd=cwd, capture_output=True, timeout=timeout)


def get_axiomc(compiler: str, build_dir: str) -> str:
    if os.path.basename(compiler).lower().startswith("axiomc"):
        return compiler
    for cand in ("axiomc2.exe", "axiomc1.exe", "axiomc.exe", "axiomc2", "axiomc1", "axiomc"):
        p = os.path.join(build_dir, cand)
        if os.path.isfile(p):
            return p
    return compiler


class Section:
    def __init__(self, name, vsize, rva, rsize, rptr, chars):
        self.name, self.vsize, self.rva, self.rsize, self.rptr, self.chars = name, vsize, rva, rsize, rptr, chars

    def contains_raw(self, off: int) -> bool:
        return self.rsize != 0 and self.rptr <= off < self.rptr + self.rsize

    def __repr__(self):
        return (f"{self.name}(vsize={self.vsize:#x} rva={self.rva:#x} raw={self.rsize:#x}@{self.rptr:#x} "
                f"chars={self.chars:#010x})")


def parse_pe(data: bytes):
    if data[:2] != b"MZ":
        raise ValueError("not an MZ image")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("no PE signature")
    machine, nsec, _ts, _sym, _nsym, opt_size, _chars = struct.unpack_from("<HHIIIHH", data, pe + 4)
    if machine != 0x8664:
        raise ValueError(f"machine {machine:#x} is not AMD64")
    sec_off = pe + 24 + opt_size
    secs = []
    for i in range(nsec):
        o = sec_off + 40 * i
        name = data[o:o + 8].split(b"\0", 1)[0].decode("ascii")
        vsize, rva, rsize, rptr = struct.unpack_from("<IIII", data, o + 8)
        chars = struct.unpack_from("<I", data, o + 36)[0]
        secs.append(Section(name, vsize, rva, rsize, rptr, chars))
    return secs


def find_all(data: bytes, pat: bytes):
    out, pos = [], 0
    while True:
        i = data.find(pat, pos)
        if i < 0:
            return out
        out.append(i)
        pos = i + 1


def table_pattern(seed: int) -> bytes:
    return struct.pack("<QQ", seed, seed + 1)


def section_of(secs, off: int):
    for s in secs:
        if s.contains_raw(off):
            return s
    return None


def coff_symbol_names(obj: bytes):
    """Names of every symbol of an AMD64 COFF object (short and long names)."""
    machine, nsec, _ts, symptr, nsym = struct.unpack_from("<HHIII", obj, 0)
    if machine != 0x8664:
        raise ValueError("object is not AMD64 COFF")
    strtab = symptr + 18 * nsym
    names = []
    i = 0
    while i < nsym:
        o = symptr + 18 * i
        raw = obj[o:o + 8]
        if raw[:4] == b"\0\0\0\0":
            off = struct.unpack_from("<I", raw, 4)[0]
            end = obj.index(b"\0", strtab + off)
            names.append(obj[strtab + off:end].decode("latin-1"))
        else:
            names.append(raw.split(b"\0", 1)[0].decode("latin-1"))
        aux = obj[o + 17]
        i += 1 + aux
    return names


class Checker:
    def __init__(self):
        self.failures: list[str] = []
        self.count = 0

    def check(self, cond: bool, msg: str):
        self.count += 1
        if not cond:
            self.failures.append(msg)


def check_image(tag: str, data: bytes, chk: Checker):
    secs = parse_pe(data)
    by_name = {s.name: s for s in secs}
    chk.check(all(n in by_name for n in (".rdata", ".data", ".bss", ".text")), f"{tag}: sections {secs}")
    if not all(n in by_name for n in (".rdata", ".data", ".bss", ".text")):
        return
    rdata, dsec, bss, text = by_name[".rdata"], by_name[".data"], by_name[".bss"], by_name[".text"]

    # section characteristics
    chk.check(rdata.chars & IMAGE_SCN_MEM_READ and not rdata.chars & IMAGE_SCN_MEM_WRITE
              and rdata.chars & IMAGE_SCN_CNT_INITIALIZED_DATA, f"{tag}: .rdata flags {rdata}")
    chk.check(dsec.chars & IMAGE_SCN_MEM_READ and dsec.chars & IMAGE_SCN_MEM_WRITE
              and dsec.chars & IMAGE_SCN_CNT_INITIALIZED_DATA, f"{tag}: .data flags {dsec}")
    chk.check(bss.chars & IMAGE_SCN_MEM_READ and bss.chars & IMAGE_SCN_MEM_WRITE
              and bss.chars & IMAGE_SCN_CNT_UNINITIALIZED_DATA, f"{tag}: .bss flags {bss}")
    chk.check(text.chars & IMAGE_SCN_MEM_EXECUTE and text.chars & IMAGE_SCN_CNT_CODE, f"{tag}: .text flags {text}")
    chk.check(not any(s.chars & IMAGE_SCN_MEM_WRITE and s.chars & IMAGE_SCN_MEM_EXECUTE for s in secs),
              f"{tag}: a section is both writable and executable")

    # .bss: zero-fill, no file bytes, big enough for BSS_BLOCK (4096 * 8) + BSS_COUNT (8)
    chk.check(bss.rsize == 0 and bss.rptr == 0, f"{tag}: .bss has file bytes {bss}")
    chk.check(bss.vsize >= 4096 * 8 + 8, f"{tag}: .bss too small {bss}")
    chk.check(len(data) < 4096 * 8, f"{tag}: image of {len(data)} bytes carries the zero block")

    # placement of each marker
    def where(seed):
        return [section_of(secs, off) for off in find_all(data, table_pattern(seed))]

    ca = where(CONST_A)
    chk.check(1 <= len(ca) <= 2 and all(s is rdata for s in ca), f"{tag}: const tables at {ca} (want 1..2 in .rdata)")
    ro = where(STATIC_RO)
    chk.check(len(ro) == 1 and ro[0] is rdata, f"{tag}: immutable static at {ro} (want 1 in .rdata)")
    dup = where(STATIC_DUP)
    chk.check(len(dup) == 2 and all(s is rdata for s in dup), f"{tag}: identical statics at {dup} (want 2 in .rdata)")
    rw = where(STATIC_RW)
    chk.check(len(rw) == 1 and rw[0] is dsec, f"{tag}: static mut at {rw} (want 1 in .data)")
    for text_mark in (STR_MARK_ONE, STR_MARK_TWO):
        offs = find_all(data, text_mark)
        chk.check(len(offs) >= 1 and all(section_of(secs, o) is rdata for o in offs),
                  f"{tag}: string {text_mark!r} at {[section_of(secs, o) for o in offs]} (want .rdata)")

    # the generated tables are data, not code immediates
    for seed in (CONST_A, STATIC_RO, STATIC_DUP, STATIC_RW):
        imm = struct.pack("<Q", seed)
        offs = [o for o in find_all(data, imm) if section_of(secs, o) is text]
        chk.check(not offs, f"{tag}: marker {seed:#x} appears inside .text at {offs}")

    # no comptime machinery in the image
    for bad in FORBIDDEN_IMAGE_STRINGS:
        chk.check(bad not in data, f"{tag}: image contains {bad!r}")
    low = data.lower()
    dlls = set()
    pos = 0
    while True:
        i = low.find(b".dll", pos)
        if i < 0:
            break
        j = i
        while j > 0 and 32 < data[j - 1] < 127:
            j -= 1
        dlls.add(data[j:i + 4].decode("ascii").lower())
        pos = i + 4
    chk.check(dlls == {"kernel32.dll"}, f"{tag}: imported libraries {sorted(dlls)} (want only kernel32.dll)")


def check_object(tag: str, obj: bytes, chk: Checker):
    try:
        names = coff_symbol_names(obj)
    except Exception as e:  # noqa: BLE001
        chk.check(False, f"{tag}: cannot read object symbols: {e}")
        return
    chk.check(len(names) > 0, f"{tag}: object has no symbols")
    for n in names:
        low = n.lower()
        for bad in FORBIDDEN_SYMBOL_PARTS:
            chk.check(bad not in low, f"{tag}: object symbol {n!r} mentions {bad!r}")
    chk.check(any(n == "main" or n.endswith("main") for n in names), f"{tag}: no main symbol in {names}")


def objdump_cross_check(tag: str, exe: str, chk: Checker):
    """Optional: GNU objdump must accept the image and agree on the data sections' READONLY / CONTENTS flags."""
    try:
        r = run_cmd(["objdump", "-h", exe], timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return
    if r.returncode != 0:
        chk.check(False, f"{tag}: objdump -h rejected the image: {r.stderr.decode('utf-8', 'replace')}")
        return
    text = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
    lines = text.split("\n")
    flags = {}
    for i, ln in enumerate(lines):
        parts = ln.split()
        if len(parts) >= 7 and parts[0].isdigit() and parts[1].startswith("."):
            flags[parts[1]] = lines[i + 1].strip() if i + 1 < len(lines) else ""
    chk.check("READONLY" in flags.get(".rdata", "") and "CONTENTS" in flags.get(".rdata", ""),
              f"{tag}: objdump .rdata flags {flags.get('.rdata')}")
    chk.check("READONLY" not in flags.get(".data", "") and "CONTENTS" in flags.get(".data", ""),
              f"{tag}: objdump .data flags {flags.get('.data')}")
    chk.check("CONTENTS" not in flags.get(".bss", "x") and ".bss" in flags,
              f"{tag}: objdump .bss flags {flags.get('.bss')}")


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: section_placement_oracle.py <compiler> <build> <tmp> <root>\n")
        return 2
    compiler = os.path.abspath(sys.argv[1])
    build_dir = os.path.abspath(sys.argv[2])
    tmp = pathlib.Path(os.path.abspath(sys.argv[3]))
    root = os.path.abspath(sys.argv[4])
    tmp.mkdir(parents=True, exist_ok=True)
    axiomc = os.path.abspath(get_axiomc(compiler, build_dir))
    exe_ext = ".exe" if os.name == "nt" else ""

    src = tmp / "placement_probe.ax"
    src.write_bytes((HERE / "placement_probe.ax.in").read_bytes())
    chk = Checker()
    images: dict[str, bytes] = {}
    for tag, flags in (("O0", ["-O0"]), ("O1", ["-O1"])):
        exe = tmp / f"placement_{tag}{exe_ext}"
        exe2 = tmp / f"placement_{tag}_again{exe_ext}"
        for out in (exe, exe2):
            b = run_cmd([axiomc, "build", *flags, "-o", str(out), str(src)], cwd=root, timeout=900)
            if b.returncode != 0:
                sys.stderr.write(f"build {tag} failed:\n{b.stdout.decode('utf-8', 'replace')}\n"
                                 f"{b.stderr.decode('utf-8', 'replace')}\n")
                return 1
        r = run_cmd([str(exe)], cwd=root, timeout=120)
        out_text = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        chk.check(r.returncode == 0 and out_text == EXPECTED_STDOUT,
                  f"{tag}: run exit={r.returncode} stdout={out_text!r} (want {EXPECTED_STDOUT!r})")
        data = exe.read_bytes()
        images[tag] = data
        chk.check(data == exe2.read_bytes(), f"{tag}: two builds of the same source differ (non-deterministic image)")
        check_image(tag, data, chk)
        objdump_cross_check(tag, str(exe), chk)

    # interpreter oracle agrees with the native result
    ri = run_cmd([axiomc, "run", "--interp", str(src)], cwd=root, timeout=600)
    chk.check(ri.returncode == 0 and ri.stdout.decode("utf-8", "replace").replace("\r\n", "\n") == EXPECTED_STDOUT,
              f"interp: exit={ri.returncode} stdout={ri.stdout!r}")

    # object level: symbol names
    ro = run_cmd([axiomc, "inspect", "--emit=obj", str(src)], cwd=root, timeout=600)
    chk.check(ro.returncode == 0 and len(ro.stdout) > 64, f"inspect --emit=obj failed (exit {ro.returncode})")
    if ro.returncode == 0:
        check_object("obj", ro.stdout, chk)

    if chk.failures:
        sys.stderr.write(f"{len(chk.failures)} of {chk.count} placement checks failed:\n")
        for f in chk.failures:
            sys.stderr.write("  - " + f + "\n")
        return 1
    sys.stdout.buffer.write(b"COMPTIME-NATIVE-PLACEMENT-OK\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
