#!/usr/bin/env python3
"""T651l QA: more trees for `std.fs.remove_dir_all` (odd names, chains, separators, long paths, special files).

Usage: qa_paths.py <compiler> <root> <tmp> windows|linux
       qa_paths.py --exe <label> <tmp> <exe>            (check one built program)

Every case has its own directory `<top>/<case>` with `outside/` (never to be touched) and the tree. The program gets the
paths of one case in `paths.txt`. Safety: `top` is a fresh temporary directory, links are only made by `link()`, which
refuses targets outside `top`, and the cleanup (fs_links.remove_tree) never follows a link.
"""

import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fs_links as base  # noqa: E402

WINDOWS = os.name == "nt"
OK, NOT_FOUND, DENIED, INVALID, OTHER = "0", "-1", "-2", "-4", "-9"
ERROR = "any error"
SAFE = "any result"  # only the outside files are checked


class Case:
    def __init__(self, top, name):
        self.name = name
        self.top = top
        self.dir = os.path.join(top, name)
        self.undo = []
        os.mkdir(self.dir)
        self.file("outside/a.txt")
        self.file("outside/sub/b.txt")
        os.mkdir(self.path("outside/empty"))

    def path(self, rel):
        p = os.path.join(self.dir, *rel.split("/"))
        return "\\\\?\\" + p if WINDOWS else p

    def file(self, rel):
        p = self.path(rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(rel.encode("utf-8", "surrogatepass"))

    def mkdir(self, rel):
        os.makedirs(self.path(rel), exist_ok=True)

    def link(self, target, at):
        t = os.path.join(self.dir, *target.split("/"))
        if os.path.commonpath([self.top, os.path.realpath(t)]) != self.top:
            base.die("test error: a link would lead outside the sandbox: " + t)
        a = self.path(at)
        os.makedirs(os.path.dirname(a), exist_ok=True)
        if WINDOWS:
            import _winapi
            _winapi.CreateJunction(t, a)
        else:
            os.symlink(t, a)

    def snapshot(self):
        found = {}

        def walk(p, rel):
            for name in sorted(os.listdir(p)):
                q, r = os.path.join(p, name), rel + "/" + name
                if base.is_link(q):
                    found[r] = "link"
                elif os.path.isdir(q):
                    found[r] = "dir"
                    walk(q, r)
                else:
                    with open(q, "rb") as f:
                        found[r] = f.read()
        for name in os.listdir(self.path(".") if not WINDOWS else "\\\\?\\" + self.dir):
            if name.startswith("outside"):
                walk(self.path(name), name)
        return found


# Each case: (function that builds it and returns the list of (path bytes, expected code), entries that must be gone).
def chain(c):
    c.file("outside_2/c.txt")
    c.link("outside_2", "outside/hop")
    c.link("outside/hop", "tree/link")
    return [("chain/tree", OK)], ["tree"]


def rootchain(c):
    c.link("outside", "outside_hop")
    c.link("outside_hop", "link")
    return [("rootchain/link/", OK)], ["link"]


def selfroot(c):
    c.file("tree/z.txt")
    c.link("tree", "tree/d/self")
    c.link("tree", "tree/a")
    return [("selfroot/tree", OK)], ["tree"]


def prefix(c):
    c.file("tree/a/f")
    c.link("outside", "tree/ab")
    c.file("tree/abc/f")
    c.link("outside", "tree/abcd")
    return [("prefix/tree", OK)], ["tree"]


def viet(c):
    c.file("outside_Ngo\u00e0i/t\u1ec7p.txt")
    c.link("outside_Ngo\u00e0i", "c\u00e2y/Li\u00ean k\u1ebft")
    c.file("c\u00e2y/Th\u01b0 m\u1ee5c/Xin ch\u00e0o th\u1ebf gi\u1edbi.txt")
    return [("viet/c\u00e2y", OK)], ["c\u00e2y"]


def separators(c):
    c.file("tree/sub/f")
    c.link("outside", "tree/link")
    c.link("outside", "link")
    if WINDOWS:
        return [("separators\\tree\\\\/", OK), ("separators/link\\//\\", OK)], ["tree", "link"]
    return [("separators//tree///", OK), ("separators/./link////", OK)], ["tree", "link"]


def readonlylink(c):
    c.link("outside", "tree/link")
    if WINDOWS:
        link = os.path.join(c.dir, "tree", "link")
        subprocess.run(["attrib", "+R", link, "/L"], check=True)
        c.undo.append(lambda: subprocess.run(["attrib", "-R", link, "/L"], stdout=subprocess.DEVNULL))
    return [("readonlylink/tree", SAFE)], []


def deep(c):
    levels = 180 if WINDOWS else 1900
    if WINDOWS:
        p = c.path("tree" + "/d" * levels)
        os.makedirs(p)
        import _winapi
        _winapi.CreateJunction(os.path.join(c.dir, "outside"), p + "\\link")
        return [(c.path("tree"), OK)], ["tree"]
    here = os.getcwd()
    try:
        os.mkdir(c.path("tree"))
        os.chdir(c.path("tree"))
        for _ in range(levels):
            os.mkdir("d")
            os.chdir("d")
        os.symlink(os.path.join(c.dir, "outside"), "link")
    finally:
        os.chdir(here)
    return [("deep/tree", OK)], ["tree"]


# Windows: Win32 strips trailing dots and spaces of the last component of a path, not of the ones before it, so
# `tree\link ` and `tree\link \x` can name two different directories.
def spacelink(c):
    c.link("outside", "tree/ ")
    return [("spacelink/tree", SAFE)], []


def dotslink(c):
    c.link("outside", "tree/...")
    return [("dotslink/tree", SAFE)], []


def spacetwin(c):
    c.file("outside_twin/f")
    c.mkdir("tree/link/keep")
    c.link("outside", "tree/link ")
    return [("spacetwin/tree/link ", SAFE), ("spacetwin/tree", SAFE)], []


def dottwin(c):
    c.mkdir("tree/link/keep")
    c.link("outside", "tree/link.")
    return [("dottwin/tree/link.", SAFE), ("dottwin/tree", SAFE)], []


def verbatim(c):
    """After `\\\\?\\` names are literal: the odd names are links of their own and the whole tree can be removed."""
    for name in (" ", "...", "link ", "two."):
        c.link("outside", "tree/" + name)
    c.file("tree/link/f")
    c.file("tree/two/f")
    c.file("tree/dir /f")
    return [(c.path("tree"), OK)], ["tree"]


def oddtail(c):
    """The odd name with trailing separators, and an odd name in the middle of the path (which Win32 keeps)."""
    c.link("outside", "tree/link ")
    c.link("outside", "tree/...")
    c.file("tree/link/f")
    c.file("mid /tree/f")
    return [("oddtail/tree\\link \\", OTHER), ("oddtail/tree/...//", OTHER), ("oddtail/mid /tree", OK)], ["mid /tree"]


def oddnames(c):
    c.file("tree/dir./f")
    c.file("tree/file ")
    c.link("outside", "tree/zlink")
    return [("oddnames/tree", SAFE)], []


def surrogate(c):
    c.link("outside", "tree/x\ud800")
    c.file("tree/y\udc00/f")
    return [("surrogate/tree", SAFE)], []


def toolong(c):
    """A path of more than 1024 units must not be cut to the name of another entry."""
    top = c.path("t")
    os.mkdir(top)
    while len(top) + 101 < 1010:
        top += "\\" + "p" * 100
        os.mkdir(top)
    # `name` ends exactly where the provider cuts (1022 units).
    name = top + "\\" + "q" * (1022 - len(top) - 1)
    os.mkdir(name)
    os.mkdir(name[:1018])
    c.long_victim = name
    return [(name + "XXXXXX", ERROR)], []


def denied(c):
    c.file("tree/a_first/f")
    c.mkdir("tree/locked/in")
    c.link("outside", "tree/zlink")
    p = os.path.join(c.dir, "tree", "locked")
    if WINDOWS:
        who = subprocess.run(["whoami"], stdout=subprocess.PIPE, check=True).stdout.decode().strip()
        subprocess.run(["icacls", p, "/deny", who + ":(RD)"], check=True, stdout=subprocess.DEVNULL)
        c.undo.append(lambda: subprocess.run(["icacls", p, "/remove:d", who], stdout=subprocess.DEVNULL))
    else:
        os.chmod(p, 0)
        c.undo.append(lambda: os.chmod(p, 0o700))
    return [("denied/tree", DENIED)], []


def special(c):
    os.mkdir(c.path("tree"))
    os.mkfifo(c.path("tree/fifo"))
    here = os.getcwd()
    os.chdir(c.path("tree"))
    s = socket.socket(socket.AF_UNIX)
    s.bind("sock")
    s.close()
    os.chdir(here)
    c.link("outside", "tree/link")
    return [("special/tree", OK)], ["tree"]


def notutf8(c):
    c.mkdir("tree")
    os.symlink(os.path.join(c.dir, "outside"), os.fsencode(c.path("tree")) + b"/x\xff")
    return [("notutf8/tree", INVALID)], []


def linuxnames(c):
    for name in ("link ", "link.", "...", " ", "a\\b", "new\nline"):
        c.link("outside", "tree/" + name)
    c.file("tree/link/f")
    c.file("tree/back\\/f")
    return [("linuxnames/tree", OK)], ["tree"]


def fifolink(c):
    os.mkfifo(c.path("pipe"))
    c.link("pipe", "tree/link")
    return [("fifolink/tree", OK), ("fifolink/pipe", INVALID)], ["tree"]


COMMON = [chain, rootchain, selfroot, prefix, viet, separators, readonlylink, deep, denied]
ONLY_WINDOWS = [spacelink, dotslink, spacetwin, dottwin, verbatim, oddtail, oddnames, surrogate, toolong]
ONLY_LINUX = [special, notutf8, linuxnames, fifolink]


def check(label, command, tmp):
    failures = []
    top = os.path.realpath(tempfile.mkdtemp(prefix="qa_paths_", dir=tmp))
    try:
        for build in COMMON + (ONLY_WINDOWS if WINDOWS else ONLY_LINUX):
            name = build.__name__
            c = Case(top, name)
            try:
                calls, gone = build(c)
                before = c.snapshot()
                with open(os.path.join(top, "paths.txt"), "wb") as f:
                    f.write(b"".join(os.fsencode(p) + b"\n" for p, _ in calls))
                r = subprocess.run(command, cwd=top, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
                for u in c.undo:
                    u()
                lines = r.stdout.decode("utf-8", "replace").split()
                print("QA-PATHS %s %s: exit %s codes %s" % (label, name, r.returncode, lines))
                if r.returncode != 0 or len(lines) != len(calls):
                    failures.append("%s: exit %s, output %r, stderr %r" % (name, r.returncode, lines, r.stderr[-300:]))
                for (p, want), got in zip(calls, lines):
                    if want == ERROR and got != OK or want == SAFE or want == got:
                        continue
                    failures.append("%s: result %s, expected %s" % (name, got, want))
                now = c.snapshot()
                if now != before:
                    failures.append("%s: OUTSIDE FILES LOST: %r" % (name, sorted(set(before) - set(now))))
                for rel in gone:
                    if os.path.lexists(c.path(rel)):
                        failures.append("%s: %s is still there" % (name, rel))
                if build is toolong and not os.path.isdir(c.long_victim):
                    failures.append("toolong: another directory than the given one was removed")
            finally:
                for u in c.undo:
                    u()
    finally:
        cleanup("\\\\?\\" + top if WINDOWS else top)
    return ["%s: %s" % (label, f) for f in failures]


def cleanup(top):
    """fs_links.remove_tree without recursion limits; a link is removed as a link."""
    if not WINDOWS:
        os.system("chmod -R u+rwX '%s' 2>/dev/null; rm -rf '%s'" % (top, top))  # rm never follows a link
        return
    sys.setrecursionlimit(5000)
    base.remove_tree(top)


def windows(compiler, root, tmp):
    source = os.path.join(tmp, "qa_paths.ax")
    shutil.copyfile(os.path.join(HERE, "qa_paths.ax.in"), source)
    std = ["--std-root", os.path.join(root, "std")]
    failures = check("interp", [compiler, "run", "--interp", source] + std, tmp)
    for opt in ("-O0", "-O1"):
        exe = os.path.join(tmp, "qa_paths%s.exe" % opt)
        base.compile_program(compiler, ["build", source, opt, "-o", exe] + std, tmp)
        failures += check("native" + opt, [exe], tmp)
    return failures


def linux(compiler, root, tmp):
    source = os.path.join(tmp, "qa_paths_linux.ax")
    with open(os.path.join(HERE, "qa_paths.ax.in"), encoding="utf-8") as f:
        text = f.read()
    with open(source, "w", encoding="utf-8", newline="\n") as f:
        f.write(base.LINUX_USES + text)
    objects = []
    for opt in ("-O0", "-O1"):
        obj = os.path.join(tmp, "qa_paths%s.obj" % opt)
        base.compile_program(compiler, ["build", source, "--emit=obj", opt, "--std-root", os.path.join(root, "std"),
                                        "-o", obj], tmp)
        objects.append(obj)
    if WINDOWS:
        command = ["wsl.exe", "--exec", "python3", base.wsl_path(os.path.abspath(__file__)), "--linux-side"]
        command += [base.wsl_path(o) for o in objects]
    else:
        command = [sys.executable, os.path.abspath(__file__), "--linux-side"] + objects
    r = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    sys.stdout.write(r.stdout.replace(b"\x00", b"").decode("utf-8", "replace"))
    sys.exit(r.returncode)


def linux_side(objects):
    sys.path.insert(0, base.LINUX_SYS)
    import linux_side as recipe
    if os.geteuid() == 0:
        base.die("run as a normal user")
    failures = []
    for n, obj in enumerate(objects):
        work = tempfile.mkdtemp(prefix="axiom_t651l_qa_")
        try:
            local = os.path.join(work, "input.obj")
            shutil.copyfile(obj, local)
            failures += check("linux-O%d" % n, [recipe.build(base.LINUX_SYS, work, local)], work)
        finally:
            cleanup(work)
    return failures


def main():
    if sys.argv[1] == "--exe":
        failures = check(sys.argv[2], [sys.argv[4]], sys.argv[3])
        name = sys.argv[2]
    elif sys.argv[1] == "--linux-side":
        failures = linux_side(sys.argv[2:])
        name = "linux-side"
    else:
        compiler, root, tmp, name = sys.argv[1:5]
        if name == "linux":
            linux(compiler, root, tmp)
        failures = windows(compiler, root, tmp)
    if failures:
        print("QA-PATHS FAIL\n" + "\n".join(failures))
        sys.exit(1)
    print("QA-PATHS %s PASS" % name)


if __name__ == "__main__":
    main()
