#!/usr/bin/env python3
"""E13.3 conformance oracle (T515): certifies CRT-free, zero-DLL-import PE32+ images,
custom @section placement, @used retention, @naked prologue suppression, extern "interrupt"
GPR preservation + IRETQ epilogue, and native-vs-interp agreement for the E13.3 suite.

Python 3 standard library only. A missing GNU `objdump` is a FAIL (ADR-0034).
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
IMAGE_SCN_MEM_EXECUTE = 0x20000000
IMAGE_SCN_MEM_READ = 0x40000000
IMAGE_SCN_MEM_WRITE = 0x80000000


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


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
        raise OracleError(
            "command %s: rc=%d (expected %d)\nstdout: %s\nstderr: %s"
            % (cmd, r.returncode, expect_rc, out[:800], err[:800])
        )
    return (r.returncode & 0xFFFFFFFF if r.returncode < 0 else r.returncode), out, err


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
        expect(data[:2] == b"MZ", "not an MZ image")
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        expect(data[pe_off:pe_off + 4] == b"PE\0\0", "missing PE signature")
        (_machine, nsec, _ts, _sym, _nsym, opt_size, _chars) = struct.unpack_from("<HHIIIHH", data, pe_off + 4)
        opt = pe_off + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        expect(magic == 0x20B, "not a PE32+ image (magic 0x%X)" % magic)
        self.entry_rva = struct.unpack_from("<I", data, opt + 16)[0]
        ndir = struct.unpack_from("<I", data, opt + 108)[0]
        self.dirs = [struct.unpack_from("<II", data, opt + 112 + 8 * i) for i in range(ndir)]
        sec_off = opt + opt_size
        self.sections = []
        for i in range(nsec):
            (name, vsize, rva, rawsize, rawptr, _r, _l, _nr, _nl, ch) = struct.unpack_from(
                "<8sIIIIIIHHI", data, sec_off + 40 * i
            )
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


def build(compiler, std_args, src, out, profile="freestanding", extra=(), cwd=None):
    cmd = [compiler, "build"] + std_args + ["--profile", profile] + list(extra) + ["-o", str(out), str(src)]
    run(cmd, cwd=cwd)
    expect(Path(out).exists(), "build exited 0 but wrote no output: %s" % out)


def check_zero_dll_imports(pe, exe, objdump, label):
    expect(len(pe.dirs) > 1 and pe.dirs[1] == (0, 0), "%s: Import Directory must be (0,0), got %s" % (label, pe.dirs[1:2]))
    expect(len(pe.dirs) > 12 and pe.dirs[12] == (0, 0), "%s: IAT Directory must be (0,0), got %s" % (label, pe.dirs[12:13]))
    expect(pe.section(".idata") is None, "%s: unexpected .idata section in %s" % (label, [s.name for s in pe.sections]))
    _rc, out, _err = run([objdump, "-p", str(exe)])
    expect("DLL Name:" not in out, "%s: objdump -p found DLL imports:\n%s" % (label, out[-600:]))
    upper = out.upper()
    for dll in ("KERNEL32", "MSVCRT", "UCRTBASE", "VCRUNTIME"):
        expect(dll not in upper, "%s: objdump -p mentions %s" % (label, dll))


def disasm_function(objdump, obj, name):
    _rc, out, _err = run([objdump, "-d", "-M", "intel", str(obj)])
    m = re.search(r"^[0-9a-f]+ <%s>:\n((?:[ \t]+[0-9a-f]+:.*(?:\n|\Z))+)" % re.escape(name), out, re.M)
    expect(m is not None, "function %s not found in objdump -d output:\n%s" % (name, out[:1500]))
    return m.group(1)


def audit_boot_ring_buffer(compiler, std_args, tmp, objdump, suite_dir):
    src = suite_dir / "boot_ring_buffer.ax"
    exe = tmp / "boot_ring_buffer.exe"
    build(compiler, std_args, src, exe, "freestanding")
    pe = Pe(exe.read_bytes())
    check_zero_dll_imports(pe, exe, objdump, "boot_ring_buffer")

    # Section layout: standard sections + sorted custom sections (.boothdr, .fwdata, .fwtext).
    names = [s.name for s in pe.sections]
    for need in (".text", ".rdata", ".data", ".bss", ".boothdr", ".fwdata", ".fwtext"):
        expect(need in names, "boot_ring_buffer: missing section %s (have %s)" % (need, names))
    std_names = (".text", ".rdata", ".data", ".bss")
    custom = [n for n in names if n not in std_names]
    expect(custom == sorted(custom), "boot_ring_buffer: custom sections not sorted: %s" % custom)
    last_std = max(names.index(n) for n in std_names)
    expect(all(names.index(n) > last_std for n in custom), "boot_ring_buffer: custom sections before std: %s" % names)

    boothdr = pe.section(".boothdr")
    expect(
        (boothdr.chars & IMAGE_SCN_CNT_INITIALIZED_DATA)
        and (boothdr.chars & IMAGE_SCN_MEM_READ)
        and not (boothdr.chars & IMAGE_SCN_MEM_WRITE)
        and not (boothdr.chars & IMAGE_SCN_MEM_EXECUTE),
        "boot_ring_buffer: .boothdr flags invalid: 0x%X" % boothdr.chars,
    )
    expect(
        pe.raw(boothdr)[:12] == struct.pack("<III", 0x1BADB002, 7, 0x00010000),
        "boot_ring_buffer: @used BOOT_HDR bytes mismatch: %r" % pe.raw(boothdr)[:16],
    )
    fwdata = pe.section(".fwdata")
    expect(
        (fwdata.chars & IMAGE_SCN_MEM_READ)
        and (fwdata.chars & IMAGE_SCN_MEM_WRITE)
        and not (fwdata.chars & IMAGE_SCN_MEM_EXECUTE),
        "boot_ring_buffer: .fwdata flags invalid: 0x%X" % fwdata.chars,
    )
    fwtext = pe.section(".fwtext")
    expect(
        (fwtext.chars & IMAGE_SCN_CNT_CODE)
        and (fwtext.chars & IMAGE_SCN_MEM_EXECUTE)
        and not (fwtext.chars & IMAGE_SCN_MEM_WRITE),
        "boot_ring_buffer: .fwtext flags invalid: 0x%X" % fwtext.chars,
    )
    bss = pe.section(".bss")
    expect(bss.rawptr == 0 and bss.rawsize == 0 and bss.vsize >= 128, "boot_ring_buffer: .bss invalid: %s" % vars(bss))
    expect(pe.section_of_rva(pe.entry_rva).name == ".text", "boot_ring_buffer: entry not in .text")

    # Native vs --interp agreement.
    rc, _o, _e = run([str(exe)], expect_rc=None)
    expect(rc == 73, "boot_ring_buffer: native exit %d, expected 73" % rc)
    rc_i, _o, _e = run([compiler, "run", "--interp"] + std_args + ["--profile", "freestanding", str(src)], expect_rc=None)
    expect(rc_i == 73, "boot_ring_buffer: --interp exit %d, expected 73" % rc_i)

    # Object-level verification of @naked, @no_mangle, and extern "interrupt" (all GPRs + iretq).
    obj = tmp / "boot_ring_buffer.obj"
    build(compiler, std_args, src, obj, "freestanding", ["--emit=obj"])
    _rc, sym_out, _err = run([objdump, "-t", str(obj)])
    for sym in ("_start", "fw_checksum_step"):
        expect(re.search(r"\b%s\b" % re.escape(sym), sym_out) is not None, "boot_ring_buffer.obj: missing @no_mangle symbol %s" % sym)

    naked = disasm_function(objdump, obj, "halt_stub")
    expect(
        "push" not in naked and "rbp" not in naked and "rsp" not in naked and "ret" not in naked,
        "@naked halt_stub must have no prologue/epilogue/ret:\n" + naked,
    )
    expect("jmp" in naked, "@naked halt_stub loop {} must emit jmp:\n" + naked)

    for fn_name in ("timer_irq", "fault_irq"):
        d = disasm_function(objdump, obj, fn_name)
        lines = [ln for ln in d.splitlines() if ln.strip()]
        pushes = [ln for ln in lines if re.search(r"\bpush\b", ln)]
        for reg in ("rax", "rcx", "rdx", "rbx", "rbp", "rsi", "rdi", "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"):
            expect(any(re.search(r"\bpush\s+%s\b" % reg, ln) for ln in pushes), "%s must preserve %s:\n%s" % (fn_name, reg, d))
        expect(any("iretq" in ln for ln in lines), "%s must end with iretq:\n%s" % (fn_name, d))
        expect(not any(re.search(r"\sret\b", ln) for ln in lines), "%s must not return with ret:\n%s" % (fn_name, d))


def audit_kernel_and_composition(compiler, std_args, tmp, objdump, suite_dir):
    cases = (
        ("kernel_profile_boot.ax", "kernel", 59, ".kboot"),
        ("runtime_composition_alloc_dma.ax", "freestanding", 84, None),
    )
    for filename, profile, expected_rc, custom_sec in cases:
        src = suite_dir / filename
        exe = tmp / (src.stem + ".exe")
        build(compiler, std_args, src, exe, profile)
        pe = Pe(exe.read_bytes())
        check_zero_dll_imports(pe, exe, objdump, filename)
        if custom_sec is not None:
            expect(pe.section(custom_sec) is not None, "%s: missing custom section %s" % (filename, custom_sec))
        rc, _o, _e = run([str(exe)], expect_rc=None)
        expect(rc == expected_rc, "%s: native exit %d, expected %d" % (filename, rc, expected_rc))
        rc_i, _o, _e = run([compiler, "run", "--interp"] + std_args + ["--profile", profile, str(src)], expect_rc=None)
        expect(rc_i == expected_rc, "%s: --interp exit %d, expected %d" % (filename, rc_i, expected_rc))


def audit_panic_handler(compiler, std_args, tmp, objdump, suite_dir, root):
    src = suite_dir / "panic_handler_ring_info.ax"
    rel_src = src.relative_to(root).as_posix()
    exe = tmp / "panic_handler_ring_info.exe"
    build(compiler, std_args, rel_src, exe, "freestanding", cwd=str(root))
    _rc, out, _err = run([objdump, "-p", str(exe)])
    dlls = [d.lower() for d in re.findall(r"DLL Name:\s*(\S+)", out)]
    expect(dlls == ["kernel32.dll"], "panic_handler_ring_info: expected only explicit kernel32.dll, got %s" % dlls)
    rc, _o, _e = run([str(exe)], expect_rc=None)
    expect(rc == 77, "panic_handler_ring_info: native exit %d, expected 77" % rc)


def main(argv):
    if len(argv) < 4:
        print("usage: freestanding_pe_audit_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="e13-3-audit-", dir=str(tmp_root)))
    suite_dir = Path(__file__).resolve().parent
    objdump = find_tool(["objdump", "objdump.exe"])
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []
    try:
        audit_boot_ring_buffer(compiler, std_args, tmp, objdump, suite_dir)
        audit_kernel_and_composition(compiler, std_args, tmp, objdump, suite_dir)
        audit_panic_handler(compiler, std_args, tmp, objdump, suite_dir, root)
    except OracleError as e:
        print("E13-3-PE-AUDIT FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("E13-3-PE-AUDIT ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
