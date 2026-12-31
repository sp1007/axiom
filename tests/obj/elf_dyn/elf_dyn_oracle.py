#!/usr/bin/env python3
"""T658 (SPEC-82): ELF64 dynamic tables emitted by compiler/obj/elf_dyn,
verified structurally, with readelf -d -r -s -l and by the dynamic loader (dlopen, dlsym).
On Windows the Linux programs run in WSL.

usage: elf_dyn_oracle.py <axiomc> <build_dir> <tmp_dir> <repo_root>
"""

from __future__ import annotations

import os
import pathlib
import struct
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


class Fail(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def run(cmd, cwd=None, timeout=900):
    return subprocess.run(
        [str(c) for c in cmd],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )


def to_linux_path(p):
    if os.name != "nt":
        return str(p)
    r = run(["wsl.exe", "--exec", "wslpath", "-u", str(p).replace("\\", "/")])
    expect(r.returncode == 0, f"wslpath failed for {p}: {text(r.stderr)}")
    return text(r.stdout).strip()


def linux_run(args, timeout=120):
    return run((["wsl.exe", "--exec"] if os.name == "nt" else []) + list(args), timeout=timeout)


LOAD = """import ctypes, sys
lib = ctypes.CDLL(sys.argv[1])
lib.plugin_fma_i64
try:
    lib.no_such_symbol
except AttributeError:
    print("LOADED")
"""


def text(b):
    return b.decode("utf-8", "replace")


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
            "compiler.obj.elf_dyn",
            "compiler.target.x64.pic",
        )
    ]
    src = (
        bc.build_prelude_text(include_sym_pad=True, include_std_sys=True, root=root, target="x86_64-linux")
        + "\n"
        + bc.assemble_compiler_modules(mods, root=root)
        + "\n"
        + (HERE / "elf_dyn_probe.ax.in").read_text(encoding="utf-8")
    )
    bundle = tmp / "elf_dyn_probe_bundle.ax"
    bundle.write_text(src, encoding="utf-8", newline="\n")
    exe = tmp / ("elf_dyn_probe" + (".exe" if os.name == "nt" else ""))
    r = run([axiomc, "build", "--target", "x86_64-linux", "-o", exe, bundle], cwd=root)
    expect(r.returncode == 0, "probe build failed:\n" + text(r.stderr)[-4000:])
    return exe


def main():
    axiomc, _build, tmp, root = sys.argv[1:5]
    if not os.path.isabs(axiomc):
        axiomc = os.path.join(root, axiomc)
    tmp = pathlib.Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    probe = build_probe(axiomc, root, tmp)
    out = tmp / "libx.so"
    r = linux_run([to_linux_path(probe), to_linux_path(tmp) + "/libx.so"])
    expect(r.returncode == 0, f"probe exit {r.returncode}: {text(r.stderr)}")
    data = out.read_bytes()
    expect(data[:4] == b"\x7fELF" and data[4] == 2 and data[5] == 1, "ELF64 LE magic")
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    expect(e_type == 3, f"e_type ET_DYN, got {e_type}")
    expect(e_machine == 62, f"e_machine x86-64, got {e_machine}")

    # .dynamic at 0x308: tags include NEEDED/SONAME/GNU_HASH/BIND_NOW, ends NULL
    tags = {}
    off = 0x308
    while True:
        tag, val = struct.unpack_from("<qQ", data, off)
        off += 16
        if tag == 0:
            break
        tags.setdefault(tag, []).append(val)
        expect(off < 0x438, ".dynamic not terminated before .got")
    for tag, name in ((1, "DT_NEEDED"), (14, "DT_SONAME"), (0x6FFFFEF5, "DT_GNU_HASH"),
                      (24, "DT_BIND_NOW"), (23, "DT_JMPREL"), (3, "DT_PLTGOT")):
        expect(tag in tags, f"missing {name}")
    expect(tags[0x6FFFFFF9] == [1], "DT_RELACOUNT == 1")

    # .rela.plt: one JUMP_SLOT for symbol 1 (puts)
    r_off, r_info, _ = struct.unpack_from("<QQq", data, 0x2D0)
    expect(r_off == 0x458 and (r_info >> 32) == 1 and (r_info & 0xFFFFFFFF) == 7,
           "rela.plt JUMP_SLOT puts")

    # .plt entry: jmp [rip+disp], push 0, jmp PLT[0]
    expect(data[0x2F8:0x2FA] == b"\xff\x25", "plt jmp opcode")
    expect(data[0x2FE] == 0x68 and data[0x303] == 0xE9, "plt push/jmp opcodes")

    # Program headers: GNU_RELRO present, GNU_STACK non-executable
    ph_types = []
    for i in range(4):
        p_type, p_flags = struct.unpack_from("<II", data, 64 + i * 56)
        ph_types.append((p_type, p_flags))
    expect(any(t == 0x6474E552 for t, _ in ph_types), "PT_GNU_RELRO present")
    stack = [f for t, f in ph_types if t == 0x6474E551]
    expect(stack and not (stack[0] & 1), "PT_GNU_STACK non-executable")

    if linux_run(["which", "readelf"]).returncode == 0:
        r = linux_run(["readelf", "-d", "-r", "-s", "-l", "-W", to_linux_path(out)])
        out_text = text(r.stdout) + text(r.stderr)
        expect(r.returncode == 0 and "readelf: Error" not in out_text and "readelf: Warning" not in out_text,
               "readelf failed:\n" + out_text[:2000])
        for needle in ("SONAME", "libx.so", "NEEDED", "libc.so.6", "BIND_NOW",
                       "JUMP_SLOT", "GLOB_DAT", "RELATIVE", "puts",
                       "plugin_fma_i64", "GNU_RELRO", "GNU_STACK"):
            expect(needle in out_text, f"readelf output missing {needle}:\n{out_text[-2000:]}")
    r = linux_run(["python3", "-c", LOAD, to_linux_path(out)])
    expect(text(r.stdout).strip() == "LOADED", f"dlopen/dlsym rc={r.returncode}: {text(r.stderr)[-1500:]}")
    sys.stdout.buffer.write(b"ELF-DYN-OK\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Fail as e:
        print("FAIL:", e, file=sys.stderr)
        sys.exit(1)
