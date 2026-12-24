#!/usr/bin/env python3
"""T651l: driver of fs_links.ax.in (`std.fs.remove_dir_all` and links).

Usage (exec manifest): fs_links.py <compiler> <root> <tmp> windows|linux

windows: runs the program with the MIR interpreter and natively at -O0 and -O1.
linux:   builds COFF objects at -O0 and -O1 against the `std.sys.linux` providers, then runs this file again with
         `--linux-side` in WSL (or here on Linux), which links them as tests/run/linux_sys does and runs them.

This test deletes directories. Every tree, link and link target is made inside a fresh directory of the test, `link()`
refuses a target outside it, and the cleanup never follows a link.
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LINUX_SYS = os.path.join(HERE, "..", "..", "run", "linux_sys")
WINDOWS = os.name == "nt"

# The order of the lines that the program prints after the `is_dir` line.
CASES = ["dirlink", "dirsym", "filelink", "dangling", "cycle", "rootlink", "rootslash", "rootfile", "rootdead",
         "stuck", "plain", "slash", "readonly", "missing", "isfile", "empty", "nulbyte"]

LINUX_USES = """use std.sys.linux.io.__ax_host_open
use std.sys.linux.io.__ax_host_read
use std.sys.linux.io.__ax_host_write
use std.sys.linux.io.__ax_host_close
use std.sys.linux.io.__ax_host_file_size
use std.sys.linux.fs.__ax_host_remove
use std.sys.linux.fs.__ax_host_mkdir
use std.sys.linux.fs.__ax_host_metadata
use std.sys.linux.fs.__ax_host_dir_open
use std.sys.linux.fs.__ax_host_dir_next
use std.sys.linux.fs.__ax_host_dir_close
use std.sys.linux.heap.__ax_host_heap_alloc
use std.sys.linux.heap.__ax_host_heap_realloc
use std.sys.linux.heap.__ax_host_heap_free
"""


def die(message):
    print("FS-LINKS FAIL " + message)
    sys.exit(1)


def is_link(path):
    st = os.lstat(path)
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def remove_tree(path):
    """Delete `path` without ever following a link."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return
    if is_link(path):
        if getattr(st, "st_file_attributes", 0) & 0x10:
            os.rmdir(path)
        else:
            os.unlink(path)
    elif stat.S_ISDIR(st.st_mode):
        os.chmod(path, 0o700)
        for name in os.listdir(path):
            remove_tree(os.path.join(path, name))
        os.rmdir(path)
    else:
        os.chmod(path, 0o600)
        os.unlink(path)


class Sandbox:
    """One fresh directory `top` with a sub-directory per case."""

    def __init__(self, top):
        self.top = os.path.realpath(top)
        self.skipped = {}
        self.handles = []

    def path(self, rel):
        return os.path.join(self.top, *rel.split("/"))

    def file(self, rel, data=None):
        p = self.path(rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(rel.encode("utf-8") if data is None else data)

    def dir(self, rel):
        os.makedirs(self.path(rel), exist_ok=True)

    def outside(self, case):
        """A directory with files that no call may touch."""
        self.file(case + "/outside/a.txt")
        self.file(case + "/outside/sub/b.txt")
        self.dir(case + "/outside/empty")

    def link(self, target, at, kind):
        """`kind`: "dir" (junction on Windows), "dirsym" or "file". False if this machine cannot make it."""
        t = self.path(target)
        if os.path.commonpath([self.top, os.path.realpath(t)]) != self.top:
            die("test error: a link would lead outside the sandbox: " + t)
        a = self.path(at)
        os.makedirs(os.path.dirname(a), exist_ok=True)
        if not WINDOWS:
            os.symlink(t, a)
        elif kind == "dir":
            import _winapi
            _winapi.CreateJunction(t, a)
        else:
            try:
                os.symlink(t, a, target_is_directory=(kind == "dirsym"))
            except OSError as e:
                self.skipped[at.split("/")[0]] = "symbolic links are not permitted here (%s)" % e.winerror
                return False
        return True

    def build(self):
        self.outside("follow")
        self.link("follow/outside", "follow/link", "dir")

        self.outside("dirlink")
        self.file("dirlink/tree/f.txt")
        self.link("dirlink/outside", "dirlink/tree/link", "dir")
        self.link("dirlink/outside", "dirlink/tree/deep/er/link", "dir")

        self.outside("dirsym")
        self.file("dirsym/tree/f.txt")
        self.link("dirsym/outside", "dirsym/tree/link", "dirsym")

        self.outside("filelink")
        self.file("filelink/tree/f.txt")
        self.link("filelink/outside/a.txt", "filelink/tree/link", "file")

        self.outside("dangling")
        self.dir("dangling/gone")
        self.link("dangling/gone", "dangling/tree/dirdead", "dir")
        os.rmdir(self.path("dangling/gone"))
        if not WINDOWS:
            self.link("dangling/nothing", "dangling/tree/filedead", "file")

        # Links to the parent of the tree and to the tree itself.
        self.outside("cycle")
        self.file("cycle/tree/f.txt")
        self.link("cycle", "cycle/tree/up", "dir")
        self.link("cycle/tree", "cycle/tree/self", "dir")

        for case in ("rootlink", "rootslash"):
            self.outside(case)
            self.link(case + "/outside", case + "/link", "dir")

        self.outside("rootfile")
        self.link("rootfile/outside/a.txt", "rootfile/link", "file")

        self.outside("rootdead")
        self.dir("rootdead/gone")
        self.link("rootdead/gone", "rootdead/link", "dir")
        os.rmdir(self.path("rootdead/gone"))

        # A link that cannot be removed.
        self.outside("stuck")
        if WINDOWS:
            self.link("stuck/outside", "stuck/tree/held", "dir")
        else:
            self.link("stuck/outside", "stuck/tree/locked/link", "dir")
            os.chmod(self.path("stuck/tree/locked"), 0o500)

        for case in ("plain", "slash"):
            self.file(case + "/tree/a.txt")
            self.file(case + "/tree/sub/deeper/b.txt")
            self.file(case + "/tree/Ti\u1ebfng Vi\u1ec7t/c.txt")
            self.dir(case + "/tree/empty/nested")
        if not WINDOWS:
            self.file("plain/tree/back\\slash")

        if WINDOWS:
            self.file("readonly/tree/ro.txt")
            os.chmod(self.path("readonly/tree/ro.txt"), stat.S_IREAD)
        else:
            self.file("readonly/tree/ro/f.txt")
            os.chmod(self.path("readonly/tree/ro"), 0o500)

        self.file("isfile/tree")
        self.dir("nulbyte/tree")

    def hold(self, rel):
        """Open the junction itself without FILE_SHARE_DELETE: RemoveDirectoryW then fails."""
        import ctypes
        create = ctypes.windll.kernel32.CreateFileW
        create.restype = ctypes.c_void_p
        # FILE_LIST_DIRECTORY, share read|write, OPEN_EXISTING, BACKUP_SEMANTICS|OPEN_REPARSE_POINT
        h = create(self.path(rel), 1, 3, None, 3, 0x02200000, None)
        if h is None or h == ctypes.c_void_p(-1).value:
            die("test error: cannot hold " + rel)
        self.handles.append(h)

    def release(self):
        if self.handles:
            import ctypes
            for h in self.handles:
                ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h))
            self.handles = []

    def contents(self, rel):
        """Every file and directory below `rel` with its content; links are not followed."""
        found = {}
        base = self.path(rel)
        if not os.path.isdir(base):
            return found
        for root, dirs, files in os.walk(base):
            for name in dirs:
                found[os.path.relpath(os.path.join(root, name), base)] = None
            for name in files:
                with open(os.path.join(root, name), "rb") as f:
                    found[os.path.relpath(os.path.join(root, name), base)] = f.read()
        return found


def expected_codes(box):
    codes = {case: 0 for case in CASES}
    codes.update(missing=-1, empty=-4, nulbyte=-4, isfile=-4 if not WINDOWS else -9,
                 stuck=-9 if WINDOWS else -2, readonly=-9 if WINDOWS else -2)
    for case in box.skipped:
        if case == "rootfile":
            codes[case] = -1
        else:
            codes[case] = 0
    return codes


def check(label, command, tmp):
    """Build a fresh sandbox, run `command` in it and check every case. Returns the list of failures."""
    top = tempfile.mkdtemp(prefix="fs_links_", dir=tmp)
    box = Sandbox(top)
    failures = []
    try:
        box.build()
        cases = ["follow"] + CASES
        outside = {c: box.contents(c + "/outside") for c in cases}
        if WINDOWS:
            box.hold("stuck/tree/held")
        r = subprocess.run(command, cwd=box.top, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
        box.release()
        lines = r.stdout.decode("utf-8", "replace").split()
        if r.returncode != 0 or len(lines) != 1 + len(CASES):
            failures.append("exit %s, output %r, stderr %r" % (r.returncode, lines, r.stderr[-800:]))
            lines = lines + ["?"] * (1 + len(CASES))
        if lines[0] != "1":
            failures.append("is_dir does not follow a link to a directory")
        expected = expected_codes(box)
        for i, case in enumerate(CASES):
            if lines[1 + i] != str(expected[case]):
                failures.append("%s: result %s, expected %d" % (case, lines[1 + i], expected[case]))
        for c in cases:
            now = box.contents(c + "/outside")
            if now != outside[c]:
                lost = sorted(k for k in outside[c] if k not in now)
                failures.append("%s: the outside files changed, lost %r" % (c, lost))
        # The keep file beside the cycle tree is in cycle/outside; the case directory itself must remain.
        if not os.path.isdir(box.path("cycle")):
            failures.append("cycle: the parent of the tree is gone")
        for case, rel in [("dirlink", "tree"), ("dirsym", "tree"), ("filelink", "tree"), ("dangling", "tree"),
                          ("cycle", "tree"), ("rootlink", "link"), ("rootslash", "link"), ("rootfile", "link"),
                          ("rootdead", "link"), ("plain", "tree"), ("slash", "tree")]:
            if os.path.lexists(box.path(case + "/" + rel)):
                failures.append("%s: %s is still there" % (case, rel))
        held = "stuck/tree/held" if WINDOWS else "stuck/tree/locked/link"
        if not os.path.lexists(box.path(held)) or not is_link(box.path(held)):
            failures.append("stuck: the link that cannot be removed is gone")
        if not os.path.lexists(box.path("isfile/tree")):
            failures.append("isfile: a file given as the directory was removed")
        if not os.path.isdir(box.path("nulbyte/tree")):
            failures.append("nulbyte: the directory named before the NUL byte was removed")
    finally:
        box.release()
        remove_tree(box.top)
    for case, reason in sorted(box.skipped.items()):
        print("FS-LINKS %s SKIP case %s: %s" % (label, case, reason))
    return ["%s: %s" % (label, f) for f in failures]


def compile_program(compiler, args, cwd):
    r = subprocess.run([compiler] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    if r.returncode != 0:
        die("compile: exit %s\n%s" % (r.returncode, r.stdout.decode("utf-8", "replace")))


def source_text():
    with open(os.path.join(HERE, "fs_links.ax.in"), encoding="utf-8") as f:
        return f.read()


def windows(compiler, root, tmp):
    source = os.path.join(tmp, "fs_links.ax")
    with open(source, "w", encoding="utf-8", newline="\n") as f:
        f.write(source_text())
    std = ["--std-root", os.path.join(root, "std")]
    failures = check("interp", [compiler, "run", "--interp", source] + std, tmp)
    for opt in ("-O0", "-O1"):
        exe = os.path.join(tmp, "fs_links%s.exe" % opt)
        compile_program(compiler, ["build", source, opt, "-o", exe] + std, tmp)
        failures += check("native" + opt, [exe], tmp)
        failures += check_provider(compiler, std, opt, tmp)
    return failures


def check_provider(compiler, std, opt, tmp):
    """fs_provider.ax.in brings its own providers (no file system is touched): `remove_dir_all` must remove nothing when
    the provider cannot describe an entry itself, does not call a listable path a directory, or answers nothing. Native only: the
    interpreter never calls a program's providers."""
    source = os.path.join(tmp, "fs_provider.ax")
    shutil.copyfile(os.path.join(HERE, "fs_provider.ax.in"), source)
    exe = os.path.join(tmp, "fs_provider%s.exe" % opt)
    compile_program(compiler, ["build", source, opt, "-o", exe] + std, tmp)
    r = subprocess.run([exe], cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    lines = r.stdout.decode("utf-8", "replace").split()
    # result, removals: the control (a directory with one entry), not available, not a directory, no answer
    expected = ["0", "2", "-9", "0", "-9", "0", "-9", "0"]
    if r.returncode != 0 or lines != expected:
        return ["provider%s: exit %s, output %r, expected %r" % (opt, r.returncode, lines, expected)]
    return []


def wsl_path(path):
    r = subprocess.run(["wsl.exe", "--exec", "wslpath", "-a", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        die("WSL cannot run programs here: " +
            (r.stdout + r.stderr).replace(b"\x00", b"").decode("utf-8", "replace").strip())
    return r.stdout.decode("utf-8").rstrip("\n")


def linux(compiler, root, tmp):
    source = os.path.join(tmp, "fs_links_linux.ax")
    with open(source, "w", encoding="utf-8", newline="\n") as f:
        f.write(LINUX_USES + source_text())
    objects = []
    for opt in ("-O0", "-O1"):
        obj = os.path.join(tmp, "fs_links%s.obj" % opt)
        compile_program(compiler, ["build", source, "--emit=obj", opt, "--std-root", os.path.join(root, "std"),
                                   "-o", obj], tmp)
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
    """Runs under Linux: link each object and check it, all inside a `mktemp -d` directory."""
    sys.path.insert(0, LINUX_SYS)
    sys.dont_write_bytecode = True
    import linux_side as recipe

    if os.geteuid() == 0:
        die("run as a normal user (PermissionDenied cannot be produced as root)")
    failures = []
    for n, obj in enumerate(objects):
        work = tempfile.mkdtemp(prefix="axiom_t651l_")
        try:
            local = os.path.join(work, "input.obj")
            shutil.copyfile(obj, local)
            exe = recipe.build(LINUX_SYS, work, local)
            failures += check("linux-O%d" % n, [exe], work)
        finally:
            remove_tree(work)
    return failures


def main():
    if sys.argv[1] == "--linux-side":
        failures = linux_side(sys.argv[2:])
        name = "linux-side"
    else:
        compiler, root, tmp, name = sys.argv[1:5]
        if name == "linux":
            linux(compiler, root, tmp)
        failures = windows(compiler, root, tmp)
    if failures:
        die("\n" + "\n".join(failures))
    print("FS-LINKS %s PASS" % name)


if __name__ == "__main__":
    main()
