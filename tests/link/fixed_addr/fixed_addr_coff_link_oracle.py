#!/usr/bin/env python3
"""End-to-end COFF/linker/raw-binary oracle for T528 (SPEC-55 AXS-ADR-022/023).

Compiles an Axiom driver against `compiler.obj` and `compiler.link` and verifies:
  1. COFF writer emits `IMAGE_SYM_ABSOLUTE` (SectionNumber = -1, `(sec -1)` in GNU `objdump -t`)
     for overlay symbols with zero section bytes emitted.
  2. COFF writer emits pinned VMA section headers (`.at.text.reset`, `.at.data.vecs`) with
     exact non-zero `VirtualAddress` values accepted by `objdump -h`.
  3. Linker resolves `IMAGE_SYM_ABSOLUTE` relocations (`IMAGE_REL_AMD64_ADDR64`) to the exact
     absolute address without adding `image_base`.
  4. Linker rejects cross-object pinned VMA overlaps with `AX_LINK_AT_OVERLAP`.
  5. Freestanding raw binary image writer (`linker_emit_raw_binary_image` /
     `pe_link_raw_binary_coff_buffers_to_buf`) places pinned sections at file offset
     `A_i - A_min` with deterministic `0x00` gap fill.

Python 3 standard library only. A missing `objdump` is a FAIL.
"""

import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


MODULES = [
    ("compiler.kernel.id", "compiler"),
    ("compiler.kernel.hash", "compiler"),
    ("compiler.kernel.arena", "compiler"),
    ("compiler.kernel.interner", "compiler"),
    ("compiler.source.span", "compiler"),
    ("compiler.source.manager", "compiler"),
    ("compiler.diag.code", "compiler"),
    ("compiler.diag.emitter", "compiler"),
    ("compiler.obj.coff", "compiler"),
    ("compiler.obj.writer", "compiler"),
    ("compiler.obj", "compiler"),
    ("compiler.link.pe", "compiler"),
    ("compiler.link.import", "compiler"),
    ("compiler.link.linker", "compiler"),
    ("compiler.link", "compiler"),
]

MAIN_SRC = r'''
module t528_fixed_addr_coff_link

use host_intrinsics.open
use host_intrinsics.write
use host_intrinsics.close
use compiler.link.AX_LINK_AT_OVERLAP
use compiler.diag.emitter.DiagSink
use compiler.diag.emitter.diag_sink_new
use compiler.diag.emitter.diag_sink_free
use compiler.obj.CoffBuf
use compiler.obj.coff_buf_with_capacity
use compiler.obj.coff_buf_free
use compiler.obj.objmodel_new
use compiler.obj.objmodel_free
use compiler.obj.objmodel_add_pinned_section_bytes
use compiler.obj.objmodel_add_absolute_symbol_str
use compiler.obj.objmodel_add_symbol_str
use compiler.obj.objmodel_section_add_byte
use compiler.obj.objmodel_section_add_reloc
use compiler.obj.AX_SEC_CODE
use compiler.obj.AX_SEC_DATA
use compiler.obj.AX_SEC_FLAG_READ
use compiler.obj.AX_SEC_FLAG_WRITE
use compiler.obj.AX_SEC_FLAG_EXEC
use compiler.obj.AX_RELOC_X86_64_64
use compiler.obj.SYM_GLOBAL
use compiler.obj.SectionId
use compiler.obj.coff_write_to_buf
use compiler.link.linker_diag_code_at
use compiler.link.pe_link_raw_binary_coff_buffers_to_buf

@intrinsic unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }
@intrinsic unsafe fn address_of_mut<T>(val: T) -> *mut T { 0 as *mut T }

unsafe fn ptr_from_mut<T>(v: mut_view<T>) -> *mut T {
    address_of_mut(*v)
}

fn lit_ptr(s: Str) -> *const u8 {
    unsafe { *(address_of(s) as *const *const u8) }
}

fn write_file(path: Str, p: *const u8, n: usize) -> bool {
    let pp: *const u8 = unsafe { *(address_of(path) as *const *const u8) };
    let h = unsafe { open(pp, len(path), 1u32) };
    if h < 0i64 {
        return false;
    }
    let wrote = unsafe { write(h, p, n) };
    let _ = close(h);
    wrote == (n as i64)
}

pub fn main() -> i32 {
    // --- Object 1: absolute overlay symbols + pinned .at.data at 0x1000 holding an ADDR64 to UART0 ---
    let mut m1 = objmodel_new();
    let uart_sym = objmodel_add_absolute_symbol_str(mut_view(m1), "UART0", 0x40001000u64, 16u64, SYM_GLOBAL);
    let _rom_sym = objmodel_add_absolute_symbol_str(mut_view(m1), "rom_crc32", 0xFFFF0400u64, 0u64, SYM_GLOBAL);
    let sec1 = objmodel_add_pinned_section_bytes(
        mut_view(m1),
        lit_ptr(".at.data"),
        8,
        AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE,
        4u32,
        0x1000u64
    );
    let mut k: usize = 0;
    while k < 8 {
        objmodel_section_add_byte(mut_view(m1), SectionId { v: sec1.v }, 0u8);
        k = k + 1;
    }
    objmodel_section_add_reloc(mut_view(m1), SectionId { v: sec1.v }, 0u32, AX_RELOC_X86_64_64, uart_sym, 0i64);
    let _vecs = objmodel_add_symbol_str(mut_view(m1), "vecs", SectionId { v: sec1.v }, 0u64, 8u64, SYM_GLOBAL);

    let mut obj1_buf = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m1), mut_view(obj1_buf)) { return 10; }
    if !write_file("obj1.obj", obj1_buf.ptr as *const u8, obj1_buf.len) { return 11; }

    // --- Object 2: non-overlapping pinned .at.text at 0x1020 (AA BB CC C3) ---
    let mut m2 = objmodel_new();
    let sec2 = objmodel_add_pinned_section_bytes(
        mut_view(m2),
        lit_ptr(".at.text"),
        8,
        AX_SEC_CODE,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_EXEC,
        4u32,
        0x1020u64
    );
    objmodel_section_add_byte(mut_view(m2), SectionId { v: sec2.v }, 0xAAu8);
    objmodel_section_add_byte(mut_view(m2), SectionId { v: sec2.v }, 0xBBu8);
    objmodel_section_add_byte(mut_view(m2), SectionId { v: sec2.v }, 0xCCu8);
    objmodel_section_add_byte(mut_view(m2), SectionId { v: sec2.v }, 0xC3u8);
    let _reset = objmodel_add_symbol_str(mut_view(m2), "reset", SectionId { v: sec2.v }, 0u64, 4u64, SYM_GLOBAL);
    let mut obj2_buf = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m2), mut_view(obj2_buf)) { return 12; }

    // Link obj1 + obj2 -> raw binary [0x1000, 0x1024) = 36 bytes
    let mut objs_ok: [2]*const u8 = [obj1_buf.ptr as *const u8, obj2_buf.ptr as *const u8];
    let mut lens_ok: [2]usize = [obj1_buf.len, obj2_buf.len];
    let pobjs_ok = unsafe { address_of_mut(objs_ok[0]) };
    let plens_ok = unsafe { address_of_mut(lens_ok[0]) };
    let mut raw_buf = coff_buf_with_capacity(128);
    let mut diag_ok = diag_sink_new();
    let diag_ok_ptr = unsafe { ptr_from_mut(mut_view(diag_ok)) };
    let ok_link = pe_link_raw_binary_coff_buffers_to_buf(
        pobjs_ok as *const *const u8,
        plens_ok as *const usize,
        2,
        mut_view(raw_buf),
        diag_ok_ptr
    );
    if !ok_link { return 20; }
    if !write_file("out.bin", raw_buf.ptr as *const u8, raw_buf.len) { return 21; }

    // --- Object 3: overlapping pinned .at.data at 0x1004 (overlaps obj1 [0x1000, 0x1008)) ---
    let mut m3 = objmodel_new();
    let sec3 = objmodel_add_pinned_section_bytes(
        mut_view(m3),
        lit_ptr(".at.data"),
        8,
        AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE,
        4u32,
        0x1004u64
    );
    objmodel_section_add_byte(mut_view(m3), SectionId { v: sec3.v }, 1u8);
    objmodel_section_add_byte(mut_view(m3), SectionId { v: sec3.v }, 2u8);
    objmodel_section_add_byte(mut_view(m3), SectionId { v: sec3.v }, 3u8);
    objmodel_section_add_byte(mut_view(m3), SectionId { v: sec3.v }, 4u8);
    let mut obj3_buf = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m3), mut_view(obj3_buf)) { return 13; }

    let mut objs_bad: [2]*const u8 = [obj1_buf.ptr as *const u8, obj3_buf.ptr as *const u8];
    let mut lens_bad: [2]usize = [obj1_buf.len, obj3_buf.len];
    let pobjs_bad = unsafe { address_of_mut(objs_bad[0]) };
    let plens_bad = unsafe { address_of_mut(lens_bad[0]) };
    let mut bad_buf = coff_buf_with_capacity(64);
    let mut diag_bad = diag_sink_new();
    let diag_bad_ptr = unsafe { ptr_from_mut(mut_view(diag_bad)) };
    let bad_link = pe_link_raw_binary_coff_buffers_to_buf(
        pobjs_bad as *const *const u8,
        plens_bad as *const usize,
        2,
        mut_view(bad_buf),
        diag_bad_ptr
    );
    if bad_link { return 30; }
    if diag_bad.len == 0 { return 31; }
    if linker_diag_code_at(view(diag_bad), 0) != AX_LINK_AT_OVERLAP { return 32; }

    coff_buf_free(mut_view(obj1_buf));
    coff_buf_free(mut_view(obj2_buf));
    coff_buf_free(mut_view(obj3_buf));
    coff_buf_free(mut_view(raw_buf));
    coff_buf_free(mut_view(bad_buf));
    diag_sink_free(mut_view(diag_ok));
    diag_sink_free(mut_view(diag_bad));
    objmodel_free(mut_view(m1));
    objmodel_free(mut_view(m2));
    objmodel_free(mut_view(m3));
    0
}
'''


def build_driver_source(root):
    # Same module assembly as the tests/selfhost bundle generators: the REAL compiler/obj + compiler/link sources.
    sys.path.insert(0, str(Path(root) / "tests" / "selfhost"))
    import bundle_common as bc  # noqa: E402
    prelude = bc.build_prelude_text(include_sym_pad=True, sym_pad_count=800, include_std_sys=True, root=str(root))
    mods = bc.assemble_compiler_modules(MODULES, root=str(root))
    return prelude + "\n" + mods + "\n" + MAIN_SRC


def find_tool(names):
    path_env = os.environ.get("PATH", "")
    msys_bin = r"C:\msys64\ucrt64\bin"
    if os.path.isdir(msys_bin) and msys_bin not in path_env:
        path_env = msys_bin + os.pathsep + path_env
    for name in names:
        found = shutil.which(name, path=path_env)
        if found:
            return found
    raise RuntimeError(f"mandatory external tool not found in PATH: {names}")


def run(cmd, cwd=None):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, timeout=1500)
    out = r.stdout.decode("utf-8", "replace")
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 0:
        raise RuntimeError(f"command {cmd} failed rc={r.returncode}\nstdout:\n{out}\nstderr:\n{err}")
    return out, err


def main(argv):
    if len(argv) < 4:
        print("usage: fixed_addr_coff_link_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="fixed-addr-link-", dir=str(tmp_root)))
    try:
        objdump = find_tool(["objdump", "objdump.exe"])
        driver_ax = tmp / "driver.ax"
        driver_exe = tmp / "driver.exe"
        driver_ax.write_text(build_driver_source(root), encoding="utf-8", newline="\n")

        std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []
        run([compiler, "build"] + std_args + ["-o", str(driver_exe), str(driver_ax)], cwd=str(root))
        run([str(driver_exe)], cwd=str(tmp))

        obj1 = tmp / "obj1.obj"
        out_bin = tmp / "out.bin"
        assert obj1.exists(), "obj1.obj missing"
        assert out_bin.exists(), "out.bin missing"

        # 1. Verify IMAGE_SYM_ABSOLUTE (SectionNumber = -1) via raw COFF parser AND objdump -t
        data = obj1.read_bytes()
        (_mach, nsec, _ts, symtab_off, nsym, _opt, _chars) = struct.unpack_from("<HHIIIHH", data, 0)
        assert nsec == 1, f"expected 1 section in obj1.obj, got {nsec}"
        (_name, _vsize, vma, raw_sz, _raw_ptr, _rel_ptr, _ln_ptr, _nrel, _nln, _schars) = struct.unpack_from("<8sIIIIIIHHI", data, 20)
        assert vma == 0x1000, f"expected pinned section VMA 0x1000, got 0x{vma:X}"
        assert raw_sz == 8, f"expected raw size 8, got {raw_sz}"

        abs_found = {}
        for i in range(nsym):
            off = symtab_off + 18 * i
            name_raw, val, sec_num, _ty, _sc, _naux = struct.unpack_from("<8sIhHBB", data, off)
            if sec_num == -1:
                abs_found[name_raw.rstrip(b"\0").decode("ascii")] = val
        assert abs_found.get("UART0") == 0x40001000, f"expected UART0 abs 0x40001000, got {abs_found}"

        t_out, _ = run([objdump, "-t", str(obj1)])
        assert "(sec -1)" in t_out and "0x0000000040001000 UART0" in t_out, f"objdump -t missing absolute UART0:\n{t_out}"
        h_out, _ = run([objdump, "-h", str(obj1)])
        assert ".at.data" in h_out and "00001000" in h_out, f"objdump -h missing .at.data at 0x1000:\n{h_out}"

        # 2. Verify freestanding raw binary output layout & ADDR64 absolute reloc patch
        raw = out_bin.read_bytes()
        assert len(raw) == 0x24, f"expected raw binary size 0x24 (36), got {len(raw)}"
        addr64_val = struct.unpack_from("<Q", raw, 0)[0]
        assert addr64_val == 0x40001000, f"expected ADDR64 patched to 0x40001000, got 0x{addr64_val:X}"
        assert raw[8:0x20] == b"\x00" * 0x18, f"expected 0x00 gap fill in [0x08, 0x20), got {raw[8:0x20]!r}"
        assert raw[0x20:0x24] == b"\xAA\xBB\xCC\xC3", f"expected .at.text bytes at 0x20, got {raw[0x20:0x24]!r}"

        print("FIXED-ADDR-COFF-LINK ok")
        return 0
    except Exception as e:
        print(f"FIXED-ADDR-COFF-LINK FAIL: {e}")
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
