#!/usr/bin/env python3
"""Shared helpers for the E16.2 Linux ELF dynamic conformance suite (T660, SPEC-82).

Oracles are invoked as ``python <oracle>.py {compiler} {root} {tmp}``.
A leg this host cannot execute is printed NOT-CHECKED, never counted as a
pass; a measured deviation from SPEC-82 is printed FINDING. Any
"readelf: Error" output is a failure, even when readelf exits 0.
"""
import os
import re
import shutil
import struct
import subprocess
import sys


def linux_cmd(cmd, cwd, env_extra=None):
    """The command that runs a Linux tool or program: itself on Linux, through WSL on Windows (where `gcc` and
    `readelf` of the host would produce and expect PE files). Drive paths become /mnt/<drive>/..."""
    if os.name != "nt":
        return cmd

    def conv(a):
        if re.search(r"[A-Za-z]:[\\/]", a):
            a = re.sub(r"([A-Za-z]):[\\/]", lambda m: "/mnt/%s/" % m.group(1).lower(), a).replace("\\", "/")
        return a
    distro = os.environ.get("AXIOM_WSL_DISTRO")
    return (["wsl.exe"] + (["-d", distro] if distro else []) + ["--cd", cwd, "-e", "env"]
            + ["%s=%s" % (k, conv(v)) for k, v in (env_extra or {}).items()] + [conv(a) for a in cmd])


def linux_tool(name):
    """True when the Linux side of this host has the tool."""
    if os.name != "nt":
        return shutil.which(name) is not None
    return subprocess.run(linux_cmd(["sh", "-c", "command -v " + name], os.getcwd()),
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def libc_dir_args(tmp):
    """`-L` for the libc of the Linux side: a cross build has no system library directories to search."""
    if os.name != "nt":
        return []
    d = os.path.join(tmp, "syslib")
    if not os.path.isfile(os.path.join(d, "libc.so")):
        os.makedirs(d, exist_ok=True)
        subprocess.run(linux_cmd(["cp", "-L", "/lib/x86_64-linux-gnu/libc.so.6", os.path.join(d, "libc.so")], tmp), check=True)
    return ["-L", d]


class Suite:
    def __init__(self, argv, name):
        if len(argv) != 4:
            sys.stderr.write("usage: %s.py <compiler> <root> <tmp>\n" % name)
            sys.exit(2)
        self.name = name
        self.compiler = os.path.abspath(argv[1])
        self.root = os.path.abspath(argv[2])
        self.tmp = os.path.join(os.path.abspath(argv[3]), "e16_2_" + name)
        os.makedirs(self.tmp, exist_ok=True)
        self.cases = 0
        self.builds = 0
        self.runs = 0
        self.not_checked = []

    def die(self, message):
        print("E16-2 %s FAIL %s" % (self.name, message))
        sys.exit(1)

    def check(self, cond, message):
        self.cases += 1
        if not cond:
            self.die(message)

    def skip_leg(self, what):
        self.not_checked.append(what)
        print("E16-2 %s NOT-CHECKED %s" % (self.name, what))

    def finding(self, what):
        self.not_checked.append("FINDING " + what)
        print("E16-2 %s FINDING %s" % (self.name, what))

    def done(self, extra=""):
        print("E16-2 %s PASS %d cases %d builds %d runs%s"
              % (self.name, self.cases, self.builds, self.runs, extra))

    def run(self, cmd, env_extra=None, timeout=300):
        env = None
        if cmd[0] != self.compiler:
            cmd = linux_cmd(cmd, self.tmp, env_extra)
            env = dict(os.environ, **(env_extra or {}))
        return subprocess.run(cmd, cwd=self.tmp, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=timeout)

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def build(self, src_name, src_text, out_name, args):
        src = self.write(src_name, src_text)
        out = os.path.join(self.tmp, out_name)
        cmd = [self.compiler, "build", "--target", "x86_64-linux",
               "--std-root", os.path.join(self.root, "std")] + args + libc_dir_args(self.tmp) + ["-o", out, src]
        r = self.run(cmd)
        self.builds += 1
        if r.returncode != 0:
            self.die("build %s rc=%d\n%s%s" % (out_name, r.returncode,
                     r.stdout.decode("utf-8", "replace")[-1500:],
                     r.stderr.decode("utf-8", "replace")[-1500:]))
        return out

    def run_prog(self, path, env_extra=None):
        r = self.run([path], env_extra=dict({"LD_LIBRARY_PATH": self.tmp}, **(env_extra or {})))
        self.runs += 1
        return r

    def readelf(self, path, args):
        r = self.run(["readelf"] + args + [path])
        text = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
        self.check(r.returncode == 0 and "readelf: Error" not in text
                   and "readelf: Warning" not in text,
                   "readelf %s %s:\n%s" % (args, path, text[:2000]))
        return text


def parse_elf(path):
    """Minimal ELF64 little-endian parser: header, phdrs, dynamic tags."""
    with open(path, "rb") as f:
        data = f.read()
    assert data[:4] == b"\x7fELF" and data[4] == 2 and data[5] == 1
    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    e_entry, e_phoff = struct.unpack_from("<QQ", data, 24)
    e_phentsize, e_phnum = struct.unpack_from("<HH", data, 54)
    phdrs = []
    for i in range(e_phnum):
        p_type, p_flags, p_offset, p_vaddr, _p, p_filesz, p_memsz, p_align = \
            struct.unpack_from("<IIQQQQQQ", data, e_phoff + i * e_phentsize)
        phdrs.append(dict(type=p_type, flags=p_flags, offset=p_offset,
                          vaddr=p_vaddr, filesz=p_filesz, memsz=p_memsz,
                          align=p_align))
    dynamic = {}
    needed_offsets = []
    for ph in phdrs:
        if ph["type"] == 2:  # PT_DYNAMIC
            for j in range(ph["filesz"] // 16):
                tag, val = struct.unpack_from("<qQ", data, ph["offset"] + j * 16)
                if tag == 0:
                    break
                if tag == 1:
                    needed_offsets.append(val)
                else:
                    dynamic.setdefault(tag, []).append(val)
    return dict(data=data, e_type=e_type, e_machine=e_machine,
                e_entry=e_entry, phdrs=phdrs, dynamic=dynamic,
                needed_offsets=needed_offsets)


PT_INTERP, PT_DYNAMIC, PT_GNU_RELRO, PT_GNU_STACK = 3, 2, 0x6474E552, 0x6474E551
DT_NEEDED, DT_SONAME, DT_FLAGS, DT_FLAGS_1, DT_BIND_NOW, DT_TEXTREL = 1, 14, 30, 0x6FFFFFFB, 24, 22
DF_BIND_NOW, DF_1_NOW, DF_1_PIE = 0x8, 0x1, 0x08000000

GREET = """
fn greet_hidden_helper(a: i64) -> i64 {
    a + 1i64
}

@export
extern "C" fn greet_add(a: i64, b: i64) -> i64 {
    greet_hidden_helper(a) + b - 1i64
}

@export
extern "C" fn greet_mul(a: i64, b: i64) -> i64 {
    a * b
}
"""

MAIN = """
@link("c")
extern "C" {
    fn puts(s: *const u8) -> i32;
    fn greet_add(a: i64, b: i64) -> i64;
    fn greet_mul(a: i64, b: i64) -> i64;
}

@intrinsic fn address_of<T>(val: T) -> *const T { 0 as *const T }

pub fn main() -> i32 {
    let msg: Str = { "from-puts" };
    unsafe { let _ = puts(*(address_of(msg) as *const *const u8)); }
    print("from-print");
    let v: i64 = unsafe { greet_add(40i64, 2i64) };
    if v != 42i64 {
        return 1i32;
    }
    let w: i64 = unsafe { greet_mul(6i64, 7i64) };
    if w != 42i64 {
        return 2i32;
    }
    0i32
}
"""
