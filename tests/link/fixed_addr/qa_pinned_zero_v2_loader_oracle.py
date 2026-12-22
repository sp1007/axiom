#!/usr/bin/env python3
"""QA adversarial oracle #2 for T528 round 1 (SPEC-55 AXS-ADR-022/023, ADR-0065).

The fix of F1 routes THREE COFF section-header loaders through `linker_section_from_coff_header`. The
existing tests only drive `linker_load_coff_object` (-> `_ex`). This oracle drives the `_v2` loader
(`linker_load_coff_object_v2`, the library/archive link path) and checks both directions of the pin marker:

  A. a section pinned at VMA 0 (flag set, VirtualAddress 0) stays pinned through the v2 loader;
  B. a section that is NOT pinned (flag clear) but whose COFF header carries a non-zero `VirtualAddress`
     (as third-party objects may) is NOT turned into a pinned section: the image is just its 3 bytes
     (the old `VirtualAddress != 0` rule would pin it at 0x1234 and emit a 0x1237-byte image);
  C. the pin flag is stripped on load: the same layout through the `_ex` loader and the `_v2` loader gives
     identical raw bytes.
"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixed_addr_coff_link_oracle as base  # noqa: E402

HEAD = base.MAIN_SRC.split("pub fn main() -> i32 {")[0]

EXTRA_USES = """use compiler.link.LinkerContext
use compiler.link.linker_context_init
use compiler.link.linker_context_free
use compiler.link.LinkV2Context
use compiler.link.link_v2_context_new
use compiler.link.link_v2_context_free
use compiler.link.linker_load_coff_object_v2
use compiler.link.linker_load_coff_object
use compiler.link.linker_emit_raw_binary_image
"""

MAIN = r'''
fn add_bytes(m: mut_view<ObjModel>, s: SectionId, start: u8, n: usize) {
    let mut k: usize = 0;
    while k < n {
        objmodel_section_add_byte(mut_view(*m), SectionId { v: s.v }, start + (k as u8));
        k = k + 1;
    }
}

fn new_ctx() -> LinkerContext {
    let mut ctx = LinkerContext {
        sections: 0 as *mut *mut compiler.link.pe.MergedSection,
        num_sections: 0,
        cap_sections: 0,
        globals: 0 as *mut compiler.link.pe.GlobalSymbol,
        num_globals: 0,
        cap_globals: 0,
        relocs: 0 as *mut compiler.link.pe.PeReloc,
        num_relocs: 0,
        cap_relocs: 0,
        str_arena: 0 as *mut compiler.kernel.arena.Arena,
        tls_dir_rva: 0u32,
        tls_dir_size: 0u32,
        gindex: 0 as *mut compiler.link.pe.LinkerGlobalIndex,
        entry_name: 0 as *const u8,
    };
    linker_context_init(mut_view(ctx));
    ctx
}

// Links the two COFF buffers through the v2 loader (v2 != 0) or the ex loader and writes the raw image.
fn link2(b1: *const u8, n1: usize, b2: *const u8, n2: usize, use_v2: bool, out_name: Str) -> i32 {
    let mut ctx = new_ctx();
    let mut v2 = link_v2_context_new();
    let mut diag = diag_sink_new();
    let dp = unsafe { ptr_from_mut(mut_view(diag)) };
    if use_v2 {
        if !linker_load_coff_object_v2(mut_view(ctx), mut_view(v2), lit_ptr("a.obj"), b1, n1, 0 as *mut compiler.link.pe.DllLinkState, dp) { return 1; }
        if !linker_load_coff_object_v2(mut_view(ctx), mut_view(v2), lit_ptr("b.obj"), b2, n2, 0 as *mut compiler.link.pe.DllLinkState, dp) { return 2; }
    } else {
        if !linker_load_coff_object(mut_view(ctx), b1, n1, dp) { return 3; }
        if !linker_load_coff_object(mut_view(ctx), b2, n2, dp) { return 4; }
    }
    let mut out = coff_buf_with_capacity(64);
    if !linker_emit_raw_binary_image(mut_view(ctx), mut_view(out), dp) { return 5; }
    if !write_file(out_name, out.ptr as *const u8, out.len) { return 6; }
    0
}

pub fn main() -> i32 {
    // A/C: pinned@0 (.at.vec 11..18) in object 1, pinned@0x10 (.at.text A1..A4) in object 2.
    let mut m1 = objmodel_new();
    let s1 = objmodel_add_pinned_section_bytes(mut_view(m1), lit_ptr(".at.vec"), 7, AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE, 4u32, 0x0u64);
    add_bytes(mut_view(m1), SectionId { v: s1.v }, 0x11u8, 8);
    let mut b1 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m1), mut_view(b1)) { return 10; }
    let mut m2 = objmodel_new();
    let s2 = objmodel_add_pinned_section_bytes(mut_view(m2), lit_ptr(".at.text"), 8, AX_SEC_CODE,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_EXEC, 4u32, 0x10u64);
    add_bytes(mut_view(m2), SectionId { v: s2.v }, 0xA1u8, 4);
    let mut b2 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m2), mut_view(b2)) { return 11; }
    let r1 = link2(b1.ptr as *const u8, b1.len, b2.ptr as *const u8, b2.len, true, "v2.bin");
    if r1 != 0 { return 20 + r1; }
    let r2 = link2(b1.ptr as *const u8, b1.len, b2.ptr as *const u8, b2.len, false, "ex.bin");
    if r2 != 0 { return 30 + r2; }

    // B: UNPINNED sections whose COFF header VirtualAddress is non-zero (patched in memory, flag clear).
    let mut m3 = objmodel_new();
    let s3 = objmodel_add_section_bytes(mut_view(m3), lit_ptr(".data"), 5, AX_SEC_DATA,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_WRITE, 4u32);
    add_bytes(mut_view(m3), SectionId { v: s3.v }, 0xE1u8, 3);
    let mut b3 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m3), mut_view(b3)) { return 12; }
    let mut m4 = objmodel_new();
    let s4 = objmodel_add_section_bytes(mut_view(m4), lit_ptr(".text"), 5, AX_SEC_CODE,
        AX_SEC_FLAG_READ | AX_SEC_FLAG_EXEC, 4u32);
    add_bytes(mut_view(m4), SectionId { v: s4.v }, 0xF1u8, 2);
    let mut b4 = coff_buf_with_capacity(512);
    if !coff_write_to_buf(view(m4), mut_view(b4)) { return 13; }
    // section header 0 starts at byte 20; VirtualAddress is at +12
    unsafe { *(((b3.ptr as usize) + 32) as *mut u32) = 0x1234u32; }
    unsafe { *(((b4.ptr as usize) + 32) as *mut u32) = 0x2000u32; }
    let r3 = link2(b3.ptr as *const u8, b3.len, b4.ptr as *const u8, b4.len, true, "unp_v2.bin");
    if r3 != 0 { return 40 + r3; }
    let r4 = link2(b3.ptr as *const u8, b3.len, b4.ptr as *const u8, b4.len, false, "unp_ex.bin");
    if r4 != 0 { return 50 + r4; }
    0
}
'''


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="qa-pinned-v2-", dir=str(tmp_root)))
    try:
        full = base.build_driver_source(root).split("module t528_fixed_addr_coff_link")[0]
        head = HEAD.replace("use compiler.link.pe_link_raw_binary_coff_buffers_to_buf",
                            "use compiler.link.pe_link_raw_binary_coff_buffers_to_buf\n" + EXTRA_USES
                            + "use compiler.obj.ObjModel\nuse compiler.obj.objmodel_add_section_bytes")
        full += head + MAIN
        (tmp / "driver.ax").write_text(full, encoding="utf-8", newline="\n")
        std_args = ["--std-root", str(root / "std")]
        base.run([compiler, "build"] + std_args + ["-o", str(tmp / "driver.exe"), str(tmp / "driver.ax")], cwd=str(root))
        import subprocess
        r = subprocess.run([str(tmp / "driver.exe")], cwd=str(tmp), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert r.returncode == 0, f"driver rc={r.returncode} (20+/30+ = pinned link via v2/ex failed, 40+/50+ = unpinned link failed)"
        exp = bytes(range(0x11, 0x19)) + b"\x00" * 8 + bytes([0xA1, 0xA2, 0xA3, 0xA4])
        v2 = (tmp / "v2.bin").read_bytes()
        ex = (tmp / "ex.bin").read_bytes()
        assert ex == exp, f"ex loader image wrong: {ex.hex()}"
        assert v2 == exp, f"v2 loader lost the pin at VMA 0 / moved a pin: got {v2.hex()} expected {exp.hex()}"
        for name in ("unp_v2.bin", "unp_ex.bin"):
            d = (tmp / name).read_bytes()
            assert len(d) < 0x100, f"{name}: unflagged section with VirtualAddress!=0 was pinned (image {len(d)} bytes)"
            assert bytes([0xE1, 0xE2, 0xE3]) in d and bytes([0xF1, 0xF2]) in d, f"{name}: bytes missing: {d.hex()}"
        print("QA-PINNED-ZERO-V2 ok")
        return 0
    except Exception as e:
        print(f"QA-PINNED-ZERO-V2 FAIL: {e}")
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
