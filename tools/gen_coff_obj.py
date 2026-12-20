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
import random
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


FNV_OFFSET_BASIS = 14695981039346656037
FNV_PRIME = 1099511628211
FNV_MASK = 0xFFFFFFFFFFFFFFFF
LARGE_CHUNK = 1 << 20  # 1 MiB streaming chunk
BOUNDARY_FN_OFF = (1 << 20) - 5  # +3 -> 0xFFFFE, straddles the 1 MiB boundary


def large_sample_offsets(rdata_size):
    """Fixed byte offsets sampled across `.rdata` by the large-image test (all within [0, rdata_size))."""
    q1 = rdata_size // 4
    mid = rdata_size // 2
    q3 = (rdata_size * 3) // 4
    end = rdata_size - 64
    return [
        0, 1, 7, 63, 4095, 4096,
        (1 << 20) - 1, 1 << 20, (1 << 20) + 1,
        q1, q1 + 17, q1 + 63,
        mid, mid + 31, mid + 63,
        q3, q3 + 19, q3 + 63,
        end, end + 15, end + 63,
    ]


def fnv1a_step(h, byte_val):
    return ((h ^ (byte_val & 0xFF)) * FNV_PRIME) & FNV_MASK


def write_large_coff(out_path, rdata_size, text_size, seed):
    """Stream-writes a COFF x64 object with `text_size` bytes of `.text` and `rdata_size` bytes of pseudo-random
    `.rdata` (T786, ADR-0064 D4). Never holds the whole image in memory. Returns the expected 64-bit FNV-1a checksum."""
    assert text_size >= (1 << 20) + 64, "text_size must be at least 1 MiB + 64 bytes"
    assert rdata_size >= 1 << 20, "rdata_size must be at least 1 MiB"
    assert text_size + rdata_size <= 0x70000000, "combined size must fit in 32-bit COFF offsets and < 2 GiB PE"

    q1 = rdata_size // 4
    mid = rdata_size // 2
    q3 = (rdata_size * 3) // 4
    end = rdata_size - 64
    tail_off = text_size - 16

    lea_ret = bytes([0x48, 0x8D, 0x05, 0, 0, 0, 0, 0xC3])                 # lea rax,[rip+sym]; ret
    lea_load_ret = bytes([0x48, 0x8D, 0x05, 0, 0, 0, 0, 0x0F, 0xB6, 0x00, 0xC3])  # lea rax,[rip+sym]; movzx eax,[rax]; ret

    # Symbols (all <= 8 ASCII chars -> no string table needed):
    #   0: lg_r0   (.rdata + 0)
    #   1: lg_rq1  (.rdata + q1)
    #   2: lg_rmid (.rdata + mid)
    #   3: lg_rq3  (.rdata + q3)
    #   4: lg_rend (.rdata + end)
    #   5: lg_p0   (.text + 0)
    #   6: lg_pmid (.text + 16)
    #   7: lg_pend (.text + 32)
    #   8: lg_bnd  (.text + BOUNDARY_FN_OFF)
    #   9: lg_tail (.text + tail_off)
    symbols = [
        sym_record("lg_r0", 0, 2, IMAGE_SYM_CLASS_EXTERNAL),
        sym_record("lg_rq1", q1, 2, IMAGE_SYM_CLASS_EXTERNAL),
        sym_record("lg_rmid", mid, 2, IMAGE_SYM_CLASS_EXTERNAL),
        sym_record("lg_rq3", q3, 2, IMAGE_SYM_CLASS_EXTERNAL),
        sym_record("lg_rend", end, 2, IMAGE_SYM_CLASS_EXTERNAL),
        sym_record("lg_p0", 0, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),
        sym_record("lg_pmid", 16, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),
        sym_record("lg_pend", 32, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),
        sym_record("lg_bnd", BOUNDARY_FN_OFF, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),
        sym_record("lg_tail", tail_off, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),
    ]
    text_relocs = [
        (3, 0, IMAGE_REL_AMD64_REL32),
        (19, 2, IMAGE_REL_AMD64_REL32),
        (35, 4, IMAGE_REL_AMD64_REL32),
        (BOUNDARY_FN_OFF + 3, 1, IMAGE_REL_AMD64_REL32),
        (tail_off + 3, 4, IMAGE_REL_AMD64_REL32),
    ]

    hdr_size = 20 + 40 * 2
    text_raw_ptr = hdr_size
    rdata_raw_ptr = text_raw_ptr + text_size
    reloc_ptr = rdata_raw_ptr + rdata_size
    sym_ptr = reloc_ptr + 10 * len(text_relocs)

    offsets = large_sample_offsets(rdata_size)
    offset_set = set(offsets)
    sampled = {}

    rng = random.Random(seed)
    with open(out_path, "wb") as f:
        # 1. File header + 2 section headers
        f.write(struct.pack("<HHIIIHH", IMAGE_FILE_MACHINE_AMD64, 2, 0, sym_ptr, len(symbols), 0, 0))
        f.write(struct.pack("<8sIIIIIIHHI", b".text".ljust(8, b"\0"), 0, 0, text_size, text_raw_ptr,
                            reloc_ptr, 0, len(text_relocs), 0, SCN_CODE_X16_RX))
        f.write(struct.pack("<8sIIIIIIHHI", b".rdata".ljust(8, b"\0"), 0, 0, rdata_size, rdata_raw_ptr,
                            0, 0, 0, 0, SCN_RDATA_X4_R))

        # 2. `.text` (streamed in 1 MiB chunks, patched with the 5 tiny functions)
        patches = [
            (0, lea_ret),
            (16, lea_ret),
            (32, lea_ret),
            (BOUNDARY_FN_OFF, lea_load_ret),
            (tail_off, lea_load_ret),
        ]
        pos = 0
        while pos < text_size:
            n = min(LARGE_CHUNK, text_size - pos)
            buf = bytearray(b"\x90" * n)
            for p_off, p_bytes in patches:
                p_end = p_off + len(p_bytes)
                if p_end > pos and p_off < pos + n:
                    s0 = max(p_off, pos)
                    s1 = min(p_end, pos + n)
                    buf[s0 - pos:s1 - pos] = p_bytes[s0 - p_off:s1 - p_off]
            f.write(buf)
            pos += n

        # 3. `.rdata` (streamed in 1 MiB deterministic pseudo-random chunks)
        pos = 0
        while pos < rdata_size:
            n = min(LARGE_CHUNK, rdata_size - pos)
            chunk = rng.randbytes(n)
            for off in offset_set:
                if pos <= off < pos + n:
                    sampled[off] = chunk[off - pos]
            f.write(chunk)
            pos += n

        # 4. Relocations + Symbol Table + empty String Table
        for (o, idx, typ) in text_relocs:
            f.write(struct.pack("<IIH", o, idx, typ))
        for rec in symbols:
            f.write(rec)
        f.write(struct.pack("<I", 4))

    h = FNV_OFFSET_BASIS
    for off in offsets:
        h = fnv1a_step(h, sampled[off])
    # Also fold in the 3 extra reads checked by main: mid[0], end[0], lg_bnd(), lg_tail()
    h = fnv1a_step(h, sampled[mid])
    h = fnv1a_step(h, sampled[end])
    h = fnv1a_step(h, sampled[q1])
    h = fnv1a_step(h, sampled[end])
    return h


def parse_size(text):
    return int(text, 0)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--mode", choices=("ref", "noref", "large"), default="ref")
    ap.add_argument("--bss-size", type=parse_size, default=0x1000)
    ap.add_argument("--target-offset", type=parse_size, default=0)
    ap.add_argument("--bss-name", default=".bss")
    ap.add_argument("--rdata-size", type=parse_size, default=300 * 1024 * 1024)
    ap.add_argument("--text-size", type=parse_size, default=4 * 1024 * 1024)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--print-checksum", action="store_true")
    args = ap.parse_args(argv[1:])
    if args.mode == "large":
        csum = write_large_coff(args.out, args.rdata_size, args.text_size, args.seed)
        if args.print_checksum:
            print("%016x" % csum)
        return 0
    data = build(args.mode, args.bss_name, args.bss_size, args.target_offset)
    with open(args.out, "wb") as f:
        f.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
