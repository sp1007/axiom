#!/usr/bin/env python3
"""T651e: driver of the host service programs.

Usage (exec manifest): host_services.py <compiler> <root> <tmp> windows|linux

windows: services.ax.in natively at -O0 and -O1; oracle.ax.in with the MIR interpreter only.
linux:   services.ax.in as COFF objects with the `std.sys.linux` providers, then this file again with `--linux-side`
         in WSL (or here on Linux), which links them as tests/run/linux_sys does and runs them.

Every process that is started is the test program itself; every file is made in a directory of the test.
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LINUX_SYS = os.path.join(HERE, "..", "..", "run", "linux_sys")
ARGS = ["a b", "Ti\u1ebfng Vi\u1ec7t", "", "x=y z"]

LINUX_USES = """use std.sys.linux.io.__ax_host_open
use std.sys.linux.io.__ax_host_write
use std.sys.linux.io.__ax_host_close
use std.sys.linux.fs.__ax_host_mkdir
use std.sys.linux.fs.__ax_host_link_metadata
use std.sys.linux.fs.__ax_host_set_executable
use std.sys.linux.heap.__ax_host_heap_alloc
use std.sys.linux.heap.__ax_host_heap_free
use std.sys.linux.process.__ax_host_args_count
use std.sys.linux.process.__ax_host_arg
use std.sys.linux.process.__ax_host_env_get
use std.sys.linux.process.__ax_host_exit
use std.sys.linux.self_process.__ax_host_process_memory
use std.sys.linux.self_process.__ax_host_process_run_self
use std.sys.linux.syscall.syscall4
"""

# A started copy must have the default action for SIGPIPE although its parent ignores it (`std.sys.linux.io` does at
# the first write): rt_sigaction(SIGPIPE, null, &old), before the copy's own first write.
LINUX_CHILD_EXTRA = """    let mut old: [4]u64 = [77u64; 4];
    syscall4(13i64, 13i64, 0i64, address_of_mut(old[0]) as usize as i64, 8i64);
    say_flag("sigpipe default", old[0] == 0u64);
"""


def die(message):
    print("HOST-SERVICES FAIL " + message)
    sys.exit(1)


def compile_program(compiler, args, cwd):
    r = subprocess.run([compiler] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    if r.returncode != 0:
        die("compile %s: exit %s\n%s" % (args, r.returncode, r.stdout.decode("utf-8", "replace")))


def template(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


def write_source(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def expected_output(system):
    """The lines that the parent and its copies print."""
    linux = system == "linux"
    lines = ["os_kind %d" % (1 if linux else 0)]
    crash = "code 139 signal 11" if linux else "code %d signal 0" % 0xC0000005
    cases = [("0|\u0111\u01b0\u1eddng \u0111i, c\u00f3 d\u1ea5u c\u00e1ch", "code 0 signal 0"),
             ("3|x=y", "code 3 signal 0"), ("101|", "code 101 signal 0"), ("crash|", crash), ("big|", None)]
    for value, ending in cases:
        if linux:
            lines.append("sigpipe default ok")
        lines.append("child " + value)
        lines += ["arg [%s]" % a for a in ARGS]
        if ending:
            lines += ["started 0", ending]
    lines += ["big 0", "child peak ok", "empty name -4", "name with = -4", "own variable ok", "memory 0",
              "counters ok", "resident grows ok", "committed grows ok", "peak stays ok", "set_executable 0",
              "set_executable absent %s" % ("-1" if linux else "0"), "describe 0", "kind 1 length 9",
              "describe 0", "kind 2 length 3", "describe -1", "end"]
    return lines


def run_services(exe, work, system):
    env = dict(os.environ)
    env["AX_T651E"] = "parent"
    r = subprocess.run([exe] + ARGS, cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    got = r.stdout.decode("utf-8", "replace").split("\n")[:-1]
    want = expected_output(system)
    if r.returncode != 0 or got != want:
        first = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
        die("%s: exit %s, stderr %r; line %d: got %r, expected %r\n%s" %
            (exe, r.returncode, r.stderr[-600:], first, got[first:first + 3], want[first:first + 3], "\n".join(got)))


def windows(compiler, root, tmp):
    std = ["--std-root", os.path.join(root, "std")]
    source = os.path.join(tmp, "services.ax")
    write_source(source, template("services.ax.in").replace("//CHILD_EXTRA//\n", ""))
    for opt in ("-O0", "-O1"):
        work = os.path.join(tmp, "run" + opt)
        os.mkdir(work)
        exe = os.path.join(tmp, "services%s.exe" % opt)
        compile_program(compiler, ["build", source, opt, "-o", exe] + std, tmp)
        run_services(exe, work, "windows")

    oracle = os.path.join(tmp, "oracle.ax")
    write_source(oracle, template("oracle.ax.in"))
    # The interpreter: the host's system kind, no process services. This program is never built natively: it would
    # start itself without end.
    r = subprocess.run([compiler, "run", "--interp", oracle] + std, cwd=tmp, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=300)
    got = r.stdout.decode("utf-8", "replace").split()
    if r.returncode != 0 or got != ["0", "-9", "-9", "0", "0", "2"]:
        die("oracle: exit %s, output %r" % (r.returncode, r.stdout.decode("utf-8", "replace")))


def wsl_path(path):
    r = subprocess.run(["wsl.exe", "--exec", "wslpath", "-a", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        die("WSL cannot run programs here: " +
            (r.stdout + r.stderr).replace(b"\x00", b"").decode("utf-8", "replace").strip())
    return r.stdout.decode("utf-8").rstrip("\n")


def linux(compiler, root, tmp):
    source = os.path.join(tmp, "services_linux.ax")
    program = template("services.ax.in").replace("//CHILD_EXTRA//\n", LINUX_CHILD_EXTRA)
    write_source(source, LINUX_USES + program)
    objects = []
    for opt in ("-O0", "-O1"):
        obj = os.path.join(tmp, "services%s.obj" % opt)
        compile_program(compiler, ["build", source, "--emit=obj", opt, "-o", obj,
                                   "--std-root", os.path.join(root, "std")], tmp)
        objects.append(obj)
    if sys.platform == "win32":
        command = ["wsl.exe", "--exec", "python3", wsl_path(os.path.abspath(__file__)), "--linux-side"]
        command += [wsl_path(o) for o in objects]
    else:
        command = [sys.executable, os.path.abspath(__file__), "--linux-side"] + objects
    r = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    sys.stdout.write(r.stdout.replace(b"\x00", b"").decode("utf-8", "replace"))
    sys.exit(r.returncode)


def linux_side(objects):
    """In Linux: link each object with tests/run/linux_sys/start.s and run it."""
    sys.path.insert(0, os.path.abspath(LINUX_SYS))
    import linux_side as recipe
    for obj in objects:
        work = tempfile.mkdtemp(prefix="axiom_t651e_")
        try:
            local = os.path.join(work, "input.obj")
            shutil.copyfile(obj, local)
            exe = recipe.build(os.path.abspath(LINUX_SYS), work, local)
            run_services(exe, work, "linux")
            # The permission: only the marked file can be started.
            marked = os.path.join(work, "marked.sh")
            mode = stat.S_IMODE(os.stat(marked).st_mode)
            if mode != 0o755:
                die("mode of the marked file is %o" % mode)
            code = subprocess.run([marked], timeout=30).returncode
            if code != 7:
                die("the marked file ran with exit %s" % code)
            try:
                subprocess.run([os.path.join(work, "plain.sh")], timeout=30)
                die("the file without the permission could be started")
            except PermissionError:
                pass
        finally:
            shutil.rmtree(work)
    print("HOST-SERVICES linux-side PASS")


def main():
    # Failure texts hold Vietnamese: print them as UTF-8 also on a cp1252 console or pipe.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1] == "--linux-side":
        linux_side(sys.argv[2:])
        return
    compiler, root, tmp, system = sys.argv[1:5]
    if system == "windows":
        windows(compiler, root, tmp)
        print("HOST-SERVICES windows PASS")
    else:
        linux(compiler, root, tmp)


if __name__ == "__main__":
    main()
