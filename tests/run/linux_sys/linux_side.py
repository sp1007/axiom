#!/usr/bin/env python3
"""The Linux half of tests/run/linux_sys (T651): runs under Linux (in WSL when the tests run on Windows).

Usage: linux_side.py <src_dir> <program> <object>...

For each object (a COFF object written by `axiomc build --emit=obj`, one per optimization level) it applies the
ADR-0068 recipe (objcopy to ELF, correct the R_X86_64_PC32 addends objcopy loses, link with start.s), runs the program
and checks what it did. Everything it writes is in a temporary directory that it removes.
"""

import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time


def die(message):
    print("LINUX-SYS FAIL " + message)
    sys.exit(1)


def tool(command):
    r = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        die("%s failed: %s" % (command[0], r.stdout.decode("utf-8", "replace")))
    return r.stdout.decode("utf-8", "replace")


def fix_pc32_addends(path):
    """PE's REL32 is relative to the end of the field, ELF's PC32 to its start: subtract 4 from every addend."""
    with open(path, "rb") as f:
        image = bytearray(f.read())
    shoff = struct.unpack_from("<Q", image, 0x28)[0]
    shentsize, shnum = struct.unpack_from("<HH", image, 0x3A)
    if shnum == 0 and shoff:
        shnum = struct.unpack_from("<Q", image, shoff + 32)[0]
    fixed = 0
    for i in range(shnum):
        base = shoff + i * shentsize
        sh_type = struct.unpack_from("<I", image, base + 4)[0]
        offset, size = struct.unpack_from("<QQ", image, base + 24)
        if sh_type != 4:  # SHT_RELA
            continue
        for at in range(offset, offset + size, 24):
            info, addend = struct.unpack_from("<Qq", image, at + 8)
            if info & 0xFFFFFFFF == 2:  # R_X86_64_PC32
                struct.pack_into("<q", image, at + 16, addend - 4)
                fixed += 1
    if fixed == 0:
        die("no PC32 relocation in %s: the recipe does not apply" % path)
    with open(path, "wb") as f:
        f.write(image)


def build(src_dir, work, obj):
    elf = os.path.join(work, "program.o")
    start = os.path.join(work, "start.o")
    exe = os.path.join(work, "program")
    tool(["objcopy", "-I", "pe-x86-64", "-O", "elf64-x86-64", obj, elf])
    fix_pc32_addends(elf)
    symbols = [line.split() for line in tool(["nm", elf]).splitlines()]
    slots = [s[-1] for s in symbols if len(s) >= 2 and s[-1].endswith("__ax_linux_stack0") and s[-2] != "U"]
    if len(slots) > 1:
        die("more than one __ax_linux_stack0 definition: %r" % slots)
    with open(os.path.join(src_dir, "start.s"), encoding="utf-8") as f:
        source = f.read()
    # As AXS-ELFS-033: the stack pointer is stored only when the image has the variable (a program that reads no
    # argument or environment does not).
    if slots:
        source = source.replace("STACK0", slots[0])
    else:
        source = "".join(line for line in source.splitlines(True) if "STACK0" not in line)
    with open(os.path.join(work, "start.s"), "w", encoding="utf-8", newline="\n") as f:
        f.write(source)
    tool(["as", "--64", "-o", start, os.path.join(work, "start.s")])
    # A COFF object may carry a section ld does not know; the link must still have no undefined symbol.
    tool(["ld", "-static", "-o", exe, start, elf])
    os.chmod(exe, 0o755)
    return exe


def run(exe, args, cwd, **kw):
    kw.setdefault("stdout", subprocess.PIPE)
    kw.setdefault("stderr", subprocess.PIPE)
    kw.setdefault("timeout", 120)
    return subprocess.run([exe] + args, cwd=cwd, **kw)


def checks_count(out, name, r):
    """The `LINUX-SYS <name> checks N` line; anything else is a failure."""
    prefix = ("LINUX-SYS %s checks " % name).encode()
    for line in out.split(b"\n"):
        if line.startswith(prefix):
            return int(line[len(prefix):])
    die("%s: exit %s, stdout %r, stderr %r" % (name, r.returncode, out[-600:], r.stderr[-600:]))


def scenario_heap(exe, work):
    r = run(exe, [], work, timeout=300)
    n = checks_count(r.stdout, "heap", r)
    if r.returncode != 0:
        die("heap: exit %s" % r.returncode)
    return n


def listing_key(name):
    return (bytes(c - 32 if 97 <= c <= 122 else c for c in name), name)


def scenario_files(exe, work):
    if os.geteuid() == 0:
        die("files: run as a normal user (PermissionDenied cannot be produced as root)")
    d = os.path.join(work, "files")
    os.mkdir(d)
    with open(os.path.join(d, "ro.txt"), "wb"):
        pass
    os.chmod(os.path.join(d, "ro.txt"), 0)
    os.mkdir(os.path.join(d, "locked"))
    with open(os.path.join(d, "locked", "inside"), "wb"):
        pass
    os.chmod(os.path.join(d, "locked"), stat.S_IRUSR | stat.S_IXUSR)
    os.symlink("hello.txt", os.path.join(d, "link"))
    try:
        r = run(exe, [], d)
    finally:
        os.chmod(os.path.join(d, "locked"), 0o700)
    n = checks_count(r.stdout, "files", r)
    if r.returncode != 0:
        die("files: exit %s" % r.returncode)
    printed = r.stdout.split(b"\n")
    printed = printed[:-2]  # the count line and the final empty piece
    names = os.listdir(os.fsencode(os.path.join(d, "many")))
    if printed != sorted(names, key=listing_key):
        die("files: listing differs: %d printed, %d present" % (len(printed), len(names)))
    if b"Ti\xe1\xba\xbfng Vi\xe1\xbb\x87t" not in b"".join(printed) or max(map(len, printed)) != 255:
        die("files: the Vietnamese or the 255-byte name is missing")
    with open(os.path.join(d, "hello.txt"), "rb") as f:
        if f.read() != b"12345678":
            die("files: hello.txt content")
    return n + 3


def expected_pattern(n):
    return bytes((i * 7 + i // 4096) & 255 for i in range(n))


def scenario_process(exe, work):
    env = {"E_EMPTY": "", "E_VAL": "hello=world", "E_UNI": "đường", "E_VALUE": "x"}
    del env["E_VALUE"]
    args = ["check", "", "a b", "Tiếng Việt", "x" * 5000, "last"]
    before = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    r = run(exe, args, work, env=env)
    after = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    n = checks_count(r.stdout, "process", r)
    if r.returncode != 77:
        die("process: exit %s, expected 77" % r.returncode)
    lines = r.stdout.split(b"\n")
    if lines[0] != os.fsencode(os.path.realpath(exe)):
        die("process: exe_path %r, expected %r" % (lines[0], os.path.realpath(exe)))
    clock = int(lines[1].split()[1])
    if not before <= clock <= after:
        die("process: monotonic_ns %d is not between %d and %d" % (clock, before, after))

    # Short writes: a non-blocking pipe that the reader empties slowly.
    rfd, wfd = os.pipe()
    os.set_blocking(wfd, False)
    p = subprocess.Popen([exe, "pipe"], cwd=work, stdout=wfd, stderr=subprocess.PIPE)
    os.close(wfd)
    got = bytearray()
    while True:
        time.sleep(0.002)
        chunk = os.read(rfd, 65536)
        if not chunk:
            break
        got += chunk
    os.close(rfd)
    err = p.communicate(timeout=60)[1]
    if p.returncode != 0 or err != b"Y":
        die("pipe: exit %s, stderr %r (Y = short writes happened)" % (p.returncode, err))
    if bytes(got) != expected_pattern(4194304):
        die("pipe: %d bytes received, content differs" % len(got))

    data = expected_pattern(300000)
    r = run(exe, ["copy"], work, input=data)
    if r.returncode != 0 or r.stdout != data:
        die("copy: exit %s, %d bytes" % (r.returncode, len(r.stdout)))

    rfd, wfd = os.pipe()
    os.close(rfd)
    r = run(exe, ["broken"], work, stdout=wfd)
    os.close(wfd)
    if r.returncode != 9:
        die("broken pipe: exit %s, expected 9 (negative = killed by that signal)" % r.returncode)

    r = run(exe, ["exit"], work)
    if r.returncode != 300 % 256 or r.stdout != b"":
        die("exit: status %s, stdout %r" % (r.returncode, r.stdout))
    return n + 8


def main():
    src_dir, program = sys.argv[1], sys.argv[2]
    scenario = {"heap": scenario_heap, "files": scenario_files, "process": scenario_process}[program]
    counts = []
    for obj in sys.argv[3:]:
        work = tempfile.mkdtemp(prefix="axiom_t651_")
        try:
            local = os.path.join(work, "input.obj")
            shutil.copyfile(obj, local)
            exe = build(src_dir, work, local)
            counts.append(scenario(exe, work))
        finally:
            # Restore permissions so the tree can be removed even after a failure.
            for root, dirs, _ in os.walk(work):
                for name in dirs:
                    os.chmod(os.path.join(root, name), 0o700)
            shutil.rmtree(work)
    if len(set(counts)) != 1:
        die("%s: check counts differ between builds: %r" % (program, counts))
    print("LINUX-SYS %s PASS %d builds, %d checks each" % (program, len(counts), counts[0]))


if __name__ == "__main__":
    main()
