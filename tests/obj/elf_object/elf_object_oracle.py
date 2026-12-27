#!/usr/bin/env python3
"""T066c (SPEC-80 AXS-ELFS-021..026, -028, -029): ELF64 relocatable object & GNU ar tests.

usage: elf_object_oracle.py <axiomc> <build_dir> <tmp_dir> <repo_root>
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


class Fail(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def run(cmd, cwd=None, timeout=600):
    return subprocess.run(
        [str(c) for c in cmd],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )


def text(b):
    return b.decode("utf-8", "replace")


def to_linux_path(p: pathlib.Path) -> str:
    s = str(p.resolve())
    if os.name != "nt":
        return s
    r = run(["wsl.exe", "--exec", "wslpath", "-u", s])
    expect(r.returncode == 0, f"wslpath failed for {s}: {text(r.stderr)}")
    return text(r.stdout).strip()


def wsl_run(args, timeout=120):
    if os.name == "nt":
        return run(["wsl.exe", "--exec", *args], timeout=timeout)
    return run(args, timeout=timeout)


def wsl_available():
    if os.name != "nt":
        return shutil.which("readelf") is not None
    if shutil.which("wsl.exe") is None:
        return False
    r = run(["wsl.exe", "--exec", "which", "readelf", "nm", "objdump", "as", "ld", "ar"])
    return r.returncode == 0


def build_probe(axiomc, root, tmp):
    sys.path.insert(0, os.path.join(root, "tests", "selfhost"))
    import bundle_common as bc  # noqa: E402

    mods = [
        (m, "compiler")
        for m in (
            "compiler.kernel.id",
            "compiler.kernel.hash",
            "compiler.kernel.arena",
            "compiler.kernel.interner",
            "compiler.source.span",
            "compiler.source.manager",
            "compiler.diag.code",
            "compiler.diag.emitter",
            "compiler.obj.coff",
            "compiler.obj.writer",
            "compiler.obj",
            "compiler.link.pe",
            "compiler.link.import",
            "compiler.link.linker",
            "compiler.link",
            "compiler.elf.object",
            "compiler.elf.archive",
        )
    ]
    src = (
        bc.build_prelude_text(include_sym_pad=True, include_std_sys=True, root=root)
        + "\n"
        + bc.assemble_compiler_modules(mods, root=root)
        + "\n"
        + (HERE / "elf_obj_probe.ax.in").read_text(encoding="utf-8")
    )
    bundle = tmp / "elf_obj_probe_bundle.ax"
    bundle.write_text(src, encoding="utf-8", newline="\n")
    exe = tmp / ("elf_obj_probe" + (".exe" if os.name == "nt" else ""))
    r = run([axiomc, "build", "-o", exe, bundle], cwd=root, timeout=900)
    expect(r.returncode == 0, "probe build failed:\n" + text(r.stderr)[-4000:])
    return exe


def check_binutils(obj_path: pathlib.Path, label: str):
    lp = to_linux_path(obj_path)
    for tool_args in (["readelf", "-a", lp], ["nm", lp], ["objdump", "-dr", lp]):
        r = wsl_run(tool_args)
        expect(
            r.returncode == 0,
            f"{label}: {' '.join(tool_args)} failed ({r.returncode}):\n{text(r.stderr)}\n{text(r.stdout)}",
        )
        err = text(r.stderr).strip()
        expect(err == "", f"{label}: {' '.join(tool_args)} emitted warnings:\n{err}")


# ADR-0068 experiment start stub: maps 64 MiB stack, calls ax_main, prints UTF-8 / ints, exits with return value.
START_STUB_S = """\
.intel_syntax noprefix
.text
.global _start
_start:
    xor ebp, ebp
    cld
    mov r13, 67108864
    xor edi, edi
    mov rsi, r13
    mov edx, 3
    mov r10d, 0x24022
    mov r8, -1
    xor r9d, r9d
    mov eax, 9
    syscall
    cmp rax, -4095
    jae .fail
    lea rsp, [rax + r13]
    sub rsp, 32
    call ax_main
    mov edi, eax
    mov eax, 231
    syscall
.fail:
    mov edi, 101
    mov eax, 231
    syscall

.global __ax_host_print
__ax_host_print:
    push rdi
    push rsi
    mov rsi, qword ptr [rcx]
    mov rdx, qword ptr [rcx + 8]
    test rdx, rdx
    jz .pdone
    mov eax, 1
    mov edi, 1
    syscall
.pdone:
    pop rsi
    pop rdi
    ret

.global __ax_host_print_int
__ax_host_print_int:
    push rdi
    push rsi
    sub rsp, 32
    mov rax, rcx
    lea rsi, [rsp + 32]
    mov r8d, 10
    test rax, rax
    jns 1f
    neg rax
1:  xor edx, edx
    div r8
    add dl, 48
    dec rsi
    mov byte ptr [rsi], dl
    test rax, rax
    jnz 1b
    test rcx, rcx
    jns 2f
    dec rsi
    mov byte ptr [rsi], 45
2:  lea rdx, [rsp + 32]
    sub rdx, rsi
    mov eax, 1
    mov edi, 1
    syscall
    add rsp, 32
    pop rsi
    pop rdi
    ret

.global axiom_panic
axiom_panic:
    mov edi, 101
    mov eax, 231
    syscall
"""

REAL_PROG_AX = """\
module elf_obj_real_prog

fn mix7(a: i64, b: i64, c: i64, d: i64, e: i64, f: i64, g: i64) -> i64 {
    return a * 1000000 + b * 100000 + c * 10000 + d * 1000 + e * 100 + f * 10 + g
}

fn main() -> i32 {
    print("Xin chào thế giới\\n")
    let mut arr: [4096]i32 = [0i32; 4096]
    arr[0] = 20
    arr[4095] = 22
    let v = mix7(1, 2, 3, 4, 5, 6, 7)
    print_int(v)
    print("\\n")
    if v != 1234567 {
        return 1
    }
    return arr[0] + arr[4095]
}
"""

FOREIGN_ASM_S = """\
.intel_syntax noprefix
.text
.global gas_entry
.type gas_entry, @function
gas_entry:
    lea rax, [rip + .Lmsg]
    call ext_helper
    mov eax, offset flat:gas_data
    mov rdx, offset flat:gas_abs
    ret
.size gas_entry, . - gas_entry

.weak gas_weak
.type gas_weak, @function
gas_weak:
    ret
.size gas_weak, . - gas_weak

.section .rodata.str1.1,"aMS",@progbits,1
.Lmsg:
    .asciz "from gas"

.data
.global gas_data
gas_data:
    .quad gas_entry

.bss
.global gas_bss
gas_bss:
    .skip 16

.global gas_abs
.set gas_abs, 0x12345678
"""


def main():
    if len(sys.argv) != 5:
        print("usage: elf_object_oracle.py <axiomc> <build_dir> <tmp_dir> <repo_root>", file=sys.stderr)
        return 2
    axiomc, _build_dir, tmp_s, root = sys.argv[1:5]
    tmp = pathlib.Path(tmp_s)
    tmp.mkdir(parents=True, exist_ok=True)
    have_wsl = wsl_available()

    probe = build_probe(axiomc, root, tmp)

    # 1. Synthetic ELF64 writer, determinism, readelf/nm/objdump, round-trip.
    synth1 = tmp / "synth1.o"
    synth2 = tmp / "synth2.o"
    r1 = run([probe, "synth", synth1])
    r2 = run([probe, "synth", synth2])
    expect(r1.returncode == 0, f"synth1 failed: {text(r1.stdout)} {text(r1.stderr)}")
    expect(r2.returncode == 0, f"synth2 failed: {text(r2.stdout)} {text(r2.stderr)}")
    expect(synth1.read_bytes() == synth2.read_bytes(), "synth ELF64 output is not deterministic!")

    ri = run([probe, "inspect", synth1])
    expect(ri.returncode == 0, f"inspect synth1 failed: {text(ri.stdout)} {text(ri.stderr)}")
    expect(
        "secs=6 syms=9 rels=5 weak=1 groups=1 abs=1 axmeta=1" in text(ri.stdout),
        f"unexpected synth1 summary: {text(ri.stdout)}",
    )

    synth_rt = tmp / "synth_rt.o"
    rr = run([probe, "roundtrip", synth1, synth_rt])
    expect(rr.returncode == 0, f"roundtrip synth1 failed: {text(rr.stdout)} {text(rr.stderr)}")
    expect(
        "secs=6 syms=9 rels=5 weak=1 groups=1 abs=1 axmeta=1" in text(rr.stdout),
        f"unexpected synth_rt summary: {text(rr.stdout)}",
    )

    if have_wsl:
        check_binutils(synth1, "synth1.o")
        check_binutils(synth_rt, "synth_rt.o")
        re_out = text(wsl_run(["readelf", "-S", "-s", "-r", "-g", to_linux_path(synth1)]).stdout)
        expect("ABS" in re_out and "fee00000" in re_out.lower(), f"missing SHN_ABS LAPIC_BASE:\n{re_out}")
        expect("COMDAT" in re_out and "comdat_fn" in re_out, f"missing COMDAT group:\n{re_out}")
        expect("WEAK" in re_out and "weak_hook" in re_out, f"missing STB_WEAK:\n{re_out}")
        expect(".axmeta" in re_out, f"missing .axmeta:\n{re_out}")
        expect("R_X86_64_64" in re_out and "R_X86_64_PC32" in re_out and "R_X86_64_PLT32" in re_out
               and "R_X86_64_32S" in re_out, f"missing reloc types:\n{re_out}")
        # Verify .axmeta is PROGBITS with sh_flags == 0 (no SHF_ALLOC) directly from Elf64_Shdr bytes.
        import struct as _st
        raw_s1 = synth1.read_bytes()
        e_shoff = _st.unpack_from("<Q", raw_s1, 40)[0]
        e_shentsize, e_shnum, e_shstrndx = _st.unpack_from("<HHH", raw_s1, 58)
        shstr_off, shstr_sz = _st.unpack_from("<QQ", raw_s1, e_shoff + e_shstrndx * e_shentsize + 24)
        shstr = raw_s1[shstr_off : shstr_off + shstr_sz]
        found_axmeta = False
        for idx in range(e_shnum):
            base = e_shoff + idx * e_shentsize
            sh_name, sh_type, sh_flags = _st.unpack_from("<IIQ", raw_s1, base)
            end = shstr.index(b"\x00", sh_name)
            name = shstr[sh_name:end].decode("ascii", "replace")
            if name == ".axmeta":
                found_axmeta = True
                expect(sh_type == 1, f".axmeta sh_type={sh_type}, expected SHT_PROGBITS (1)")
                expect(sh_flags == 0, f".axmeta sh_flags={sh_flags:#x}, expected 0 (non-alloc)")
        expect(found_axmeta, "missing .axmeta section header in ELF64 binary")

    # 2. Real Axiom program COFF -> ELF64 -> round-trip -> GNU ld link -> run in WSL.
    prog_ax = tmp / "real_prog.ax"
    prog_ax.write_text(REAL_PROG_AX, encoding="utf-8", newline="\n")
    prog_coff = tmp / "real_prog.obj"
    r = run([axiomc, "build", prog_ax, "--emit=obj", "-o", prog_coff], cwd=root)
    expect(r.returncode == 0, f"emit=obj real_prog failed:\n{text(r.stderr)}")

    prog_elf = tmp / "real_prog.o"
    r = run([probe, "coff-to-elf", prog_coff, prog_elf])
    expect(r.returncode == 0, f"coff-to-elf failed: {text(r.stdout)} {text(r.stderr)}")

    prog_rt = tmp / "real_prog_rt.o"
    r = run([probe, "roundtrip", prog_elf, prog_rt])
    expect(r.returncode == 0, f"roundtrip real_prog failed: {text(r.stdout)} {text(r.stderr)}")

    if have_wsl:
        check_binutils(prog_elf, "real_prog.o")
        check_binutils(prog_rt, "real_prog_rt.o")
        stub_s = tmp / "start_stub.s"
        stub_s.write_text(START_STUB_S, encoding="utf-8", newline="\n")
        stub_o = tmp / "start_stub.o"
        r = wsl_run(["as", "-o", to_linux_path(stub_o), to_linux_path(stub_s)])
        expect(r.returncode == 0, f"as start_stub failed: {text(r.stderr)}")
        exe_out = tmp / "real_prog_elf"
        r = wsl_run(["ld", "-static", "-o", to_linux_path(exe_out), to_linux_path(stub_o), to_linux_path(prog_rt)])
        expect(r.returncode == 0, f"ld link failed: {text(r.stderr)}")
        r = wsl_run([to_linux_path(exe_out)])
        expect(r.returncode == 42, f"real_prog exit={r.returncode}, expected 42; stderr={text(r.stderr)}")
        expect("Xin chào thế giới\n".encode("utf-8") in r.stdout, f"unexpected stdout: {r.stdout!r}")
        expect(b"1234567\n" in r.stdout, f"missing 1234567 in stdout: {r.stdout!r}")

    # 3. Read foreign object generated by GNU `as` (and `clang` if installed).
    if have_wsl:
        gas_s = tmp / "foreign.s"
        gas_s.write_text(FOREIGN_ASM_S, encoding="utf-8", newline="\n")
        gas_o = tmp / "foreign.o"
        r = wsl_run(["as", "-o", to_linux_path(gas_o), to_linux_path(gas_s)])
        expect(r.returncode == 0, f"as foreign.s failed: {text(r.stderr)}")
        ri = run([probe, "inspect", gas_o])
        expect(ri.returncode == 0, f"inspect foreign.o failed: {text(ri.stdout)} {text(ri.stderr)}")
        gas_rt = tmp / "foreign_rt.o"
        rr = run([probe, "roundtrip", gas_o, gas_rt])
        expect(rr.returncode == 0, f"roundtrip foreign.o failed: {text(rr.stdout)} {text(rr.stderr)}")
        check_binutils(gas_rt, "foreign_rt.o")
        # Regression check (T066c QA Finding 1): SHT_NOBITS .bss sh_size must survive round-trip
        # even when gas_bss has st_size == 0.
        gas_rt_secs = text(wsl_run(["readelf", "-S", "-W", to_linux_path(gas_rt)]).stdout)
        bss_lines = [ln for ln in gas_rt_secs.splitlines() if " .bss " in ln and "NOBITS" in ln]
        expect(len(bss_lines) == 1, f"expected 1 .bss NOBITS section in foreign_rt.o:\n{gas_rt_secs}")
        expect("000010" in bss_lines[0], f"foreign_rt.o .bss sh_size lost (expected 0x10): {bss_lines[0]}")

        # Optional clang check
        rc_which = wsl_run(["which", "clang"])
        if rc_which.returncode == 0:
            c_src = tmp / "foreign_c.c"
            c_src.write_text("int c_add(int a, int b) { return a + b; }\n", encoding="utf-8", newline="\n")
            c_obj = tmp / "foreign_c.o"
            rc = wsl_run(["clang", "--target=x86_64-linux-gnu", "-c", to_linux_path(c_src), "-o", to_linux_path(c_obj)])
            expect(rc.returncode == 0, f"clang failed: {text(rc.stderr)}")
            ri = run([probe, "inspect", c_obj])
            expect(ri.returncode == 0, f"inspect clang obj failed: {text(ri.stdout)} {text(ri.stderr)}")

    # 4. Deterministic GNU `ar` writer/reader + long names + GNU `ar` interop.
    long_name = "very_long_member_filename_exceeding_15_chars.o"
    ar1 = tmp / "libtest1.a"
    ar2 = tmp / "libtest2.a"
    r1 = run([probe, "ar-write", ar1, "synth1.o", synth1, long_name, prog_rt])
    r2 = run([probe, "ar-write", ar2, "synth1.o", synth1, long_name, prog_rt])
    expect(r1.returncode == 0, f"ar-write1 failed: {text(r1.stdout)} {text(r1.stderr)}")
    expect(r2.returncode == 0, f"ar-write2 failed: {text(r2.stdout)} {text(r2.stderr)}")
    expect(ar1.read_bytes() == ar2.read_bytes(), "GNU ar output is not deterministic!")

    rar = run([probe, "ar-read", ar1])
    expect(rar.returncode == 0, f"ar-read failed: {text(rar.stdout)} {text(rar.stderr)}")
    expect("OK members=2" in text(rar.stdout), f"unexpected ar-read output: {text(rar.stdout)}")
    expect(long_name in text(rar.stdout), f"long member name missing from ar-read: {text(rar.stdout)}")

    rf = run([probe, "ar-find", ar1, "add_fn"])
    expect(rf.returncode == 0 and "FOUND 0" in text(rf.stdout), f"ar-find add_fn failed: {text(rf.stdout)}")
    rf2 = run([probe, "ar-find", ar1, "ax_main"])
    expect(rf2.returncode == 0 and "FOUND 1" in text(rf2.stdout), f"ar-find ax_main failed: {text(rf2.stdout)}")

    if have_wsl:
        r_art = wsl_run(["ar", "t", to_linux_path(ar1)])
        expect(r_art.returncode == 0, f"ar t failed: {text(r_art.stderr)}")
        expect("synth1.o" in text(r_art.stdout) and long_name in text(r_art.stdout), f"ar t mismatch: {text(r_art.stdout)}")
        r_nm = wsl_run(["nm", "--print-armap", to_linux_path(ar1)])
        expect(r_nm.returncode == 0, f"nm --print-armap failed: {text(r_nm.stderr)}")
        expect("add_fn" in text(r_nm.stdout) and "ax_main" in text(r_nm.stdout), f"nm armap mismatch: {text(r_nm.stdout)}")

        # Read an archive produced by GNU `ar rcs`
        gas_ar = tmp / "libgnu.a"
        r_gar = wsl_run(["ar", "rcs", to_linux_path(gas_ar), to_linux_path(synth1), to_linux_path(gas_o)])
        expect(r_gar.returncode == 0, f"gnu ar rcs failed: {text(r_gar.stderr)}")
        rg = run([probe, "ar-read", gas_ar])
        expect(rg.returncode == 0 and "OK members=2" in text(rg.stdout), f"ar-read libgnu.a failed: {text(rg.stdout)}")

    # 5. Negative tests (AXS-ELFS-028, AXS-ELFS-029).
    valid_obj = bytearray(synth1.read_bytes())

    def expect_obj_err(name, data_bytes, expected_code_substr):
        p = tmp / name
        p.write_bytes(data_bytes)
        r = run([probe, "inspect", p])
        expect(r.returncode != 0, f"negative {name} unexpectedly passed: {text(r.stdout)}")
        expect(expected_code_substr in text(r.stdout), f"negative {name} wrong error: {text(r.stdout)}")

    expect_obj_err("neg_empty.o", b"", "ERR 2 ")
    expect_obj_err("neg_trunc.o", bytes(valid_obj[:32]), "ERR 2 ")
    bad_magic = bytearray(valid_obj)
    bad_magic[0:4] = b"NOPE"
    expect_obj_err("neg_magic.o", bytes(bad_magic), "ERR 3 ")
    bad_class = bytearray(valid_obj)
    bad_class[4] = 1  # ELFCLASS32
    expect_obj_err("neg_class.o", bytes(bad_class), "ERR 4 ")
    bad_data = bytearray(valid_obj)
    bad_data[5] = 2  # ELFDATA2MSB
    expect_obj_err("neg_data.o", bytes(bad_data), "ERR 5 ")
    bad_type = bytearray(valid_obj)
    bad_type[16:18] = (2).to_bytes(2, "little")  # ET_EXEC
    expect_obj_err("neg_type.o", bytes(bad_type), "ERR 7 ")
    bad_mach = bytearray(valid_obj)
    bad_mach[18:20] = (183).to_bytes(2, "little")  # EM_AARCH64
    expect_obj_err("neg_mach.o", bytes(bad_mach), "ERR 8 ")

    valid_ar = bytearray(ar1.read_bytes())

    def expect_ar_err(name, data_bytes, expected_code_substr):
        p = tmp / name
        p.write_bytes(data_bytes)
        r = run([probe, "ar-read", p])
        expect(r.returncode != 0, f"negative {name} unexpectedly passed: {text(r.stdout)}")
        expect(expected_code_substr in text(r.stdout), f"negative {name} wrong error: {text(r.stdout)}")

    expect_ar_err("neg_ar_trunc.a", b"!<ar", "ERR 2 ")
    expect_ar_err("neg_ar_magic.a", b"NOTARCH\n", "ERR 3 ")
    bad_hdr = bytearray(valid_ar)
    bad_hdr[8 + 58] = ord("X")
    expect_ar_err("neg_ar_fmag.a", bytes(bad_hdr), "ERR 4 ")
    bad_sz = bytearray(valid_ar)
    bad_sz[8 + 48 : 8 + 58] = b"NOTANUM   "
    expect_ar_err("neg_ar_size.a", bytes(bad_sz), "ERR 4 ")
    bad_sym = bytearray(valid_ar)
    bad_sym[8 + 60 : 8 + 64] = (999999).to_bytes(4, "big")
    expect_ar_err("neg_ar_sym.a", bytes(bad_sym), "ERR 5 ")

    sys.stdout.buffer.write(b"ELF-OBJECT-OK\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as exc:
        print("ELF-OBJECT-FAIL:", exc, file=sys.stderr)
        sys.exit(1)
