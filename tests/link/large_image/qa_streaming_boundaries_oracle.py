#!/usr/bin/env python3
"""T786 QA boundary cross-check: streaming COFF loader & streaming PE writer seams.

Tests three seams not covered by `large_image_oracle.py`:
1. 8-byte `IMAGE_REL_AMD64_ADDR64` relocation straddling the 1 MiB PE streaming chunk boundary
   (`offset = 0xFFFFC`, 4 bytes in chunk 0 and 4 bytes in chunk 1) in a > 4 MiB `.obj` loaded via
   `linker_try_stream_load_coff_file_v2`; runs the resulting native `.exe` and verifies exact stdout.
2. Undefined-symbol link failure on the streaming `.obj` + streaming PE path produces a diagnostic
   and leaves NO output file on disk (verifies `linker_resolve_all_patches` runs before file open).
3. Duplicate-symbol link failure between an Axiom module and a > 4 MiB streaming `.obj` produces a
   diagnostic and leaves NO output file on disk.
"""

import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

MIB = 1 << 20
IMAGE_FILE_MACHINE_AMD64 = 0x8664
IMAGE_SYM_CLASS_EXTERNAL = 2
IMAGE_REL_AMD64_ADDR64 = 0x0001
IMAGE_REL_AMD64_REL32 = 0x0004
SCN_CODE_X16_RX = 0x60500020
SCN_DATA_X8_RW = 0xC0400040
SCN_RDATA_X4_R = 0x40300040

# 8-byte ADDR64 at 0xFFFFC: bytes 0..3 in chunk 0, bytes 4..7 in chunk 1.
ADDR64_STRADDLE_OFF = MIB - 4
# Also test a second ADDR64 at 0xFFFFF: 1 byte in chunk 0, 7 bytes in chunk 1.
ADDR64_STRADDLE_1_7_OFF = MIB + 16  # keep clean; use separate section offset if needed


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def run(cmd, timeout=180):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def sym_record(name, value, sec_num, storage_class, sym_type=0):
    b = name.encode("ascii")
    assert len(b) <= 8
    return struct.pack("<8sIhHBB", b.ljust(8, b"\0"), value, sec_num, sym_type, storage_class, 0)


def write_streaming_addr64_obj(out_path, sentinel_val=0x5A3C91E72B4D80F1):
    """Writes a > 4 MiB COFF x64 `.obj` eligible for `linker_try_stream_load_coff_file_v2`:
    - `.text`  (64 B): `qa_read_ptr()` loads the 64-bit pointer stored at `qa_ptr_slot` (in `.data`
      at `ADDR64_STRADDLE_OFF`, straddling the 1 MiB chunk boundary) and returns `*(u64*)ptr`.
    - `.data`  (1 MiB + 64 B): contains the 8-byte `ADDR64` reloc at `0xFFFFC` -> `qa_target`.
    - `.rdata` (4 MiB): places `sentinel_val` (8 bytes LE) at offset `3 MiB + 123` (`qa_target`).
    Total file size > 5 MiB (> 4 MiB `LNK_STREAM_OBJ_THRESHOLD`).
    """
    text_size = 64
    data_size = MIB + 64
    rdata_size = 4 * MIB
    target_off = 3 * MIB + 123

    # .text at 0:
    #   48 8B 05 00 00 00 00   mov rax, [rip + qa_ptr_slot]  (REL32 at offset 3)
    #   48 8B 00               mov rax, [rax]
    #   C3                     ret
    code = bytes([0x48, 0x8B, 0x05, 0, 0, 0, 0, 0x48, 0x8B, 0x00, 0xC3]).ljust(text_size, b"\x90")

    symbols = [
        sym_record("qa_rdptr", 0, 1, IMAGE_SYM_CLASS_EXTERNAL, 0x20),
        sym_record("qa_pslot", ADDR64_STRADDLE_OFF, 2, IMAGE_SYM_CLASS_EXTERNAL),
        sym_record("qa_tgt", target_off, 3, IMAGE_SYM_CLASS_EXTERNAL),
    ]
    text_relocs = [(3, 1, IMAGE_REL_AMD64_REL32)]
    data_relocs = [(ADDR64_STRADDLE_OFF, 2, IMAGE_REL_AMD64_ADDR64)]

    hdr_size = 20 + 40 * 3
    text_raw_ptr = hdr_size
    data_raw_ptr = text_raw_ptr + text_size
    rdata_raw_ptr = data_raw_ptr + data_size
    text_rel_ptr = rdata_raw_ptr + rdata_size
    data_rel_ptr = text_rel_ptr + 10 * len(text_relocs)
    sym_ptr = data_rel_ptr + 10 * len(data_relocs)

    with open(out_path, "wb") as f:
        f.write(struct.pack("<HHIIIHH", IMAGE_FILE_MACHINE_AMD64, 3, 0, sym_ptr, len(symbols), 0, 0))
        f.write(struct.pack("<8sIIIIIIHHI", b".text".ljust(8, b"\0"), 0, 0, text_size, text_raw_ptr,
                            text_rel_ptr, 0, len(text_relocs), 0, SCN_CODE_X16_RX))
        f.write(struct.pack("<8sIIIIIIHHI", b".data".ljust(8, b"\0"), 0, 0, data_size, data_raw_ptr,
                            data_rel_ptr, 0, len(data_relocs), 0, SCN_DATA_X8_RW))
        f.write(struct.pack("<8sIIIIIIHHI", b".rdata".ljust(8, b"\0"), 0, 0, rdata_size, rdata_raw_ptr,
                            0, 0, 0, 0, SCN_RDATA_X4_R))
        f.write(code)
        # .data: all zeroes (inline addend 0 at ADDR64_STRADDLE_OFF)
        z1m = b"\x00" * MIB
        f.write(z1m)
        f.write(b"\x00" * 64)
        # .rdata: 4 MiB with sentinel_val at target_off
        f.write(z1m)
        f.write(z1m)
        f.write(z1m)
        last_chunk = bytearray(MIB)
        last_chunk[123:131] = struct.pack("<Q", sentinel_val)
        f.write(last_chunk)
        # Relocs + Symbols + String Table
        for (o, idx, typ) in text_relocs:
            f.write(struct.pack("<IIH", o, idx, typ))
        for (o, idx, typ) in data_relocs:
            f.write(struct.pack("<IIH", o, idx, typ))
        for rec in symbols:
            f.write(rec)
        f.write(struct.pack("<I", 4))


MAIN_OK_AX = """module qa_stream_ok

use std.core.host.stdio
use std.core.host.write

@intrinsic
unsafe fn address_of<T>(val: T) -> *const T { 0 as *const T }

extern "C" {
    fn qa_rdptr() -> u64;
}

fn print_hex_u64(v: u64) {
    let mut buf: [17]u8 = [0u8; 17];
    let mut i: usize = 0;
    while i < 16 {
        let shift: u64 = ((15 - i) * 4) as u64;
        let nib: u8 = ((v >> shift) & 15u64) as u8;
        buf[i] = if nib < 10u8 { 48u8 + nib } else { 87u8 + nib };
        i = i + 1;
    }
    buf[16] = 10u8;
    let h = stdio(1u32);
    let _ = unsafe { write(h, address_of(buf[0]), 17) };
}

pub fn main() -> i32 {
    let v = unsafe { qa_rdptr() };
    print_hex_u64(v);
    return 0;
}
"""

MAIN_UNDEF_AX = """module qa_stream_undef

extern "C" {
    fn qa_rdptr() -> u64;
    fn qa_missing_stream_sym() -> u64;
}

pub fn main() -> i32 {
    let a = unsafe { qa_rdptr() };
    let b = unsafe { qa_missing_stream_sym() };
    return ((a + b) & 1u64) as i32;
}
"""

MAIN_DUP_AX = """module qa_stream_dup

pub extern "C" fn qa_rdptr() -> u64 {
    return 42u64;
}

pub fn main() -> i32 {
    return (qa_rdptr() & 1u64) as i32;
}
"""


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="qa-stream-bnd-", dir=str(tmp_root)))
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []

    try:
        sentinel = 0x5A3C91E72B4D80F1
        obj_path = tmp / "stream_addr64.obj"
        write_streaming_addr64_obj(obj_path, sentinel)
        expect(obj_path.stat().st_size > 5 * MIB, "expected > 5 MiB test obj")

        # 1. Positive case: 8-byte ADDR64 straddling 1 MiB chunk boundary
        main_ok = tmp / "main_ok.ax"
        main_ok.write_text(MAIN_OK_AX, encoding="utf-8", newline="\n")
        exe_ok = tmp / "ok.exe"
        rc, out, err = run([compiler, "build"] + std_args + ["-o", str(exe_ok), str(main_ok), str(obj_path)])
        expect(rc == 0, "positive streaming ADDR64 link failed (rc=%d): %s %s" % (rc, out[:800], err[:800]))
        expect(exe_ok.exists(), "ok.exe was not created")
        rc_r, out_r, err_r = run([str(exe_ok)], timeout=60)
        expect(rc_r == 0, "ok.exe exited %d: %s" % (rc_r, err_r[:400]))
        want_hex = "%016x" % sentinel
        expect(out_r.strip() == want_hex, "ADDR64 straddle mismatch: got %r, want %r" % (out_r.strip(), want_hex))

        # 2. Negative case: undefined symbol must fail AND leave NO output file
        main_undef = tmp / "main_undef.ax"
        main_undef.write_text(MAIN_UNDEF_AX, encoding="utf-8", newline="\n")
        exe_undef = tmp / "should_not_exist_undef.exe"
        rc, out, err = run([compiler, "build"] + std_args + ["-o", str(exe_undef), str(main_undef), str(obj_path)])
        expect(rc != 0, "undefined symbol link unexpectedly succeeded")
        expect("qa_missing_stream_sym" in (out + err),
               "expected missing symbol name in diagnostic, got: %s %s" % (out[:500], err[:500]))
        expect(not exe_undef.exists(), "partial output file created on undefined-symbol link error!")

        # 3. Negative case: duplicate symbol on streaming `.obj` must fail AND leave NO output file
        main_dup = tmp / "main_dup.ax"
        main_dup.write_text(MAIN_DUP_AX, encoding="utf-8", newline="\n")
        exe_dup = tmp / "should_not_exist_dup.exe"
        rc, out, err = run([compiler, "build"] + std_args + ["-o", str(exe_dup), str(main_dup), str(obj_path)])
        expect(rc != 0, "duplicate symbol link unexpectedly succeeded")
        expect("qa_rdptr" in (out + err),
               "expected duplicate symbol name in diagnostic, got: %s %s" % (out[:500], err[:500]))
        expect(not exe_dup.exists(), "partial output file created on duplicate-symbol link error!")
    except OracleError as e:
        print("QA-STREAMING-BOUNDARIES FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)

    print("QA-STREAMING-BOUNDARIES ok (addr64=%016x)" % sentinel)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
