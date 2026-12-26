#!/usr/bin/env python3
"""T528e (ADR-0065 D9): PE images without pins obey Windows loader limits.

usage: pe_loader_limits_oracle.py <axiomc> <tmp_dir> <repo_root>

Checks:
  1. Freestanding EXE, hosted EXE, and DLL with exact PE NumberOfSections in {93, 94, 95, 96, 97}
     and {195, 196, 197, 198} (via `@section` items):
       - independent PE header validation against Windows loader rules (1)-(4)
       - actual execution (EXEs) or LoadLibrary + call (DLLs) returning expected value
  2. Extra `.obj`, `-O1`, and `--hardened` variants at >= 95 sections (96 and 197)
  3. Extra object `.zbss` so SizeOfImage == 0x77000000 loads & runs; one page more (0x77001000)
     fails with `AX_LINK_IMAGE_TOO_LARGE` (rc=1, data.limit == 0x77000000, message contains
     1996488704) and writes no output file.

Python 3 standard library only.
"""

import ctypes
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

PAGE = 0x1000
FILE_ALIGN = 0x200
IMAGE_LIMIT = 0x77000000
MAX_SECTIONS = 65535

SECTION_COUNTS = [93, 94, 95, 96, 97, 195, 196, 197, 198]
VARIANT_COUNTS = [96, 197]

IMAGE_FILE_MACHINE_AMD64 = 0x8664
IMAGE_SYM_CLASS_EXTERNAL = 2
SCN_DATA_RW = 0xC0300040   # CNT_INITIALIZED_DATA | ALIGN_4BYTES | MEM_READ | MEM_WRITE
SCN_BSS_RW = 0xC0500080    # CNT_UNINITIALIZED_DATA | ALIGN_16BYTES | MEM_READ | MEM_WRITE


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def align_up(v, a):
    return ((v + a - 1) // a) * a


def run(cmd, timeout=300):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def check_pe_loader_rules(path, label):
    data = path.read_bytes()
    expect(len(data) >= 328 and data[:2] == b"MZ", "%s: not a PE image" % label)
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    expect(pe == 64 and data[pe:pe + 4] == b"PE\0\0", "%s: unexpected PE signature/offset %d" % (label, pe))
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    expect(struct.unpack_from("<H", data, opt)[0] == 0x20B, "%s: not PE32+" % label)
    size_of_image = struct.unpack_from("<I", data, opt + 56)[0]
    size_of_headers = struct.unpack_from("<I", data, opt + 60)[0]
    table_end = opt + opt_size + 40 * nsec
    expect(1 <= nsec <= MAX_SECTIONS, "%s: bad NumberOfSections %d" % (label, nsec))
    expect(size_of_headers >= table_end and size_of_headers % FILE_ALIGN == 0,
           "%s: bad SizeOfHeaders 0x%X (table_end=0x%X)" % (label, size_of_headers, table_end))
    expected_rva = align_up(size_of_headers, PAGE)
    for i in range(nsec):
        name, vsize, rva, raw_size, raw_ptr = struct.unpack_from("<8sIIII", data, opt + opt_size + 40 * i)
        nm = name.rstrip(b"\0").decode("ascii", "replace")
        expect(vsize > 0, "%s: section %s has zero VirtualSize" % (label, nm))
        expect(rva == expected_rva, "%s: section %s RVA 0x%X != expected 0x%X" % (label, nm, rva, expected_rva))
        expect(raw_size == 0 or raw_ptr >= size_of_headers,
               "%s: section %s raw_ptr 0x%X < SizeOfHeaders 0x%X" % (label, nm, raw_ptr, size_of_headers))
        expected_rva = rva + align_up(vsize, PAGE)
    expect(size_of_image == expected_rva,
           "%s: SizeOfImage 0x%X != expected end 0x%X" % (label, size_of_image, expected_rva))
    expect(size_of_image <= IMAGE_LIMIT,
           "%s: SizeOfImage 0x%X exceeds limit 0x%X" % (label, size_of_image, IMAGE_LIMIT))
    return nsec, size_of_headers, size_of_image


def make_extra_data_obj(path, sec_name=".xdata2", sym_name="ax_ext_d", size=16):
    """Minimal COFF x64 object contributing one small initialized section."""
    raw = b"\x01" * size
    name_b = sec_name.encode("ascii")
    assert len(name_b) <= 8
    sym_b = sym_name.encode("ascii")
    assert len(sym_b) <= 8
    raw_ptr = 20 + 40
    sym_ptr = raw_ptr + size
    hdr = struct.pack("<HHIIIHH", IMAGE_FILE_MACHINE_AMD64, 1, 0, sym_ptr, 1, 0, 0)
    shdr = struct.pack("<8sIIIIIIHHI", name_b.ljust(8, b"\0"), 0, 0, size, raw_ptr, 0, 0, 0, 0, SCN_DATA_RW)
    sym = struct.pack("<8sIhHBB", sym_b.ljust(8, b"\0"), 0, 1, 0, IMAGE_SYM_CLASS_EXTERNAL, 0)
    path.write_bytes(hdr + shdr + raw + sym + struct.pack("<I", 4))


def make_extra_bss_obj(path, bss_size, sec_name=".zbss", sym_name="ax_zbss"):
    """Minimal COFF x64 object contributing one uninitialized section of `bss_size` bytes."""
    name_b = sec_name.encode("ascii")
    assert len(name_b) <= 8
    sym_b = sym_name.encode("ascii")
    assert len(sym_b) <= 8
    sym_ptr = 20 + 40
    hdr = struct.pack("<HHIIIHH", IMAGE_FILE_MACHINE_AMD64, 1, 0, sym_ptr, 1, 0, 0)
    shdr = struct.pack("<8sIIIIIIHHI", name_b.ljust(8, b"\0"), 0, 0, bss_size, 0, 0, 0, 0, 0, SCN_BSS_RW)
    sym = struct.pack("<8sIhHBB", sym_b.ljust(8, b"\0"), 0, 1, 0, IMAGE_SYM_CLASS_EXTERNAL, 0)
    path.write_bytes(hdr + shdr + sym + struct.pack("<I", 4))


def gen_sections_src(count):
    lines = []
    for i in range(count):
        lines.append('@used @section(".s%03d")\npub static SEC_V_%03d: u32 = %du32;\n' % (i, i, (i + 1)))
    return "\n".join(lines)


def gen_freestanding_src(count):
    return (
        "module fs_lim\n\n"
        + gen_sections_src(count)
        + "\n@entry\npub fn _start() -> i32 {\n    return 42i32;\n}\n"
    )


def gen_hosted_src(count):
    return (
        "module host_lim\n\n"
        + gen_sections_src(count)
        + "\npub fn main() -> i32 {\n    return 43;\n}\n"
    )


def gen_dll_src(count):
    return (
        "module dll_lim\n\n"
        + gen_sections_src(count)
        + "\n@export\npub fn dll_ret(a: i32, b: i32) -> i32 {\n    return a + b + 10;\n}\n"
    )


def call_dll(dll_path, label):
    # Load via LoadLibraryW and call exported `dll_ret(15, 20) -> 45`, then free handle.
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.FreeLibrary.argtypes = [ctypes.c_void_p]
    k32.FreeLibrary.restype = ctypes.c_int
    try:
        lib = ctypes.WinDLL(str(dll_path))
    except OSError as e:
        raise OracleError("%s: WinDLL load failed: %s" % (label, e))
    try:
        fn = lib.dll_ret
        fn.argtypes = [ctypes.c_int32, ctypes.c_int32]
        fn.restype = ctypes.c_int32
        got = fn(15, 20)
        expect(got == 45, "%s: dll_ret(15, 20) returned %d, expected 45" % (label, got))
    finally:
        k32.FreeLibrary(lib._handle)


def run_exe(exe_path, expected_rc, label):
    try:
        r = subprocess.run([str(exe_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    except OSError as e:
        raise OracleError("%s: exe failed to load/run: %s" % (label, e))
    expect(r.returncode == expected_rc, "%s: rc=%d, expected %d" % (label, r.returncode, expected_rc))


def first_diag(err, code, label):
    try:
        doc = json.loads(err)
    except ValueError:
        raise OracleError("%s: stderr is not JSON:\n%s" % (label, err[:1500]))
    diags = doc.get("diagnostics", [])
    expect(diags, "%s: no diagnostics in:\n%s" % (label, err[:1500]))
    d = diags[0]
    expect(d["code"] == code, "%s: expected %s, got %s: %s" % (label, code, d["code"], d.get("message")))
    return d


def build_and_verify(compiler, std_args, tmp, kind, target_nsec, base_nsec, extra_flags, extra_obj=None, tag=""):
    extra_from_obj = 1 if extra_obj is not None else 0
    custom = target_nsec - base_nsec - extra_from_obj
    expect(custom >= 0, "%s: negative custom section count (%d)" % (tag, custom))
    stem = "%s_%d%s" % (kind, target_nsec, ("_" + tag) if tag else "")
    src = tmp / (stem + ".ax")
    if kind == "freestanding":
        src.write_text(gen_freestanding_src(custom), encoding="utf-8", newline="\n")
        out = tmp / (stem + ".exe")
        cmd = [compiler, "build"] + std_args + ["--profile", "freestanding"] + extra_flags + ["-o", str(out), str(src)]
    elif kind == "hosted":
        src.write_text(gen_hosted_src(custom), encoding="utf-8", newline="\n")
        out = tmp / (stem + ".exe")
        cmd = [compiler, "build"] + std_args + extra_flags + ["-o", str(out), str(src)]
    elif kind == "dll":
        src.write_text(gen_dll_src(custom), encoding="utf-8", newline="\n")
        out = tmp / (stem + ".dll")
        cmd = [compiler, "build"] + std_args + ["--kind", "dll"] + extra_flags + ["-o", str(out), str(src)]
    else:
        raise AssertionError(kind)
    if extra_obj is not None:
        cmd.append(str(extra_obj))
    rc, so, se = run(cmd)
    expect(rc == 0 and out.is_file(), "%s: build failed (rc=%d):\n%s%s" % (stem, rc, so[:1000], se[:1000]))
    nsec, hdrs, img = check_pe_loader_rules(out, stem)
    expect(nsec == target_nsec, "%s: got NumberOfSections=%d, expected %d" % (stem, nsec, target_nsec))
    if target_nsec >= 95:
        expect(hdrs >= 0x1200, "%s: expected SizeOfHeaders >= 0x1200 for %d sections, got 0x%X" % (stem, nsec, hdrs))
    if kind == "freestanding":
        run_exe(out, 42, stem)
    elif kind == "hosted":
        run_exe(out, 43, stem)
    else:
        call_dll(out, stem)


def measure_base_nsec(compiler, std_args, tmp, kind, extra_flags):
    stem = "base_%s_%s" % (kind, "_".join(extra_flags).replace("-", ""))
    src = tmp / (stem + ".ax")
    if kind == "freestanding":
        src.write_text(gen_freestanding_src(0), encoding="utf-8", newline="\n")
        out = tmp / (stem + ".exe")
        cmd = [compiler, "build"] + std_args + ["--profile", "freestanding"] + extra_flags + ["-o", str(out), str(src)]
    elif kind == "hosted":
        src.write_text(gen_hosted_src(0), encoding="utf-8", newline="\n")
        out = tmp / (stem + ".exe")
        cmd = [compiler, "build"] + std_args + extra_flags + ["-o", str(out), str(src)]
    else:
        src.write_text(gen_dll_src(0), encoding="utf-8", newline="\n")
        out = tmp / (stem + ".dll")
        cmd = [compiler, "build"] + std_args + ["--kind", "dll"] + extra_flags + ["-o", str(out), str(src)]
    rc, so, se = run(cmd)
    expect(rc == 0 and out.is_file(), "%s: baseline build failed (rc=%d):\n%s%s" % (stem, rc, so[:1000], se[:1000]))
    nsec, _hdrs, _img = check_pe_loader_rules(out, stem)
    return nsec


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="pe-loader-limits-", dir=str(tmp_root)))
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []

    try:
        extra_obj = tmp / "extra_data.obj"
        make_extra_data_obj(extra_obj)

        # ---- 1. Exact section counts 93..97 and 195..198 for freestanding EXE, hosted EXE, and DLL
        for kind in ("freestanding", "hosted", "dll"):
            base_n = measure_base_nsec(compiler, std_args, tmp, kind, [])
            for target_n in SECTION_COUNTS:
                build_and_verify(compiler, std_args, tmp, kind, target_n, base_n, [], tag="std")

            # ---- 2. Extra .obj, -O1, and --hardened at 96 and 197 sections
            for target_n in VARIANT_COUNTS:
                build_and_verify(compiler, std_args, tmp, kind, target_n, base_n, [], extra_obj=extra_obj, tag="obj")
                build_and_verify(compiler, std_args, tmp, kind, target_n, base_n, ["-O1"], tag="o1")
                base_h = measure_base_nsec(compiler, std_args, tmp, kind, ["--hardened"])
                build_and_verify(compiler, std_args, tmp, kind, target_n, base_h, ["--hardened"], tag="hard")

        # ---- 3. Exact SizeOfImage == 0x77000000 loads & runs; +1 page fails with AX_LINK_IMAGE_TOO_LARGE
        bss_probe_src = tmp / "bss_app.ax"
        bss_probe_src.write_text(
            "module bss_app\n\npub fn main() -> i32 {\n    return 55;\n}\n",
            encoding="utf-8",
            newline="\n",
        )
        # Measure SizeOfImage with a 1-page .zbss first, then compute the exact size for 0x77000000.
        probe_obj = tmp / "zbss_probe.obj"
        make_extra_bss_obj(probe_obj, PAGE)
        probe_exe = tmp / "bss_probe.exe"
        rc, so, se = run([compiler, "build"] + std_args + ["-o", str(probe_exe), str(bss_probe_src), str(probe_obj)])
        expect(rc == 0 and probe_exe.is_file(), "bss probe build failed (rc=%d):\n%s%s" % (rc, so, se))
        _n, _h, probe_img = check_pe_loader_rules(probe_exe, "bss_probe")
        exact_bss = IMAGE_LIMIT - probe_img + PAGE

        exact_obj = tmp / "zbss_exact.obj"
        make_extra_bss_obj(exact_obj, exact_bss)
        exact_exe = tmp / "bss_exact.exe"
        rc, so, se = run([compiler, "build"] + std_args + ["-o", str(exact_exe), str(bss_probe_src), str(exact_obj)])
        expect(rc == 0 and exact_exe.is_file(), "exact 0x77000000 build failed (rc=%d):\n%s%s" % (rc, so, se))
        _n, _h, exact_img = check_pe_loader_rules(exact_exe, "bss_exact")
        expect(exact_img == IMAGE_LIMIT, "exact SizeOfImage 0x%X != 0x%X" % (exact_img, IMAGE_LIMIT))
        run_exe(exact_exe, 55, "bss_exact")

        over_obj = tmp / "zbss_over.obj"
        make_extra_bss_obj(over_obj, exact_bss + PAGE)
        over_exe = tmp / "bss_over.exe"
        if over_exe.exists():
            over_exe.unlink()
        rc, so, se = run([compiler, "build", "--json"] + std_args + ["-o", str(over_exe), str(bss_probe_src), str(over_obj)])
        expect(rc == 1, "over-limit 0x77001000 returned rc=%d, expected 1" % rc)
        expect(not over_exe.exists(), "over-limit 0x77001000 wrote an output file")
        d = first_diag(se, "AX_LINK_IMAGE_TOO_LARGE", "bss_over")
        expect(d["data"].get("size_of_image") == IMAGE_LIMIT + PAGE,
               "bss_over size_of_image %r != %d" % (d["data"].get("size_of_image"), IMAGE_LIMIT + PAGE))
        expect(d["data"].get("limit") == IMAGE_LIMIT,
               "bss_over limit %r != %d" % (d["data"].get("limit"), IMAGE_LIMIT))
        expect(str(IMAGE_LIMIT) in d["message"],
               "bss_over message lacks %d: %s" % (IMAGE_LIMIT, d["message"]))
    except OracleError as e:
        print("PE-LOADER-LIMITS FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("PE-LOADER-LIMITS ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
