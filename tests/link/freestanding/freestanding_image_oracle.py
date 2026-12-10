#!/usr/bin/env python3
"""End-to-end oracle for T513 (E13.3): CRT-free freestanding / kernel native image emission (SPEC-52 AXS-FRE-010..015,
AXS-FRE-023; REQ-ABI-055/056/078/083, REQ-RES-145).

Builds the fixtures under `fixtures/` with `build --profile freestanding|kernel` and verifies, with an independent PE
parser and GNU `objdump`:

  1. `fs_min`: the PE32+ image has NO import directory (DataDirectory[1] and [12] are zero), no `.idata` section, no
     `DLL Name:` line in `objdump -p`, `AddressOfEntryPoint` is the `@entry` function (the first byte of `.text`, never
     an `axiom_start` stub appended after the program), and the process exit code is the `@entry` return value (42).
     The same holds for `--profile kernel`.
  2. `fs_full`: `@section` items sit in their own sections (`.boot` read-only data, `.fwdata` read-write data,
     `.fwtext` code) after the standard sections in sorted order, the `@used` header bytes are present in `.boot`
     although nothing references them, `.bss` holds the all-zero `static mut` with no file bytes, `.rdata` holds the
     lookup table and the process exit code (135) is computed from every region.
  3. `fs_hw`: `@naked` has no prologue / epilogue, `extern "interrupt"` saves every GPR and ends in `IRETQ`
     (object-level `objdump -d`), and the freestanding executable still links without imports.
  4. `fs_panic_trap`: a panic without `@panic_handler` lowers to the hardware trap `ud2` (no `KERNEL32.dll`): the
     process dies with STATUS_ILLEGAL_INSTRUCTION.
  5. `fs_panic_handler`: `@panic_handler` is called with a `PanicInfo` carrying the fixed message `index out of bounds`
     and the real 1-based line/col of the indexing expression (T514c, ADR-0058 D3); the only import is the explicit
     `@link("kernel32")` `ExitProcess` (exit code 77; 66..69 name the mismatching field).
  6. `--interp` runs `@entry` and returns the same observable exit code as the native image.

Python 3 standard library only. A missing `objdump` is a FAIL.
"""

import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

IMAGE_SCN_CNT_CODE = 0x00000020
IMAGE_SCN_CNT_INITIALIZED_DATA = 0x00000040
IMAGE_SCN_CNT_UNINITIALIZED_DATA = 0x00000080
IMAGE_SCN_MEM_EXECUTE = 0x20000000
IMAGE_SCN_MEM_READ = 0x40000000
IMAGE_SCN_MEM_WRITE = 0x80000000

STATUS_ILLEGAL_INSTRUCTION = 0xC000001D


class OracleError(Exception):
    pass


def find_tool(names):
    path_env = os.environ.get("PATH", "")
    msys_bin = r"C:\msys64\ucrt64\bin"
    if os.path.isdir(msys_bin) and msys_bin not in path_env:
        path_env = msys_bin + os.pathsep + path_env
    for name in names:
        found = shutil.which(name, path=path_env)
        if found:
            return found
    raise OracleError("mandatory external tool not found in PATH: %s" % (names,))


def run(cmd, expect_rc=0, cwd=None):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, timeout=240)
    out = "\n".join(r.stdout.decode("utf-8", "replace").splitlines()) + "\n"
    err = r.stderr.decode("utf-8", "replace")
    if expect_rc is not None and r.returncode != expect_rc:
        raise OracleError("command %s: rc=%d (expected %d)\nstdout: %s\nstderr: %s" % (cmd, r.returncode, expect_rc, out[:800], err[:800]))
    return r.returncode & 0xFFFFFFFF if r.returncode < 0 else r.returncode, out, err


class Section:
    def __init__(self, name, vsize, rva, rawsize, rawptr, chars):
        self.name = name
        self.vsize = vsize
        self.rva = rva
        self.rawsize = rawsize
        self.rawptr = rawptr
        self.chars = chars


class Pe:
    def __init__(self, data):
        self.data = data
        if data[:2] != b"MZ":
            raise OracleError("not an MZ image")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off:pe_off + 4] != b"PE\0\0":
            raise OracleError("missing PE signature")
        (machine, nsec, _ts, _sym, _nsym, opt_size, chars) = struct.unpack_from("<HHIIIHH", data, pe_off + 4)
        self.machine = machine
        self.file_chars = chars
        opt = pe_off + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        if magic != 0x20B:
            raise OracleError("not a PE32+ image (magic 0x%X)" % magic)
        self.entry_rva = struct.unpack_from("<I", data, opt + 16)[0]
        self.image_base = struct.unpack_from("<Q", data, opt + 24)[0]
        ndir = struct.unpack_from("<I", data, opt + 108)[0]
        self.dirs = []
        for i in range(ndir):
            self.dirs.append(struct.unpack_from("<II", data, opt + 112 + 8 * i))
        sec_off = opt + opt_size
        self.sections = []
        for i in range(nsec):
            (name, vsize, rva, rawsize, rawptr, _r, _l, _nr, _nl, ch) = struct.unpack_from("<8sIIIIIIHHI", data, sec_off + 40 * i)
            self.sections.append(Section(name.rstrip(b"\0").decode("ascii"), vsize, rva, rawsize, rawptr, ch))

    def section(self, name):
        for s in self.sections:
            if s.name == name:
                return s
        return None

    def raw(self, sec):
        if sec.rawptr == 0:
            return b""
        return self.data[sec.rawptr:sec.rawptr + min(sec.rawsize, sec.vsize)]

    def section_of_rva(self, rva):
        for s in self.sections:
            if s.rva <= rva < s.rva + max(s.vsize, 1):
                return s
        return None


def build(compiler, std_args, src, out, profile="freestanding", extra=()):
    cmd = [compiler, "build"] + std_args + ["--profile", profile] + list(extra) + ["-o", str(out), str(src)]
    run(cmd)
    if not Path(out).exists():
        raise OracleError("build exited 0 but wrote no output: %s" % out)


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def check_no_imports(pe, exe, objdump, what):
    expect(len(pe.dirs) > 1 and pe.dirs[1] == (0, 0), "%s: Import Directory must be empty, got %s" % (what, pe.dirs[1:2]))
    expect(len(pe.dirs) > 12 and pe.dirs[12] == (0, 0), "%s: IAT Directory must be empty, got %s" % (what, pe.dirs[12:13]))
    expect(pe.section(".idata") is None, "%s: image must have no .idata section: %s" % (what, [s.name for s in pe.sections]))
    _rc, out, _err = run([objdump, "-p", str(exe)])
    expect("DLL Name:" not in out, "%s: objdump -p lists a DLL import:\n%s" % (what, out[-600:]))
    expect("KERNEL32" not in out.upper(), "%s: objdump -p mentions KERNEL32" % what)


def disasm_function(objdump, obj, name):
    _rc, out, _err = run([objdump, "-d", "-M", "intel", str(obj)])
    m = re.search(r"^[0-9a-f]+ <%s>:\n((?:[ \t]+[0-9a-f]+:.*(?:\n|\Z))+)" % re.escape(name), out, re.M)
    if not m:
        raise OracleError("function %s not found in objdump -d output:\n%s" % (name, out[:1500]))
    return m.group(1)


def test_min(compiler, std_args, tmp, objdump, fixtures):
    for profile in ("freestanding", "kernel"):
        exe = tmp / ("fs_min_%s.exe" % profile)
        build(compiler, std_args, fixtures / "fs_min.ax", exe, profile)
        pe = Pe(exe.read_bytes())
        check_no_imports(pe, exe, objdump, "fs_min/" + profile)
        text = pe.section(".text")
        expect(text is not None, "no .text section")
        expect(pe.entry_rva == text.rva, "fs_min/%s: AddressOfEntryPoint 0x%X is not the @entry symbol at .text start 0x%X" % (profile, pe.entry_rva, text.rva))
        code = pe.raw(text)
        expect(b"\xc3" in code, "fs_min: @entry code has no ret")
        expect(len(code) < 160, "fs_min: .text carries more than the @entry function (%d bytes): a startup stub was linked" % len(code))
        rc, _o, _e = run([str(exe)], expect_rc=None)
        expect(rc == 42, "fs_min/%s: exit code %d, expected 42" % (profile, rc))
        # `--interp` returns the same observable result.
        rc_i, _o, _e = run([compiler, "run", "--interp"] + std_args + ["--profile", profile, str(fixtures / "fs_min.ax")], expect_rc=None)
        expect(rc_i == 42, "fs_min/%s: --interp exit code %d, expected 42" % (profile, rc_i))


def test_full(compiler, std_args, tmp, objdump, fixtures):
    exe = tmp / "fs_full.exe"
    build(compiler, std_args, fixtures / "fs_full.ax", exe)
    pe = Pe(exe.read_bytes())
    check_no_imports(pe, exe, objdump, "fs_full")
    names = [s.name for s in pe.sections]
    for need in (".text", ".rdata", ".data", ".bss", ".boot", ".fwdata", ".fwtext"):
        expect(need in names, "fs_full: missing section %s (have %s)" % (need, names))
    std_names = (".text", ".rdata", ".data", ".bss")
    custom = [n for n in names if n not in std_names]
    expect(custom == sorted(custom), "fs_full: custom sections not in sorted order: %s" % custom)
    last_std = max(names.index(n) for n in std_names)
    expect(all(names.index(n) > last_std for n in custom), "fs_full: custom sections must follow the standard ones: %s" % names)
    boot = pe.section(".boot")
    expect(boot.chars & IMAGE_SCN_CNT_INITIALIZED_DATA and boot.chars & IMAGE_SCN_MEM_READ and not boot.chars & IMAGE_SCN_MEM_WRITE and not boot.chars & IMAGE_SCN_MEM_EXECUTE,
           "fs_full: .boot must be read-only data, got 0x%X" % boot.chars)
    expect(pe.raw(boot)[:8] == struct.pack("<II", 0x1BADB002, 3), "fs_full: @used BOOT_HDR bytes missing from .boot: %r" % pe.raw(boot)[:16])
    fwdata = pe.section(".fwdata")
    expect(fwdata.chars & IMAGE_SCN_MEM_WRITE and fwdata.chars & IMAGE_SCN_MEM_READ and not fwdata.chars & IMAGE_SCN_MEM_EXECUTE,
           "fs_full: .fwdata must be read-write data, got 0x%X" % fwdata.chars)
    expect(pe.raw(fwdata)[:4] == struct.pack("<I", 5), "fs_full: .fwdata initial bytes %r" % pe.raw(fwdata)[:4])
    fwtext = pe.section(".fwtext")
    expect(fwtext.chars & IMAGE_SCN_CNT_CODE and fwtext.chars & IMAGE_SCN_MEM_EXECUTE and not fwtext.chars & IMAGE_SCN_MEM_WRITE,
           "fs_full: .fwtext must be executable code, got 0x%X" % fwtext.chars)
    bss = pe.section(".bss")
    expect(bss.rawptr == 0 and bss.rawsize == 0 and bss.vsize >= 32, "fs_full: .bss must be zero-fill (vsize>=32, no file bytes): %s" % vars(bss))
    expect(struct.pack("<IIII", 10, 20, 30, 40) in pe.raw(pe.section(".rdata")), "fs_full: lookup table missing from .rdata")
    expect(pe.section_of_rva(pe.entry_rva).name == ".text", "fs_full: entry not in .text")
    rc, _o, _e = run([str(exe)], expect_rc=None)
    expect(rc == 135, "fs_full: exit code %d, expected 135" % rc)
    rc_i, _o, _e = run([compiler, "run", "--interp"] + std_args + ["--profile", "freestanding", str(fixtures / "fs_full.ax")], expect_rc=None)
    expect(rc_i == 135, "fs_full: --interp exit code %d, expected 135" % rc_i)

    # Relocatable object: the long-enough section names survive in the COFF object and the item symbols are in them.
    obj = tmp / "fs_full.obj"
    build(compiler, std_args, fixtures / "fs_full.ax", obj, "freestanding", ["--emit=obj"])
    _rc, out, _err = run([objdump, "-h", str(obj)])
    for need in (".boot", ".fwdata", ".fwtext"):
        expect(re.search(r"\s%s\s" % re.escape(need), out) is not None, "fs_full.obj: section %s missing in objdump -h:\n%s" % (need, out))
    _rc, out, _err = run([objdump, "-t", str(obj)])
    expect(re.search(r"\bexported_triple\b", out) is not None, "fs_full.obj: @no_mangle symbol exported_triple missing")


def test_hw(compiler, std_args, tmp, objdump, fixtures):
    exe = tmp / "fs_hw.exe"
    build(compiler, std_args, fixtures / "fs_hw.ax", exe)
    pe = Pe(exe.read_bytes())
    check_no_imports(pe, exe, objdump, "fs_hw")
    rc, _o, _e = run([str(exe)], expect_rc=None)
    expect(rc == 0, "fs_hw: exit code %d, expected 0" % rc)

    obj = tmp / "fs_hw.obj"
    build(compiler, std_args, fixtures / "fs_hw.ax", obj, "freestanding", ["--emit=obj"])
    naked = disasm_function(objdump, obj, "halt_forever")
    expect("push" not in naked and "rbp" not in naked and "rsp" not in naked and "ret" not in naked,
           "@naked halt_forever must have no prologue/epilogue/ret:\n" + naked)
    expect("jmp" in naked, "@naked `loop {}` must be a jump:\n" + naked)

    for name, with_err in (("timer_isr", False), ("fault_isr", True)):
        d = disasm_function(objdump, obj, name)
        lines = [ln for ln in d.splitlines() if ln.strip()]
        pushes = [ln for ln in lines if re.search(r"\bpush\b", ln)]
        for reg in ("rax", "rcx", "rdx", "rbx", "rbp", "rsi", "rdi", "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"):
            expect(any(re.search(r"\bpush\s+%s\b" % reg, ln) for ln in pushes), "%s must preserve %s (push missing):\n%s" % (name, reg, d))
        expect(any("iretq" in ln for ln in lines), "%s must end with iretq:\n%s" % (name, d))
        expect(not any(re.search(r"\sret\b", ln) for ln in lines), "%s must not return with ret:\n%s" % (name, d))
        expect(lines[-1].strip().endswith("iretq") or "iretq" in lines[-1], "%s: iretq must be the last instruction:\n%s" % (name, d))
        if with_err:
            expect(any(re.search(r"mov\s+rdx,QWORD PTR \[rsp\+0x78\]", ln) for ln in lines), "%s must bind the CPU error code (rdx <- [rsp+0x78]):\n%s" % (name, d))
        expect(any(re.search(r"lea\s+rcx,\[rsp\+0x80\]", ln) for ln in lines), "%s must bind the hardware frame pointer (rcx <- rsp+0x80):\n%s" % (name, d))


def test_panics(compiler, std_args, tmp, objdump, fixtures):
    exe = tmp / "fs_panic_trap.exe"
    build(compiler, std_args, fixtures / "fs_panic_trap.ax", exe)
    pe = Pe(exe.read_bytes())
    check_no_imports(pe, exe, objdump, "fs_panic_trap")
    expect(b"\x0f\x0b" in pe.raw(pe.section(".text")), "fs_panic_trap: no ud2 trap in .text")
    rc, _o, _e = run([str(exe)], expect_rc=None)
    expect(rc == STATUS_ILLEGAL_INSTRUCTION, "fs_panic_trap: exit status 0x%X, expected STATUS_ILLEGAL_INSTRUCTION" % rc)
    rc_i, _o, _e = run([compiler, "run", "--interp"] + std_args + ["--profile", "freestanding", str(fixtures / "fs_panic_trap.ax")], expect_rc=None)
    expect(rc_i == 101, "fs_panic_trap: --interp panic exit code %d, expected 101" % rc_i)

    exe = tmp / "fs_panic_handler.exe"
    build(compiler, std_args, fixtures / "fs_panic_handler.ax", exe)
    _rc, out, _err = run([objdump, "-p", str(exe)])
    dlls = re.findall(r"DLL Name:\s*(\S+)", out)
    expect([d.lower() for d in dlls] == ["kernel32.dll"], "fs_panic_handler: expected only the explicit kernel32 import, got %s" % dlls)
    rc, _o, _e = run([str(exe)], expect_rc=None)
    expect(rc == 77, "fs_panic_handler: exit code %d, expected 77 (handler got message, file, line and col; 66 line, 67 col, 68 message, 69 file)" % rc)


def main(argv):
    if len(argv) < 4:
        print("usage: freestanding_image_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="fs-image-", dir=str(tmp_root)))
    fixtures = Path(__file__).resolve().parent / "fixtures"
    objdump = find_tool(["objdump", "objdump.exe"])
    std_args = []
    std_dir = root / "std"
    if std_dir.is_dir():
        std_args = ["--std-root", str(std_dir)]
    try:
        test_min(compiler, std_args, tmp, objdump, fixtures)
        test_full(compiler, std_args, tmp, objdump, fixtures)
        test_hw(compiler, std_args, tmp, objdump, fixtures)
        test_panics(compiler, std_args, tmp, objdump, fixtures)
    except OracleError as e:
        print("FREESTANDING-IMAGE-ORACLE FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("FREESTANDING-IMAGE-ORACLE ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
