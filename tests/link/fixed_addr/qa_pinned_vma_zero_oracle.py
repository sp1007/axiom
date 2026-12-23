#!/usr/bin/env python3
"""QA adversarial oracle for T528 (SPEC-55 AXS-ADR-022/023, ADR-0065).

Mode `zero` (default): a vector table pinned at VMA 0 (the canonical `@at(0x0000_0000)` case) must stay
pinned after a COFF round trip (writer -> linker_load_coff_object). A 32-bit VirtualAddress of 0 must not be
mistaken for "not pinned". The same layout linked from the in-memory ObjModel is the reference.

Mode `4gib`: a pinned section / absolute symbol at an address >= 4 GiB must never be silently truncated by
the COFF writer (ADR-0065 D3): the writer must refuse. (Delivered by T528a, hence xfail there.)
"""
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixed_addr_coff_link_oracle as base  # noqa: E402

HEAD = base.MAIN_SRC.split("pub fn main() -> i32 {")[0]

ZERO_MAIN = r'''
fn add_bytes(m: mut_view<ObjModel>, s: SectionId, start: u8, n: usize) {
    let mut k: usize = 0;
    while k < n {
        objmodel_section_add_byte(mut_view(*m), SectionId { v: s.v }, start + (k as u8));
        k = k + 1;
    }
}

pub fn main() -> i32 {
    // Reference: both pinned sections in ONE ObjModel, linked from memory.
    let mut mr = objmodel_new();
    let sa = objmodel_add_pinned_section_bytes(mut_view(mr), lit_ptr(".at.data"), 8, AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE, 4u32, 0x0u64);
    add_bytes(mut_view(mr), SectionId { v: sa.v }, 0x11u8, 8);
    let sb = objmodel_add_pinned_section_bytes(mut_view(mr), lit_ptr(".at.text"), 8, AX_SEC_CODE,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_EXEC, 4u32, 0x10u64);
    add_bytes(mut_view(mr), SectionId { v: sb.v }, 0xA1u8, 4);
    let mut ref_buf = coff_buf_with_capacity(64);
    let mut diag_r = diag_sink_new();
    let dr = unsafe { ptr_from_mut(mut_view(diag_r)) };
    if !pe_link_raw_binary_objmodel_to_buf(view(mr), mut_view(ref_buf), dr) { return 40; }
    if !write_file("ref.bin", ref_buf.ptr as *const u8, ref_buf.len) { return 41; }

    // Same layout through COFF objects.
    let mut m1 = objmodel_new();
    let s1 = objmodel_add_pinned_section_bytes(mut_view(m1), lit_ptr(".at.data"), 8, AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE, 4u32, 0x0u64);
    add_bytes(mut_view(m1), SectionId { v: s1.v }, 0x11u8, 8);
    let mut b1 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m1), mut_view(b1)) { return 10; }
    if !write_file("z1.obj", b1.ptr as *const u8, b1.len) { return 11; }

    let mut m2 = objmodel_new();
    let s2 = objmodel_add_pinned_section_bytes(mut_view(m2), lit_ptr(".at.text"), 8, AX_SEC_CODE,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_EXEC, 4u32, 0x10u64);
    add_bytes(mut_view(m2), SectionId { v: s2.v }, 0xA1u8, 4);
    let mut b2 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m2), mut_view(b2)) { return 12; }

    let mut objs: [2]*const u8 = [b1.ptr as *const u8, b2.ptr as *const u8];
    let mut lens: [2]usize = [b1.len, b2.len];
    let po = unsafe { address_of_mut(objs[0]) };
    let pl = unsafe { address_of_mut(lens[0]) };
    let mut out = coff_buf_with_capacity(64);
    let mut diag = diag_sink_new();
    let dp = unsafe { ptr_from_mut(mut_view(diag)) };
    if !pe_link_raw_binary_coff_buffers_to_buf(po as *const *const u8, pl as *const usize, 2, mut_view(out), dp) { return 20; }
    if !write_file("coff.bin", out.ptr as *const u8, out.len) { return 21; }
    0
}
'''

G4_MAIN = r'''
pub fn main() -> i32 {
    // Pinned section at 0x1_0000_1000 and an absolute symbol at 0x1_4000_1000 (both >= 4 GiB).
    let mut m = objmodel_new();
    let s = objmodel_add_pinned_section_bytes(mut_view(m), lit_ptr(".at.data"), 8, AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE, 4u32, 0x100001000u64);
    objmodel_section_add_byte(mut_view(m), SectionId { v: s.v }, 1u8);
    let _a = objmodel_add_absolute_symbol_str(mut_view(m), "BIGABS", 0x140001000u64, 4u64, SYM_GLOBAL);
    let mut b = coff_buf_with_capacity(512);
    let ok = coff_write_to_buf(view(m), mut_view(b));
    if ok {
        if !write_file("big.obj", b.ptr as *const u8, b.len) { return 11; }
        return 0;   // writer accepted: caller inspects the bytes
    }
    // The path writer must report the same refusal and leave no file.
    if coff_write_path_bytes(view(m), lit_ptr("big_path.obj"), 12) { return 12; }
    5               // writer refused (what ADR-0065 D3 requires)
}
'''


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    mode = argv[4] if len(argv) > 4 else "zero"
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="qa-pinned-", dir=str(tmp_root)))
    try:
        src = HEAD
        src = src.replace("use compiler.link.pe_link_raw_binary_coff_buffers_to_buf",
                          "use compiler.link.pe_link_raw_binary_coff_buffers_to_buf\nuse compiler.link.pe_link_raw_binary_objmodel_to_buf\nuse compiler.obj.ObjModel\nuse compiler.obj.writer.coff_write_path_bytes")
        full = base.build_driver_source(root).split("module t528_fixed_addr_coff_link")[0]
        full += src + (ZERO_MAIN if mode == "zero" else G4_MAIN)
        (tmp / "driver.ax").write_text(full, encoding="utf-8", newline="\n")
        std_args = ["--std-root", str(root / "std")]
        base.run([compiler, "build"] + std_args + ["-o", str(tmp / "driver.exe"), str(tmp / "driver.ax")], cwd=str(root))
        r = subprocess.run([str(tmp / "driver.exe")], cwd=str(tmp), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if mode == "zero":
            if r.returncode != 0:
                raise AssertionError(f"driver rc={r.returncode}")
            ref = (tmp / "ref.bin").read_bytes()
            exp = bytes(range(0x11, 0x19)) + b"\x00" * 8 + bytes([0xA1, 0xA2, 0xA3, 0xA4])
            assert ref == exp, f"in-memory reference wrong: {ref.hex()}"
            got = (tmp / "coff.bin").read_bytes()
            assert got == exp, f"COFF path lost the pin at VMA 0: got {got.hex()} expected {exp.hex()}"
            print("QA-PINNED-VMA-ZERO ok")
            return 0
        if r.returncode == 12:
            raise AssertionError("coff_write_path_bytes reported success for a refused model")
        if r.returncode == 5:
            assert not (tmp / "big_path.obj").exists(), "coff_write_path_bytes left a file behind"
            print("QA-PINNED-4GIB ok")
            return 0
        data = (tmp / "big.obj").read_bytes()
        vma = struct.unpack_from("<I", data, 20 + 12)[0]
        raise AssertionError(f"COFF writer accepted >=4GiB pin and wrote truncated VirtualAddress 0x{vma:X}")
    except Exception as e:
        print(f"QA-PINNED FAIL: {e}")
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
