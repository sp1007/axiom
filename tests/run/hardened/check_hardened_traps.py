#!/usr/bin/env python3
"""T535 (E13.4): End-to-end native exploit mitigation trap & PE header verification.

Verifies:
  1. PE GuardCF & Load Config Directory on --hardened executable:
     - OptionalHeader.DllCharacteristics has IMAGE_DLLCHARACTERISTICS_GUARD_CF (0x4000)
     - DataDirectory[10] (PE_DIR_LOAD_CONFIG) is non-zero
     - IMAGE_LOAD_CONFIG_DIRECTORY64.GuardFlags has IMAGE_GUARD_CF_INSTRUMENTED (0x00000100)
  2. KCFI signature mismatch traps immediately with UD2 (STATUS_ILLEGAL_INSTRUCTION = 0xC000001D)
     under --hardened (and --cfi=type-hash), and does NOT execute the mismatched callee.
  3. Corrupting the stack canary in a protected frame traps immediately with UD2
     (STATUS_ILLEGAL_INSTRUCTION = 0xC000001D) on function return under --hardened
     (and --stack-protector=strong).

Usage: check_hardened_traps.py <compiler> <std_root> <test_dir> <tmp>
"""

import os
import struct
import subprocess
import sys

STATUS_ILLEGAL_INSTRUCTION = 0xC000001D
IMAGE_DLLCHARACTERISTICS_GUARD_CF = 0x4000
IMAGE_GUARD_CF_INSTRUMENTED = 0x00000100

KCFI_MISMATCH_SRC = """
use std.core.mem.address_of

fn target_i32(x: i32) -> i32 {
    // Should never execute when invoked via mismatched signature
    x + 99
}

fn invoke_mismatched(addr: usize) -> i64 {
    let raw: usize = addr;
    let p: *const fn(i64, i64) -> i64 = unsafe { address_of(raw) as *const fn(i64, i64) -> i64 };
    let f: fn(i64, i64) -> i64 = unsafe { *p };
    f(1i64, 2i64)
}

fn main() -> i32 {
    let fp: fn(i32) -> i32 = target_i32;
    let addr: usize = unsafe { *(address_of(fp) as *const usize) };
    let _ = invoke_mismatched(addr);
    0
}
"""

CANARY_CORRUPT_SRC = """
use std.core.mem.address_of_mut

fn smash_canary(do_smash: bool) -> i32 {
    let mut buf: [8]u8 = [1u8, 2u8, 3u8, 4u8, 5u8, 6u8, 7u8, 8u8];
    if do_smash {
        // The stack canary slot sits immediately above the first local slot
        // (higher address, closer to saved RBP). Clobbering the 8 bytes right
        // above `buf` corrupts the canary slot before saved RBP.
        let p = unsafe { address_of_mut(buf[0usize]) };
        let mut off: usize = 8usize;
        while off < 120usize {
            unsafe { *(p + off) = 0x5Au8; }
            off = off + 1usize;
        }
    }
    buf[0usize] as i32
}

fn main() -> i32 {
    let ok = smash_canary(false);
    if ok != 1 {
        return 2;
    }
    let _ = smash_canary(true);
    0
}
"""


def build_exe(compiler, std_root, src_path, exe_path, flags):
    cmd = [compiler, "build", "--std-root", std_root] + flags + ["-o", exe_path, src_path]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(
            f"build {flags} failed rc={r.returncode}: {r.stderr.decode('utf-8', 'replace')[:2000]}"
        )


def check_pe_guard_cf(exe_path):
    data = open(exe_path, "rb").read()
    assert data[:2] == b"MZ", "not a PE file"
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[e_lfanew:e_lfanew + 4] == b"PE\0\0", "missing PE signature"
    coff_off = e_lfanew + 4
    num_secs, = struct.unpack_from("<H", data, coff_off + 2)
    opt_size, = struct.unpack_from("<H", data, coff_off + 16)
    opt_off = coff_off + 20
    magic, = struct.unpack_from("<H", data, opt_off)
    assert magic == 0x20B, f"expected PE32+ magic 0x20B, got {hex(magic)}"
    dll_chars, = struct.unpack_from("<H", data, opt_off + 70)
    assert (dll_chars & IMAGE_DLLCHARACTERISTICS_GUARD_CF) != 0, (
        f"DllCharacteristics missing IMAGE_DLLCHARACTERISTICS_GUARD_CF: {hex(dll_chars)}"
    )
    dd_off = opt_off + 112
    lc_rva, lc_size = struct.unpack_from("<II", data, dd_off + 10 * 8)
    assert lc_rva != 0 and lc_size == 0x40, (
        f"PE_DIR_LOAD_CONFIG invalid: rva={hex(lc_rva)} size={hex(lc_size)}"
    )
    # Locate Load Config in file via section headers
    sec_off = opt_off + opt_size
    lc_file_off = None
    for i in range(num_secs):
        sh = sec_off + i * 40
        vsize, vaddr, raw_sz, raw_ptr = struct.unpack_from("<IIII", data, sh + 8)
        if vaddr <= lc_rva < vaddr + max(vsize, raw_sz):
            lc_file_off = raw_ptr + (lc_rva - vaddr)
            break
    assert lc_file_off is not None, f"Load Config RVA {hex(lc_rva)} not in any section"
    lc_struct_sz, = struct.unpack_from("<I", data, lc_file_off)
    guard_flags, = struct.unpack_from("<I", data, lc_file_off + 0x90)
    assert lc_struct_sz >= 0x94, f"LoadConfig.Size too small: {hex(lc_struct_sz)}"
    assert (guard_flags & IMAGE_GUARD_CF_INSTRUMENTED) != 0, (
        f"GuardFlags missing IMAGE_GUARD_CF_INSTRUMENTED: {hex(guard_flags)}"
    )


def run_expect_ud2(exe_path, label):
    r = subprocess.run([exe_path], capture_output=True, timeout=30)
    rc_u32 = r.returncode & 0xFFFFFFFF
    assert rc_u32 == STATUS_ILLEGAL_INSTRUCTION, (
        f"{label}: expected UD2 trap (0x{STATUS_ILLEGAL_INSTRUCTION:08X}), got rc={r.returncode} (0x{rc_u32:08X})"
    )


def main():
    compiler, std_root, _test_dir, tmp = sys.argv[1:5]

    kcfi_src = os.path.join(tmp, "kcfi_mismatch.ax")
    with open(kcfi_src, "w", encoding="utf-8") as f:
        f.write(KCFI_MISMATCH_SRC)
    kcfi_exe = os.path.join(tmp, "kcfi_mismatch.exe")
    build_exe(compiler, std_root, kcfi_src, kcfi_exe, ["--hardened"])
    check_pe_guard_cf(kcfi_exe)
    run_expect_ud2(kcfi_exe, "kcfi_mismatch_o0")

    kcfi_exe_o1 = os.path.join(tmp, "kcfi_mismatch_o1.exe")
    build_exe(compiler, std_root, kcfi_src, kcfi_exe_o1, ["--hardened", "-O1"])
    run_expect_ud2(kcfi_exe_o1, "kcfi_mismatch_o1")

    canary_src = os.path.join(tmp, "canary_corrupt.ax")
    with open(canary_src, "w", encoding="utf-8") as f:
        f.write(CANARY_CORRUPT_SRC)
    canary_exe = os.path.join(tmp, "canary_corrupt.exe")
    build_exe(compiler, std_root, canary_src, canary_exe, ["--hardened"])
    run_expect_ud2(canary_exe, "canary_corrupt_o0")

    print("HARDENED-TRAPS PASS 4")


if __name__ == "__main__":
    main()
