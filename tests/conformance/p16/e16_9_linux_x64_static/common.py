#!/usr/bin/env python3
"""Shared helpers for the E16.9 Linux x86-64 static ELF conformance suite (T652, SPEC-80).

Every oracle in this directory is invoked by its `.test` manifest as
``python <oracle>.py {compiler} {root} {tmp}`` and prints one PASS line with the
number of cases it actually ran.  A case that cannot run on this host is never
counted as passed: the oracles either fail, or print an explicit NOT-CHECKED
line naming the leg that still needs another host (Windows / WSL).
"""

import hashlib
import os
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.name == "nt"
GREETING = "Xin chào thế giới"


class Suite:
    """One oracle run: compiler under test, repository root, scratch directory."""

    def __init__(self, argv, name):
        if len(argv) != 4:
            sys.stderr.write("usage: %s.py <compiler> <root> <tmp>\n" % name)
            sys.exit(2)
        self.name = name
        self.compiler = os.path.abspath(argv[1])
        self.root = os.path.abspath(argv[2])
        self.tmp = os.path.join(os.path.abspath(argv[3]), "e16_9_" + name)
        os.makedirs(self.tmp, exist_ok=True)
        self.cases = 0
        self.builds = 0
        self.runs = 0
        self.not_checked = []

    # --- reporting -------------------------------------------------------------------------

    def die(self, message):
        sys.stdout.buffer.write(("E16-9 %s FAIL %s\n" % (self.name, message)).encode("utf-8", "replace"))
        sys.exit(1)

    def check(self, cond, message):
        self.cases += 1
        if not cond:
            self.die(message)

    def skip_leg(self, what):
        """A leg this host cannot execute.  Recorded, never counted as a pass."""
        self.not_checked.append(what)
        print("E16-9 %s NOT-CHECKED %s" % (self.name, what))

    def finding(self, what):
        """A measured deviation from SPEC-80.  Printed and recorded in the README/report;
        the suite does not claim the rule passes."""
        self.not_checked.append("FINDING " + what)
        print("E16-9 %s FINDING %s" % (self.name, what))

    def done(self, extra=""):
        print("E16-9 %s PASS %d cases %d builds %d runs%s"
              % (self.name, self.cases, self.builds, self.runs, extra))

    # --- processes -------------------------------------------------------------------------

    def run(self, cmd, cwd=None, env=None, stdin=b"", timeout=600):
        return subprocess.run(cmd, cwd=cwd or self.root, env=env, input=stdin,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)

    def std_arg(self):
        return "--std-root=" + os.path.join(self.root, "std")

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def copy_program(self, name, sub=""):
        """A `programs/<name>.ax.in` fixture copied into the scratch directory."""
        dst = os.path.join(self.tmp, sub, name + ".ax")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(HERE, "programs", name + ".ax.in"), dst)
        return dst

    def build(self, inputs, name, flags=(), target="x86_64-linux", cwd=None, expect_fail=False):
        """`axiomc build` for `target` (None: no --target).  Returns (out_path, result)."""
        out = os.path.join(self.tmp, name)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        if os.path.exists(out):
            os.remove(out)
        cmd = [self.compiler, "build", self.std_arg()]
        if target is not None:
            cmd += ["--target", target]
        cmd += list(flags) + list(inputs) + ["-o", out]
        r = self.run(cmd, cwd=cwd)
        self.builds += 1
        if expect_fail:
            return out, r
        if r.returncode != 0 or not os.path.isfile(out):
            self.die("build %s: exit %s: %s" % (name, r.returncode,
                                                (r.stdout + r.stderr)[-3000:].decode("utf-8", "replace")))
        return out, r

    def build_ok(self, inputs, name, flags=(), target="x86_64-linux", cwd=None):
        return self.build(inputs, name, flags, target, cwd)[0]

    # --- running Linux programs --------------------------------------------------------------

    def linux_path(self, path):
        if not WINDOWS:
            return path
        r = self.run(["wsl.exe", "--exec", "wslpath", "-a", path])
        if r.returncode != 0:
            self.die("wslpath %s: %r" % (path, r.stderr))
        return r.stdout.decode("utf-8").strip()

    def execute_linux(self, exe, args=(), env=None, cwd=None, stdin=b"", timeout=120):
        """Run a Linux ELF.  On Windows through `wsl.exe --exec` (never `wsl.exe -- bash -c`,
        which expands `$` twice; SPEC-80 AXS-ELFS-049).  `cwd` is a host directory that must
        already exist; on Windows it is translated with wslpath."""
        self.runs += 1
        full_env = dict(os.environ)
        if env:
            for key, value in env.items():
                if value is None:
                    full_env.pop(key, None)
                else:
                    full_env[key] = value
        if not WINDOWS:
            return self.run([exe] + list(args), cwd=cwd, env=full_env, stdin=stdin, timeout=timeout)
        # wsl.exe --exec runs in the caller's directory translated to /mnt/...; environment
        # variables cross only when listed in WSLENV, so pass them through `env` instead.
        script_args = []
        if env:
            script_args = ["env"]
            for k, v in env.items():
                script_args += ["-u", k] if v is None else ["%s=%s" % (k, v)]
        cmd = ["wsl.exe", "--exec"] + script_args + [self.linux_path(exe)] + list(args)
        return self.run(cmd, cwd=cwd, env=full_env, stdin=stdin, timeout=timeout)

    def expect_run(self, what, r, code, stdout=None, stderr_has=None):
        self.cases += 1
        if r.returncode != code:
            self.die("%s: exit %s, expected %s; stdout %r stderr %r"
                     % (what, r.returncode, code, r.stdout[-800:], r.stderr[-800:]))
        if stdout is not None and r.stdout != stdout:
            self.die("%s: stdout %r, expected %r" % (what, r.stdout[-800:], stdout[-800:]))
        if stderr_has is not None and stderr_has not in r.stderr:
            self.die("%s: stderr %r lacks %r" % (what, r.stderr[-800:], stderr_has))

    def clang(self, src, obj, flags=()):
        """Compile a C fixture for x86_64-linux with clang (the independent ABI oracle).

        clang is required, not optional: without it the C-boundary cases prove nothing, so a
        missing clang is a failure of the suite, not a skip (ADR-0034)."""
        if shutil.which("clang") is None:
            self.die("clang not found: the C boundary oracle cannot run")
        cmd = ["clang", "--target=x86_64-linux-gnu", "-c", "-O1", "-ffreestanding",
               "-fno-stack-protector", "-mno-red-zone"] + list(flags) + [src, "-o", obj]
        r = self.run(cmd)
        if r.returncode != 0:
            self.die("clang %s: %s" % (src, (r.stdout + r.stderr).decode("utf-8", "replace")))
        return obj


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


# --- ELF64 parsing (independent of the compiler: written from SPEC-80 / the gABI) --------------


class Elf:
    def __init__(self, suite, path):
        self.suite = suite
        self.path = path
        self.data = read_bytes(path)
        d = self.data
        suite.check(len(d) >= 64 and d[:4] == b"\x7fELF", "%s: not an ELF file" % path)
        (self.e_type, self.e_machine, self.e_version, self.e_entry, self.e_phoff, self.e_shoff,
         self.e_flags, self.e_ehsize, self.e_phentsize, self.e_phnum, self.e_shentsize,
         self.e_shnum, self.e_shstrndx) = struct.unpack_from("<HHIQQQIHHHHHH", d, 16)
        self.phdrs = []
        for i in range(self.e_phnum):
            off = self.e_phoff + i * self.e_phentsize
            p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = \
                struct.unpack_from("<IIQQQQQQ", d, off)
            self.phdrs.append(dict(type=p_type, flags=p_flags, offset=p_offset, vaddr=p_vaddr,
                                   paddr=p_paddr, filesz=p_filesz, memsz=p_memsz, align=p_align))
        self.sections = []
        for i in range(self.e_shnum):
            off = self.e_shoff + i * self.e_shentsize
            name, s_type, flags, addr, offset, size, link, info, align, entsize = \
                struct.unpack_from("<IIQQQQIIQQ", d, off)
            self.sections.append(dict(name_off=name, type=s_type, flags=flags, addr=addr,
                                      offset=offset, size=size, link=link, info=info,
                                      align=align, entsize=entsize, name=""))
        if 0 <= self.e_shstrndx < len(self.sections):
            tab = self.sections[self.e_shstrndx]
            for s in self.sections:
                s["name"] = self._cstr(tab["offset"] + s["name_off"])

    def _cstr(self, off):
        end = self.data.find(b"\0", off)
        return self.data[off:end].decode("utf-8", "replace")

    def section(self, name):
        for s in self.sections:
            if s["name"] == name:
                return s
        return None

    def section_bytes(self, s):
        return self.data[s["offset"]:s["offset"] + s["size"]]

    def symbols(self):
        """(name, info, other, shndx, value, size) for every .symtab entry, in file order."""
        symtab = self.section(".symtab")
        if symtab is None:
            return []
        strtab = self.sections[symtab["link"]]
        out = []
        for i in range(symtab["size"] // 24):
            name, info, other, shndx, value, size = struct.unpack_from(
                "<IBBHQQ", self.data, symtab["offset"] + i * 24)
            out.append((self._cstr(strtab["offset"] + name), info, other, shndx, value, size))
        return out

    def relocations(self, sec_name):
        sec = self.section(sec_name)
        if sec is None:
            return []
        syms = self.symbols()
        out = []
        for i in range(sec["size"] // 24):
            r_offset, r_info, r_addend = struct.unpack_from("<QQq", self.data, sec["offset"] + i * 24)
            sym_idx, r_type = r_info >> 32, r_info & 0xFFFFFFFF
            out.append(dict(offset=r_offset, sym=syms[sym_idx][0] if sym_idx < len(syms) else "?",
                            sym_idx=sym_idx, type=r_type, addend=r_addend))
        return out

    def loads(self):
        return [p for p in self.phdrs if p["type"] == 1]  # PT_LOAD

    def bytes_at_vaddr(self, vaddr, n):
        for p in self.loads():
            if p["vaddr"] <= vaddr < p["vaddr"] + p["filesz"]:
                off = p["offset"] + (vaddr - p["vaddr"])
                return self.data[off:off + n]
        return None
