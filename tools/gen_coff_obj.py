#!/usr/bin/env python3
"""Generator of small COFF x64 test objects with a HUGE uninitialised section (T785, ADR-0064 D7).

The objects exercise the linker's range-checked relocation patching without writing a large file: the big section is
`IMAGE_SCN_CNT_UNINITIALIZED_DATA` (`.bss`-like, no raw data), so the object stays under 1 KiB however large the section
claims to be. The bytes come from the Microsoft PE/COFF specification (file header, section headers, relocations, symbol
table, string table); neither axiom0 nor the Axiom port produced them.

Contents of every object
  .text   `main`: lea rax,[rip+far_sym]            ; REL32 to `far_sym` (reloc at +3)
                  mov byte [rax],0x5A              ; touches the far byte (a page of the huge section is committed)
                  rdx = PEB.ImageBaseAddress; ecx = [rip+rec] ; rdx += rcx ; cmp rdx,rax
                  eax = (image_base + rec == &far_sym) ? byte [rax] : 1 ; ret
          so the process exit code is 90 (0x5A) exactly when BOTH the REL32 displacement and the ADDR32NB record
          (`rec`, in `.rdata`) resolve to the same address, i.e. when the relocated bytes are right.
  .rdata  4 bytes `rec` carrying an `IMAGE_REL_AMD64_ADDR32NB` relocation to `far_sym` (so `rec` = RVA of `far_sym`).
  <bss>   `--bss-size` bytes, section name `--bss-name` (default `.bss`), uninitialised; `far_sym` (EXTERNAL) sits at
          `--target-offset` inside it.

`--mode ref`    (default) as above.
`--mode noref`  `main` just returns 7 and nothing references the huge section (an image that is too large while every
                relocation is in range).

Usage: gen_coff_obj.py OUT.obj [--mode ref|noref] [--bss-size BYTES] [--target-offset BYTES] [--bss-name NAME]
Sizes accept decimal or 0x-hex. Python 3 standard library only; deterministic output.
"""

import argparse
import struct
import sys

IMAGE_FILE_MACHINE_AMD64 = 0x8664
IMAGE_SYM_CLASS_EXTERNAL = 2
IMAGE_SYM_CLASS_STATIC = 3
IMAGE_REL_AMD64_ADDR32NB = 3
IMAGE_REL_AMD64_REL32 = 4
SCN_CODE_X16_RX = 0x60500020   # CNT_CODE | ALIGN_16BYTES | MEM_EXECUTE | MEM_READ
SCN_RDATA_X4_R = 0x40300040    # CNT_INITIALIZED_DATA | ALIGN_4BYTES | MEM_READ
SCN_BSS_X16_RW = 0xC0500080    # CNT_UNINITIALIZED_DATA | ALIGN_16BYTES | MEM_READ | MEM_WRITE

EXIT_OK = 0x5A
EXIT_NOREF = 7


def sym_record(name, value, section, storage_class, sym_type=0):
    raw = name.encode("ascii")
    assert len(raw) <= 8, "short names only (no string table entries needed)"
    return struct.pack("<8sIhHBB", raw.ljust(8, b"\0"), value, section, sym_type, storage_class, 0)


def build_coff(sections, symbols):
    """sections: list of (name, size, data, [(offset, sym_index, reloc_type)], characteristics); a section with
    `data == None` is uninitialised (no raw data, PointerToRawData = 0). symbols: packed 18-byte records."""
    off = 20 + 40 * len(sections)
    raw_ptrs = []
    for (_n, _size, data, _r, _c) in sections:
        if data is None or not data:
            raw_ptrs.append(0)
        else:
            raw_ptrs.append(off)
            off += len(data)
    reloc_ptrs = []
    for (_n, _size, _d, relocs, _c) in sections:
        reloc_ptrs.append(off if relocs else 0)
        off += 10 * len(relocs)
    sym_ptr = off
    out = struct.pack("<HHIIIHH", IMAGE_FILE_MACHINE_AMD64, len(sections), 0, sym_ptr, len(symbols), 0, 0)
    for i, (n, size, _d, relocs, c) in enumerate(sections):
        name = n.encode("ascii")
        assert len(name) <= 8
        out += struct.pack("<8sIIIIIIHHI", name.ljust(8, b"\0"), 0, 0, size, raw_ptrs[i], reloc_ptrs[i], 0,
                           len(relocs), 0, c)
    for (_n, _size, data, _r, _c) in sections:
        if data:
            out += data
    for (_n, _size, _d, relocs, _c) in sections:
        for (o, idx, typ) in relocs:
            out += struct.pack("<IIH", o, idx, typ)
    assert len(out) == sym_ptr
    out += b"".join(symbols)
    out += struct.pack("<I", 4)   # empty string table: just its own size
    return out


MAIN_REF = bytes([
    0x48, 0x8D, 0x05, 0, 0, 0, 0,                          # 0:  lea rax,[rip+far_sym]        reloc at +3
    0xC6, 0x00, EXIT_OK,                                   # 7:  mov byte [rax],0x5A
    0x65, 0x48, 0x8B, 0x14, 0x25, 0x60, 0, 0, 0,           # 10: mov rdx,gs:[0x60]            (PEB)
    0x48, 0x8B, 0x52, 0x10,                                # 19: mov rdx,[rdx+0x10]           (ImageBaseAddress)
    0x8B, 0x0D, 0, 0, 0, 0,                                # 23: mov ecx,[rip+rec]            reloc at +25
    0x48, 0x01, 0xCA,                                      # 29: add rdx,rcx
    0x48, 0x39, 0xC2,                                      # 32: cmp rdx,rax
    0x75, 0x04,                                            # 35: jne +4
    0x0F, 0xB6, 0x00,                                      # 37: movzx eax,byte [rax]
    0xC3,                                                  # 40: ret
    0xB8, 0x01, 0, 0, 0,                                   # 41: mov eax,1
    0xC3,                                                  # 46: ret
])
MAIN_NOREF = bytes([0xB8, EXIT_NOREF, 0, 0, 0, 0xC3])      # mov eax,7 ; ret


def build(mode, bss_name, bss_size, target_offset):
    assert 0 < bss_size <= 0xFFFFFFFF, "bss size must fit the COFF SizeOfRawData field (u32)"
    assert 0 <= target_offset < bss_size
    if mode == "ref":
        text = MAIN_REF
        # section numbers: 1 .text, 2 .rdata, 3 <bss>
        text_relocs = [(3, 1, IMAGE_REL_AMD64_REL32), (25, 2, IMAGE_REL_AMD64_REL32)]
        rdata_relocs = [(0, 1, IMAGE_REL_AMD64_ADDR32NB)]
        symbols = [
            sym_record("main", 0, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),     # index 0
            sym_record("far_sym", target_offset, 3, IMAGE_SYM_CLASS_EXTERNAL),   # index 1
            sym_record("rec", 0, 2, IMAGE_SYM_CLASS_EXTERNAL),            # index 2
        ]
    else:
        text = MAIN_NOREF
        text_relocs = []
        rdata_relocs = []
        symbols = [
            sym_record("main", 0, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),
            sym_record("far_sym", target_offset, 3, IMAGE_SYM_CLASS_EXTERNAL),
            sym_record("rec", 0, 2, IMAGE_SYM_CLASS_EXTERNAL),
        ]
    sections = [
        (".text", len(text), text, text_relocs, SCN_CODE_X16_RX),
        (".rdata", 4, bytes(4), rdata_relocs, SCN_RDATA_X4_R),
        (bss_name, bss_size, None, [], SCN_BSS_X16_RW),
    ]
    return build_coff(sections, symbols)


def parse_size(text):
    return int(text, 0)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--mode", choices=("ref", "noref"), default="ref")
    ap.add_argument("--bss-size", type=parse_size, default=0x1000)
    ap.add_argument("--target-offset", type=parse_size, default=0)
    ap.add_argument("--bss-name", default=".bss")
    args = ap.parse_args(argv[1:])
    data = build(args.mode, args.bss_name, args.bss_size, args.target_offset)
    with open(args.out, "wb") as f:
        f.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
