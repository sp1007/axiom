#!/usr/bin/env python3
"""T651 QA: adversarial checks of std.sys.linux (heap model and memory limit, registers, error table, EINTR, files).

Usage (exec manifest): qa_linux.py <compiler> <root> <tmp>           compiles, then starts itself in Linux (WSL on Windows)
                       qa_linux.py --linux <src_dir> <object>...     links with start.s + qa_start.s, runs, checks
"""

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True

from linux_sys import die, wsl_path  # noqa: E402
import linux_side  # noqa: E402

PROGRAMS = ("qa_heap", "qa_calls")
EXIT = 253  # main returns -3


def on_test_machine(compiler, root, tmp):
    objects = []
    for program in PROGRAMS:
        source = os.path.join(tmp, program + ".ax")
        shutil.copyfile(os.path.join(HERE, program + ".ax.in"), source)
        for opt in ("-O0", "-O1"):
            obj = os.path.join(tmp, program + opt + ".obj")
            r = subprocess.run([compiler, "build", source, "--emit=obj", opt, "--std-root", os.path.join(root, "std"),
                                "-o", obj], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=tmp, timeout=300)
            if r.returncode != 0 or not os.path.exists(obj):
                die("compile %s %s: exit %s\n%s" % (program, opt, r.returncode, r.stdout.decode("utf-8", "replace")))
            objects.append(obj)
    me = os.path.abspath(__file__)
    if sys.platform == "win32":
        command = ["wsl.exe", "--exec", "python3", wsl_path(me), "--linux", wsl_path(HERE)] + [wsl_path(o) for o in objects]
    else:
        command = [sys.executable, me, "--linux", HERE] + objects
    r = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    sys.stdout.write(r.stdout.replace(b"\x00", b"").decode("utf-8", "replace"))
    sys.exit(r.returncode)


def expect(r, code, out, what):
    if r.returncode != code or (out is not None and r.stdout != out):
        die("%s: exit %s, stdout %r, stderr %r" % (what, r.returncode, r.stdout[-300:], (r.stderr or b"")[-300:]))


def check_heap(exe, work):
    import resource
    expect(linux_side.run(exe, ["model"], work, timeout=400), 0, b"QA heap model ok\n", "heap model")
    limit = 112 << 20  # 64 MiB of it is the stack that start.s maps
    r = linux_side.run(exe, ["limit"], work, timeout=400,
                       preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_AS, (limit, limit)))
    expect(r, 0, b"QA heap limit ok\n", "heap at the memory limit")


def host_error(errno):
    return {2: -1, 1: -2, 13: -2, 30: -2, 17: -3, 9: -4, 20: -4, 21: -4, 22: -4, 36: -4, 110: -5}.get(errno, -9)


def check_interrupted(exe, d):
    os.mkfifo(os.path.join(d, "fifo"))

    def feed():
        time.sleep(0.3)
        fd = os.open(os.path.join(d, "fifo"), os.O_WRONLY)
        time.sleep(0.3)
        os.write(fd, b"hello")
        os.close(fd)

    p = subprocess.Popen([exe, "interrupted"], cwd=d, stdout=subprocess.PIPE)
    t = threading.Thread(target=feed, daemon=True)
    t.start()
    time.sleep(1.2)  # the 64 KiB pipe is full by then
    out = p.communicate(timeout=60)[0]
    if p.returncode != EXIT or out != bytes(i % 253 for i in range(409600)):
        die("interrupted calls: exit %s, %d bytes, %r" % (p.returncode, len(out), out[-80:]))


def check_calls(exe, work):
    d = os.path.join(work, "Đường dẫn")
    os.mkdir(d)
    os.umask(0o027)
    expect(linux_side.run(exe, ["registers"], d), EXIT, b"", "registers")
    table = "".join("%d\n" % host_error(e) for e in range(1, 4096)).encode()
    expect(linux_side.run(exe, ["errors"], d), EXIT, table, "error table")
    check_interrupted(exe, d)

    with open(os.path.join(d, "huge"), "wb") as f:
        f.truncate((5 << 30) + 3)
    os.symlink("nowhere", os.path.join(d, "broken"))
    os.symlink("loop", os.path.join(d, "loop"))
    os.mkdir(os.path.join(d, "closed"), 0)
    os.mkdir(os.path.join(d, "order"))
    for name in ("b", "a", "B", "_", "C", "a.b", "A-", "é", ".hidden", "10", "9"):
        with open(os.path.join(d, "order", name), "wb"):
            pass
    r = linux_side.run(exe, ["files"], d)
    expect(r, EXIT, ".hidden\n10\n9\na\nA-\na.b\nB\nb\nC\n_\né\n".encode(), "files")
    with open(os.path.join(d, "log"), "rb") as f:
        if f.read() != b"one two three":
            die("files: the appended text differs")
    modes = [os.stat(os.path.join(d, n)).st_mode & 0o777 for n in ("log", "Thư mục")]
    if modes != [0o640, 0o750]:
        die("files: modes %r do not follow the umask" % modes)


def in_linux(src_dir, objects):
    for obj in objects:
        work = tempfile.mkdtemp(prefix="axiom_t651qa_")
        try:
            sources = os.path.join(work, "src")
            os.mkdir(sources)
            calls = "qa_calls" in os.path.basename(obj)
            with open(os.path.join(sources, "start.s"), "wb") as out:
                for name in ("start.s", "qa_start.s") if calls else ("start.s",):
                    with open(os.path.join(src_dir, name), "rb") as f:
                        out.write(f.read())
            local = os.path.join(work, "input.obj")
            shutil.copyfile(obj, local)
            exe = linux_side.build(sources, work, local)
            began = time.monotonic()
            (check_calls if calls else check_heap)(exe, work)
            print("%s ok, %d s" % (os.path.basename(obj), time.monotonic() - began), flush=True)
        finally:
            for root, dirs, _ in os.walk(work):
                for name in dirs:
                    os.chmod(os.path.join(root, name), 0o700)
            shutil.rmtree(work)
    print("LINUX-SYS QA PASS %d programs" % len(objects))


if __name__ == "__main__":
    if sys.argv[1] == "--linux":
        in_linux(sys.argv[2], sys.argv[3:])
    else:
        on_test_machine(*sys.argv[1:4])
