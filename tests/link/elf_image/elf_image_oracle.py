#!/usr/bin/env python3
"""T066b (SPEC-80 AXS-ELFS-009, -030..034, -036, -037, -054..056): the static ELF64 image writer of `compiler/elf`.

usage: elf_image_oracle.py <axiomc> <build_dir> <tmp_dir> <repo_root>

A probe program (`elf_probe.ax.in` bundled with the live `compiler/link` and `compiler/elf` modules) reads COFF objects
made by `axiomc build --emit=obj` and writes ELF files. The files are checked structurally on every host (own parser,
`readelf` when present, the start code and stubs against GNU `as` when present, determinism) and are run on Linux:
directly on a Linux host, through `wsl.exe --exec` on Windows. Without WSL the run part is skipped with a message.
"""

from __future__ import annotations

import os
import pathlib
import shutil
import struct
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PROGRAMS = HERE / "programs"
STACK_64M = 67108864

PT_LOAD, PT_GNU_STACK = 1, 0x6474E551
GREETING = "Xin chào thế giới\n".encode("utf-8")

RUN_STDOUT = (
    GREETING
    + b"1234567\n"                 # elf_mix(1..7): 7 arguments
    + b"4336\n"                    # .data 4000 + 321, .bss 0 + 7 + 8, total 4336
    + b"30000\n"                   # elf_deep(30000): 776-byte frames, more than 22 MiB of stack
    + b"-9223372036854775808\n"
    + b"18446744073709551615\n"
    + b"0\n"
    + b"1\n"                       # argc, read through __ax_linux_stack0
)


class Fail(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def run(cmd, cwd=None, timeout=600):
    return subprocess.run([str(c) for c in cmd], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout)


def text(b):
    return b.decode("utf-8", "replace")


# --- building ---------------------------------------------------------------------------------------------------

def build_probe(axiomc, root, tmp):
    sys.path.insert(0, os.path.join(root, "tests", "selfhost"))
    import bundle_common as bc  # noqa: E402

    mods = [(m, "compiler") for m in (
        "compiler.kernel.id", "compiler.kernel.hash", "compiler.kernel.arena", "compiler.kernel.interner",
        "compiler.source.span", "compiler.source.manager", "compiler.diag.code", "compiler.diag.emitter",
        "compiler.obj.coff", "compiler.obj.writer", "compiler.obj", "compiler.link.pe", "compiler.link.import",
        "compiler.link.linker", "compiler.link", "compiler.elf.start", "compiler.elf.image", "compiler.elf")]
    src = (
        bc.build_prelude_text(include_sym_pad=True, include_std_sys=True, root=root)
        + "\n" + bc.assemble_compiler_modules(mods, root=root)
        + "\n" + (HERE / "elf_probe.ax.in").read_text(encoding="utf-8")
    )
    bundle = tmp / "elf_probe_bundle.ax"
    bundle.write_text(src, encoding="utf-8", newline="\n")
    exe = tmp / ("elf_probe" + (".exe" if os.name == "nt" else ""))
    r = run([axiomc, "build", "-o", exe, bundle], cwd=root, timeout=900)
    expect(r.returncode == 0, "probe build failed:\n" + text(r.stderr)[-4000:])
    return exe


def compile_obj(axiomc, root, tmp, name, extra=()):
    out = tmp / (name + ".obj")
    r = run([axiomc, "build", PROGRAMS / (name + ".ax"), "--emit=obj", "-o", out, *extra], cwd=root)
    expect(r.returncode == 0, "emit=obj %s failed:\n%s" % (name, text(r.stderr)))
    return out


def compile_single(axiomc, root, tmp):
    """`run_main.ax` and `run_lib.ax` as one module in one object."""
    main_src = (PROGRAMS / "run_main.ax").read_text(encoding="utf-8")
    lib_src = (PROGRAMS / "run_lib.ax").read_text(encoding="utf-8")
    a = main_src.index('extern "C" {')
    b = main_src.index("}\n", a) + 2
    src = tmp / "run_one.ax"
    src.write_text(main_src[:a] + main_src[b:] + lib_src.replace("module elf_lib\n", ""), encoding="utf-8",
                   newline="\n")
    src_text = src.read_text(encoding="utf-8")
    src.write_text(src_text.replace("unsafe { elf_mix(1, 2, 3, 4, 5, 6, 7) }", "elf_mix(1, 2, 3, 4, 5, 6, 7)")
                   .replace("unsafe { elf_deep(30000) }", "elf_deep(30000)"), encoding="utf-8", newline="\n")
    out = tmp / "run_one.obj"
    r = run([axiomc, "build", src, "--emit=obj", "-o", out], cwd=root)
    expect(r.returncode == 0, "emit=obj run_one failed:\n" + text(r.stderr))
    return out


def link(probe, tmp, out_name, objs, reserve=0, gc=0, entry="-"):
    out = tmp / out_name
    if out.exists():
        out.unlink()
    r = run([probe, out, reserve, gc, entry, *objs], cwd=tmp)
    return r, out


def link_ok(probe, tmp, out_name, objs, **kw):
    r, out = link(probe, tmp, out_name, objs, **kw)
    expect(r.returncode == 0, "link %s failed (%s): %s%s" % (out_name, r.returncode, text(r.stdout), text(r.stderr)))
    return out


# --- structure --------------------------------------------------------------------------------------------------

class Elf:
    def __init__(self, path):
        d = self.data = path.read_bytes()
        expect(d[:16] == b"\x7fELF\x02\x01\x01" + b"\0" * 9, "bad e_ident in %s" % path.name)
        (self.type, self.machine, ver, self.entry, phoff, shoff, flags, ehsize, phentsize, phnum, shentsize, shnum,
         shstrndx) = struct.unpack_from("<HHIQQQIHHHHHH", d, 16)
        expect((self.type, self.machine, ver, phoff, flags, ehsize, phentsize, shentsize)
               == (2, 62, 1, 64, 0, 64, 56, 64), "bad ELF header in %s" % path.name)
        self.segments = [dict(zip(("type", "flags", "off", "vaddr", "paddr", "filesz", "memsz", "align"),
                                  struct.unpack_from("<IIQQQQQQ", d, phoff + 56 * i))) for i in range(phnum)]
        raw = [dict(zip(("name", "type", "flags", "addr", "off", "size", "link", "info", "align", "entsize"),
                        struct.unpack_from("<IIQQQQIIQQ", d, shoff + 64 * i))) for i in range(shnum)]
        names = raw[shstrndx]
        for s in raw:
            s["name"] = self._cstr(names["off"] + s["name"])
        self.sections = {s["name"]: s for s in raw[1:]}
        self.symbols = {}
        self.symbol_order = []
        sym, strt = self.sections[".symtab"], self.sections[".strtab"]
        expect(sym["info"] == 1 and sym["entsize"] == 24, "symtab header")
        for i in range(1, sym["size"] // 24):
            nm, info, other, shndx, value, size = struct.unpack_from("<IBBHQQ", d, sym["off"] + 24 * i)
            n = self._cstr(strt["off"] + nm)
            expect(info >> 4 == 1, "non-global symbol after sh_info: " + n)
            self.symbols[n] = (value, info, shndx)
            self.symbol_order.append(n.encode())

    def _cstr(self, off):
        return self.data[off:self.data.index(b"\0", off)].decode("utf-8")

    def at(self, vaddr, n):
        s = self.sections[".text"]
        o = s["off"] + (vaddr - s["addr"])
        return self.data[o:o + n]


def check_structure(path, hosted=True):
    e = Elf(path)
    loads = [s for s in e.segments if s["type"] == PT_LOAD]
    stacks = [s for s in e.segments if s["type"] == PT_GNU_STACK]
    expect(len(loads) + len(stacks) == len(e.segments), "unexpected program header type (PT_INTERP, PT_DYNAMIC ...)")
    expect(len(stacks) == 1 and stacks[0]["flags"] == 6, "PT_GNU_STACK must be RW and not executable")
    expect([s["flags"] for s in loads] in ([5], [5, 4], [5, 6], [5, 4, 6]), "PT_LOAD flags %s" % loads)
    expect(loads[0]["vaddr"] == 0x400000 and loads[0]["off"] == 0, "first segment must map the headers at 0x400000")
    end = 0
    for s in loads:
        expect(s["flags"] & 3 != 3, "writable and executable segment")
        expect(s["align"] == 0x1000 and s["vaddr"] % 0x1000 == s["off"] % 0x1000, "page congruence")
        expect(s["memsz"] >= s["filesz"] and s["paddr"] == s["vaddr"], "segment sizes")
        expect(s["vaddr"] >= end, "segments overlap or share a page")
        end = (s["vaddr"] + s["memsz"] + 0xFFF) & ~0xFFF
        expect(s["off"] + s["filesz"] <= len(e.data), "segment beyond end of file")
    for name, s in e.sections.items():
        if s["flags"] & 2:
            seg = [g for g in loads if g["vaddr"] <= s["addr"] and s["addr"] + s["size"] <= g["vaddr"] + g["memsz"]]
            expect(len(seg) == 1, "%s is not inside one segment" % name)
            want = {".text": 5, ".rodata": 4, ".data": 6, ".bss": 6}[name]
            expect(seg[0]["flags"] == want, "%s in a segment with flags %d" % (name, seg[0]["flags"]))
            expect(s["addr"] % s["align"] == 0, "%s misaligned" % name)
    expect(e.symbol_order == sorted(e.symbol_order), "symbols are not sorted by name")
    expect(not any(n.startswith("KERNEL32") and e.symbols[n][2] == 0 for n in e.symbols), "undefined symbol")
    if hosted:
        expect(e.entry == e.symbols["_start"][0], "e_entry is not _start")
    return e


def check_readelf(paths):
    tool = shutil.which("readelf")
    if tool is None:
        print("note: readelf not found, its check is skipped", file=sys.stderr)
        return
    for p in paths:
        r = run([tool, "-hlSs", p])
        expect(r.returncode == 0 and not r.stderr and b"Warning" not in r.stdout,
               "readelf on %s: %s" % (p.name, text(r.stderr)))


def stub_routines(tmp):
    """Routine name -> bytes, assembled from elf_stubs.s; None when GNU as / objcopy / nm are missing."""
    tools = [shutil.which(t) for t in ("as", "objcopy", "nm")]
    if not all(tools):
        return None
    asm, objcopy, nm = tools
    obj, raw = tmp / "elf_stubs.o", tmp / "elf_stubs.bin"
    for cmd in ([asm, "--64", "-o", obj, HERE / "elf_stubs.s"], [objcopy, "-O", "binary", "-j", ".text", obj, raw]):
        r = run(cmd)
        expect(r.returncode == 0, "assembling elf_stubs.s: " + text(r.stderr))
    syms = {}
    for line in text(run([nm, obj]).stdout).splitlines():
        parts = line.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)
    code = raw.read_bytes()
    pairs = {"start_head": "start_store", "start_store": "start_body", "start_body": "start_end",
             "panic": "panic_end", "print": "print_end", "printint": "printint_end", "hookset": "hookset_end"}
    return {a: code[syms[a]:syms[b]] for a, b in pairs.items()}


def same_bytes(actual, want, masked, what):
    a, w = bytearray(actual), bytearray(want)
    for off, n in masked:
        a[off:off + n] = w[off:off + n] = b"\0" * n
    expect(a == w, "%s differs from GNU as:\n got %s\nwant %s" % (what, a.hex(), w.hex()))


def check_stubs(e, routines):
    start = e.symbols["_start"][0]
    pos = start
    parts = [("start_head", [])]
    parts += [("start_store", [(3, 4)])] * len(stack0_symbols(e))
    parts.append(("start_body", [(2, 8), (0x78, 4), (0x94, 4)]))
    for name, masked in parts:
        want = routines[name]
        same_bytes(e.at(pos, len(want)), want, masked, name)
        pos += len(want)
    for sym, name, masked in (("axiom_panic", "panic", [(0x37, 4)]), ("__ax_host_print", "print", []),
                              ("__ax_host_print_int", "printint", []),
                              ("__ax_panic_hook_set", "hookset", [(6, 4)])):
        want = routines[name]
        same_bytes(e.at(e.symbols[sym][0], len(want)), want, masked, sym)


def stack0_symbols(e):
    return [n for n in e.symbols if n.endswith("__ax_linux_stack0")]


def stack_size(e):
    """The imm64 of `movabs r13` in `_start`: after the 3 byte head and the 7 byte stores."""
    return struct.unpack("<Q", e.at(e.symbols["_start"][0] + 3 + 7 * len(stack0_symbols(e)) + 2, 8))[0]


# --- running ----------------------------------------------------------------------------------------------------

def to_wsl(p):
    p = pathlib.Path(p).resolve()
    return "/mnt/%s/%s" % (p.drive[0].lower(), p.as_posix()[3:])


def linux_runner(tmp):
    """Returns a function that runs an ELF file and returns the CompletedProcess, or (None, reason)."""
    if sys.platform.startswith("linux"):
        def direct(path):
            os.chmod(path, 0o755)
            return run([path], timeout=120)
        return direct, ""
    wsl = shutil.which("wsl.exe")
    if wsl is None:
        return None, "wsl.exe not found"

    try:
        r = run([wsl, "--exec", "test", "-d", to_wsl(tmp)], timeout=120)
    except (OSError, subprocess.TimeoutExpired) as ex:
        return None, "WSL does not start: %s" % ex
    if r.returncode != 0:
        return None, "WSL cannot see %s" % to_wsl(tmp)

    def through_wsl(path):
        return run([wsl, "--exec", to_wsl(path)], timeout=120)
    return through_wsl, ""


def expect_closed_pipe_exit(path, code):
    """The program writes to a pipe without a reader and still ends with its own exit code (SIGPIPE ignored)."""
    py = ("import os,subprocess,sys; r,w=os.pipe(); os.close(r); "
          "sys.exit(subprocess.run([sys.argv[1]], stdout=w).returncode & 255)")
    if sys.platform.startswith("linux"):
        cmd = [sys.executable, "-c", py, path]
    else:
        cmd = [shutil.which("wsl.exe"), "--exec", "python3", "-c", py, to_wsl(path)]
    r = run(cmd, timeout=120)
    expect(r.returncode == code, "%s with a closed stdout: exit %d, want %d %r" % (path.name, r.returncode, code, r.stderr))


def expect_run(runner, path, code, stdout, stderr=b""):
    r = runner(path)
    expect((r.returncode, r.stdout, r.stderr) == (code, stdout, stderr),
           "%s: exit %d (want %d)\nstdout %r\nwant   %r\nstderr %r\nwant   %r"
           % (path.name, r.returncode, code, r.stdout, stdout, r.stderr, stderr))


# --- cases ------------------------------------------------------------------------------------------------------

def main():
    if len(sys.argv) < 5:
        sys.stderr.write(__doc__)
        return 2
    axiomc = os.path.abspath(sys.argv[1])
    tmp = pathlib.Path(sys.argv[3]).resolve()
    root = os.path.abspath(sys.argv[4])
    tmp.mkdir(parents=True, exist_ok=True)

    probe = build_probe(axiomc, root, tmp)
    objs = {n: compile_obj(axiomc, root, tmp, n)
            for n in ("run_main", "run_lib", "panic", "hook", "undefined", "gc")}
    objs["freestanding"] = compile_obj(axiomc, root, tmp, "freestanding", ("--profile", "freestanding"))

    # Positive links: structure, determinism.
    images = {}
    images["run"] = link_ok(probe, tmp, "run.elf", [objs["run_main"], objs["run_lib"]], reserve=STACK_64M)
    again = link_ok(probe, tmp, "run_again.elf", [objs["run_main"], objs["run_lib"]], reserve=STACK_64M)
    expect(images["run"].read_bytes() == again.read_bytes(), "two links of the same objects differ")
    one = compile_single(axiomc, root, tmp)
    images["run_one"] = link_ok(probe, tmp, "run_one.elf", [one], reserve=STACK_64M)
    images["run_rev"] = link_ok(probe, tmp, "run_rev.elf", [objs["run_lib"], objs["run_main"]], reserve=STACK_64M)
    for n in ("panic", "hook"):
        images[n] = link_ok(probe, tmp, n + ".elf", [objs[n]])
    images["gc"] = link_ok(probe, tmp, "gc.elf", [objs["gc"]], gc=1)
    images["nostack"] = link_ok(probe, tmp, "nostack.elf", [objs["panic"]], reserve=1 << 47)
    images["free"] = link_ok(probe, tmp, "free.elf", [objs["freestanding"]], entry="elf_entry_point")

    parsed = {k: check_structure(v, hosted=k != "free") for k, v in images.items()}
    check_readelf(list(images.values()))

    e = parsed["run"]
    expect([s["flags"] for s in e.segments if s["type"] == PT_LOAD] == [5, 4, 6], "expected RX, R and RW segments")
    bss, data = e.sections[".bss"], e.sections[".data"]
    expect(bss["type"] == 8 and bss["size"] >= 4096 and data["size"] >= 8, ".data / .bss split")
    expect(stack_size(e) == STACK_64M + 4096, "stack reserve not stored in _start")
    expect(stack_size(parsed["panic"]) == 0x100000 + 4096, "default stack reserve must be 1 MiB")
    free = parsed["free"]
    expect(free.entry == free.symbols["elf_entry_point"][0], "freestanding e_entry is not the @entry function")
    expect("_start" not in free.symbols and "axiom_panic" not in free.symbols, "stubs in a freestanding image")
    expect("elf_unused" not in parsed["gc"].symbols, "--gc-sections kept an unreferenced section")

    routines = stub_routines(tmp)
    if routines is None:
        print("note: GNU as not found, the stub byte comparison is skipped", file=sys.stderr)
    else:
        for k in ("run", "panic", "hook"):
            check_stubs(parsed[k], routines)

    # Negative links: exit 1, the diagnostic, no file.
    negatives = [
        ("undefined", [objs["undefined"]], 0, "DIAG 112 elf_nobody_defines_this"),
        ("gc_off", [objs["gc"]], 0, "DIAG 112 elf_nobody_defines_this"),
        ("duplicate", [objs["run_main"], objs["run_lib"], objs["run_lib"]], 0, "DIAG 113 duplicate symbol: "),
        ("out_of_range", [":far"], 0, "DIAG 114 "),
    ]
    for name, inputs, gc, want in negatives:
        r, out = link(probe, tmp, name + ".elf", inputs, gc=gc)
        expect(r.returncode == 1 and want in text(r.stdout), "%s: exit %d, %r" % (name, r.returncode, r.stdout))
        expect(not out.exists(), name + " wrote a file")

    # A user `@section` is loaded whatever its name starts with; a reference into a section that the image does not
    # have is an error that names the symbol and the section.
    images["sections"] = link_ok(probe, tmp, "sections.elf", [compile_obj(axiomc, root, tmp, "sections_kept")])
    parsed["sections"] = check_structure(images["sections"])
    for name, symbol, section, extra, entry in (
            ("dropped_data", "LOST", ".pdata", (), "-"),
            ("dropped_suffix", "LOST", ".pdata$", (), "-"),
            ("dropped_entry", "elf_lost_entry", ".xdata", ("--profile", "freestanding"), "elf_lost_entry")):
        r, out = link(probe, tmp, name + ".elf", [compile_obj(axiomc, root, tmp, name, extra)], entry=entry)
        said = text(r.stdout)
        expect(r.returncode == 1 and symbol in said and "is in section " + section in said,
               "%s: exit %d, %r" % (name, r.returncode, r.stdout))
        expect(not out.exists(), name + " wrote a file")

    # Two definitions of `__ax_linux_stack0`: `_start` fills both.
    images["stacks"] = link_ok(probe, tmp, "stacks.elf", [compile_obj(axiomc, root, tmp, "stacks_main"),
                                                          compile_obj(axiomc, root, tmp, "stacks_lib")])
    parsed["stacks"] = check_structure(images["stacks"])
    expect(len(stack0_symbols(parsed["stacks"])) == 2, "expected two __ax_linux_stack0 symbols")
    if routines is not None:
        check_stubs(parsed["stacks"], routines)

    # The same panic on Windows gives the text the Linux image must write.
    panic_err = None
    if os.name == "nt":
        pe = tmp / "panic_pe.exe"
        r = run([axiomc, "build", PROGRAMS / "panic.ax", "-o", pe], cwd=root)
        expect(r.returncode == 0, "PE build of panic.ax: " + text(r.stderr))
        r = run([pe])
        expect(r.returncode == 101 and r.stdout == b"before\n" and r.stderr, "Windows panic behaviour changed")
        panic_err = r.stderr

    runner, reason = linux_runner(tmp)
    if runner is None:
        sys.stdout.buffer.write(b"ELF-IMAGE-OK\n")
        print("note: run part skipped: " + reason, file=sys.stderr)
        return 0

    expect_run(runner, images["run"], 42, RUN_STDOUT)
    expect_run(runner, images["run_rev"], 42, RUN_STDOUT)
    expect_run(runner, images["run_one"], 42, RUN_STDOUT)
    expect_closed_pipe_exit(images["run"], 42)
    expect_run(runner, images["sections"], 0, b"1234\n5678\n9012\n3456\n7890\n")
    expect_run(runner, images["stacks"], 0, b"1\n1\n")
    r = runner(images["panic"])
    expect(r.returncode == 101 and r.stdout == b"before\n" and b"index" in r.stderr, "panic run: %r %r" % (r, r.stderr))
    if panic_err is not None:
        expect(r.stderr == panic_err, "panic text %r differs from Windows %r" % (r.stderr, panic_err))
    msg = r.stderr
    expect_run(runner, images["hook"], 101, b"0\nhook saw %d bytes\n" % len(msg), msg)
    expect_run(runner, images["gc"], 0, b"gc\n")
    expect_run(runner, images["nostack"], 101, b"", b"axiom: cannot create the main stack\n")

    sys.stdout.buffer.write(b"ELF-IMAGE-OK\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Fail as ex:
        sys.stderr.write("FAIL: %s\n" % ex)
        raise SystemExit(1)
