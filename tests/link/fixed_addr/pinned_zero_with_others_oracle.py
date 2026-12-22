#!/usr/bin/env python3
"""T528 fix round 1 regression (SPEC-55 AXS-ADR-022/023, ADR-0065).

A section pinned at VMA 0 (the `@at(0x0000_0000)` vector table) combined with other pinned sections
and with UNPINNED sections must stay where it was pinned when it goes through COFF objects, and the COFF
path (`pe_link_raw_binary_coff_buffers_to_buf`) must produce the same image as the in-memory ObjModel
path (`pe_link_raw_binary_objmodel_to_buf`). The pin marker is the COFF section flag
`AX_COFF_SCN_PINNED_VMA`, not `VirtualAddress != 0`.

Layout (3 objects):
  obj1: `.at.vec`  pinned 0x00, 8 bytes 11..18      + unpinned `.data` 3 bytes E1 E2 E3
  obj2: `.at.text` pinned 0x20, 4 bytes A1..A4
  obj3: `.at.rom`  pinned 0x40, 2 bytes C1 C2       + unpinned `.text` 2 bytes F1 F2
Pinned bytes must be at their VMAs, the gaps are 0x00, the unpinned sections follow the pinned range
(>= 0x42) each at a 16-byte boundary, and the objdump view of obj1 shows the pinned section with
VirtualAddress 0 (the pin flag keeps it distinguishable from an ordinary section).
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

MAIN = r'''
fn add_bytes(m: mut_view<ObjModel>, s: SectionId, start: u8, n: usize) {
    let mut k: usize = 0;
    while k < n {
        objmodel_section_add_byte(mut_view(*m), SectionId { v: s.v }, start + (k as u8));
        k = k + 1;
    }
}

fn build_obj1(m: mut_view<ObjModel>) {
    let sv = objmodel_add_pinned_section_bytes(mut_view(*m), lit_ptr(".at.vec"), 7, AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE, 4u32, 0x0u64);
    add_bytes(mut_view(*m), SectionId { v: sv.v }, 0x11u8, 8);
    let sd = objmodel_add_section_bytes(mut_view(*m), lit_ptr(".data"), 5, AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE, 4u32);
    add_bytes(mut_view(*m), SectionId { v: sd.v }, 0xE1u8, 3);
}

fn build_obj2(m: mut_view<ObjModel>) {
    let st = objmodel_add_pinned_section_bytes(mut_view(*m), lit_ptr(".at.text"), 8, AX_SEC_CODE,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_EXEC, 4u32, 0x20u64);
    add_bytes(mut_view(*m), SectionId { v: st.v }, 0xA1u8, 4);
}

fn build_obj3(m: mut_view<ObjModel>) {
    let sr = objmodel_add_pinned_section_bytes(mut_view(*m), lit_ptr(".at.rom"), 7, AX_SEC_DATA,
        AX_SEC_FLAG_READ, 4u32, 0x40u64);
    add_bytes(mut_view(*m), SectionId { v: sr.v }, 0xC1u8, 2);
    let sx = objmodel_add_section_bytes(mut_view(*m), lit_ptr(".text"), 5, AX_SEC_CODE,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_EXEC, 4u32);
    add_bytes(mut_view(*m), SectionId { v: sx.v }, 0xF1u8, 2);
}

pub fn main() -> i32 {
    // Reference: all three objects as ONE in-memory ObjModel.
    let mut mr = objmodel_new();
    build_obj1(mut_view(mr));
    build_obj2(mut_view(mr));
    build_obj3(mut_view(mr));
    let mut ref_buf = coff_buf_with_capacity(128);
    let mut diag_r = diag_sink_new();
    let dr = unsafe { ptr_from_mut(mut_view(diag_r)) };
    if !pe_link_raw_binary_objmodel_to_buf(view(mr), mut_view(ref_buf), dr) { return 40; }
    if !write_file("ref.bin", ref_buf.ptr as *const u8, ref_buf.len) { return 41; }

    // Same content through three COFF object buffers.
    let mut m1 = objmodel_new();
    build_obj1(mut_view(m1));
    let mut b1 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m1), mut_view(b1)) { return 10; }
    if !write_file("o1.obj", b1.ptr as *const u8, b1.len) { return 11; }
    let mut m2 = objmodel_new();
    build_obj2(mut_view(m2));
    let mut b2 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m2), mut_view(b2)) { return 12; }
    let mut m3 = objmodel_new();
    build_obj3(mut_view(m3));
    let mut b3 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m3), mut_view(b3)) { return 13; }

    let mut objs: [3]*const u8 = [b1.ptr as *const u8, b2.ptr as *const u8, b3.ptr as *const u8];
    let mut lens: [3]usize = [b1.len, b2.len, b3.len];
    let po = unsafe { address_of_mut(objs[0]) };
    let pl = unsafe { address_of_mut(lens[0]) };
    let mut out = coff_buf_with_capacity(128);
    let mut diag = diag_sink_new();
    let dp = unsafe { ptr_from_mut(mut_view(diag)) };
    if !pe_link_raw_binary_coff_buffers_to_buf(po as *const *const u8, pl as *const usize, 3, mut_view(out), dp) { return 20; }
    if !write_file("coff.bin", out.ptr as *const u8, out.len) { return 21; }
    0
}
'''


def check_image(name: str, img: bytes) -> None:
    def at(off: int, data: bytes) -> None:
        assert img[off:off + len(data)] == data, f"{name}: bytes at 0x{off:X} are {img[off:off + len(data)].hex()} expected {data.hex()}"

    at(0x00, bytes(range(0x11, 0x19)))
    at(0x08, b"\x00" * (0x20 - 0x08))
    at(0x20, bytes([0xA1, 0xA2, 0xA3, 0xA4]))
    at(0x24, b"\x00" * (0x40 - 0x24))
    at(0x40, bytes([0xC1, 0xC2]))
    for tag, data in (("unpinned .data", bytes([0xE1, 0xE2, 0xE3])), ("unpinned .text", bytes([0xF1, 0xF2]))):
        off = img.find(data, 0x42)
        assert off >= 0x42, f"{name}: {tag} not placed after the pinned range"
        assert off % 16 == 0, f"{name}: {tag} at 0x{off:X} is not 16-byte aligned"
        assert img.find(data, off + 1) < 0, f"{name}: {tag} appears twice"
    # pinned bytes must not have been duplicated behind the pinned range
    assert img.find(bytes(range(0x11, 0x19)), 1) < 0, f"{name}: vector table copied elsewhere"


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="pinned-zero-", dir=str(tmp_root)))
    try:
        src = HEAD.replace(
            "use compiler.link.pe_link_raw_binary_coff_buffers_to_buf",
            "use compiler.link.pe_link_raw_binary_coff_buffers_to_buf\nuse compiler.link.pe_link_raw_binary_objmodel_to_buf\nuse compiler.obj.ObjModel\nuse compiler.obj.objmodel_add_section_bytes")
        full = base.build_driver_source(root).split("module t528_fixed_addr_coff_link")[0]
        full += src + MAIN
        (tmp / "driver.ax").write_text(full, encoding="utf-8", newline="\n")
        std_args = ["--std-root", str(root / "std")]
        base.run([compiler, "build"] + std_args + ["-o", str(tmp / "driver.exe"), str(tmp / "driver.ax")], cwd=str(root))
        r = subprocess.run([str(tmp / "driver.exe")], cwd=str(tmp), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0:
            raise AssertionError(f"driver rc={r.returncode}")
        ref = (tmp / "ref.bin").read_bytes()
        got = (tmp / "coff.bin").read_bytes()
        check_image("ObjModel path", ref)
        check_image("COFF path", got)
        assert got == ref, f"COFF path differs from ObjModel path: {got.hex()} vs {ref.hex()}"
        # objdump: the pinned-at-0 section keeps VirtualAddress 0 in the header, the unpinned one has no pin flag.
        d = subprocess.run(["objdump", "-h", str(tmp / "o1.obj")], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        assert d.returncode == 0, f"objdump rejected the object: {d.stderr}"
        assert ".at.vec" in d.stdout and ".data" in d.stdout, d.stdout
        obj = (tmp / "o1.obj").read_bytes()
        nsec = struct.unpack_from("<H", obj, 2)[0]
        assert nsec == 2, f"expected 2 sections in obj1, got {nsec}"
        hdrs = {}
        for k in range(nsec):
            sh = obj[20 + 40 * k:20 + 40 * (k + 1)]
            hdrs[sh[:8].rstrip(b"\0").decode()] = struct.unpack_from("<II", sh, 12)[0], struct.unpack_from("<I", sh, 36)[0]
        vec_vma, vec_chars = hdrs[".at.vec"]
        dat_vma, dat_chars = hdrs[".data"]
        assert vec_vma == 0, f"pinned-at-0 VirtualAddress is 0x{vec_vma:X}"
        assert vec_chars & 0x2000, "pinned-at-0 section lacks the pin flag (0x2000)"
        assert not (dat_chars & 0x2000), "unpinned section carries the pin flag"
        print("PINNED-ZERO-WITH-OTHERS ok")
        return 0
    except Exception as e:
        print(f"PINNED-ZERO-WITH-OTHERS FAIL: {e}")
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
