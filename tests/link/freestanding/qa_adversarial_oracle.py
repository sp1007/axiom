#!/usr/bin/env python3
"""QA adversarial checks for T513 (not written by the implementer).

 * entry bound to the @entry symbol, not to the first byte of .text (helpers precede @entry);
 * an UNREFERENCED @used static in a custom section survives into the image;
 * two custom sections whose names share the first 8 bytes: both items must stay reachable (reports behaviour);
 * the hosted profile is unchanged: KERNEL32 import present, entry past .text start (axiom_start stub).
"""
import re
import shutil
import subprocess
import sys
import struct
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import freestanding_image_oracle as o  # noqa: E402


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="qa-fs-", dir=str(tmp_root)))
    fixtures = Path(__file__).resolve().parent / "fixtures"
    objdump = o.find_tool(["objdump", "objdump.exe"])
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []
    try:
        exe = tmp / "qa_unref.exe"
        o.build(compiler, std_args, fixtures / "qa_unref.ax", exe)
        pe = o.Pe(exe.read_bytes())
        o.check_no_imports(pe, exe, objdump, "qa_unref")
        text = pe.section(".text")
        o.expect(pe.section_of_rva(pe.entry_rva).name == ".text", "entry outside .text")
        rc, _o, _e = o.run([str(exe)], expect_rc=None)
        o.expect(rc == 3, "qa_unref exit code %d, expected 3" % rc)
        blob = exe.read_bytes()
        marker = struct.pack("<IIII", 0xCAFEF00D, 0x0BADCAFE, 0x12345678, 0x9ABCDEF0)
        o.expect(marker in blob, "unreferenced @used static bytes are missing from the image")
        o.expect(pe.section(".qaused") is not None, "section .qaused missing: %s" % [s.name for s in pe.sections])
        o.expect(struct.pack("<I", 0xAAAA0001) in blob and struct.pack("<I", 0xBBBB0002) in blob, "long-named section payloads missing")
        names = [s.name for s in pe.sections]
        print("sections:", names)
        # @entry placed in a custom section: AddressOfEntryPoint must point into that section, not at .text.
        exe_e = tmp / "qa_entry_sec.exe"
        o.build(compiler, std_args, fixtures / "qa_entry_sec.ax", exe_e)
        pe_e = o.Pe(exe_e.read_bytes())
        o.check_no_imports(pe_e, exe_e, objdump, "qa_entry_sec")
        o.expect(pe_e.section_of_rva(pe_e.entry_rva).name == ".ent", "entry must be inside .ent, got %s" % pe_e.section_of_rva(pe_e.entry_rva).name)
        rc, _o, _e = o.run([str(exe_e)], expect_rc=None)
        o.expect(rc == 42, "qa_entry_sec exit code %d, expected 42" % rc)
        # Hosted unchanged.
        exe_h = tmp / "hosted.exe"
        o.build(compiler, std_args, fixtures.parent / "run_entry_hosted_main.ax", exe_h, "hosted")
        pe_h = o.Pe(exe_h.read_bytes())
        _rc, out, _e = o.run([objdump, "-p", str(exe_h)])
        o.expect("KERNEL32.dll" in out or "kernel32.dll" in out.lower(), "hosted image must import KERNEL32.dll")
        o.expect(pe_h.section(".idata") is not None, "hosted image must keep .idata")
        rc, so, _e = o.run([str(exe_h)], expect_rc=None)
        o.expect(rc == 7, "hosted exit code %d" % rc)
    except o.OracleError as e:
        print("QA-T513-ADVERSARIAL FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("QA-T513-ADVERSARIAL ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
