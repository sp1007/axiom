#!/usr/bin/env python3
"""A Linux-hosted compiler and the Windows-hosted one write the same bytes (T651g, AXS-ELFS-061/-062).

Usage: linux_host.py <compiler> <root> <tmp>
       linux_host.py emit <compiler> <work>          (the part that the test runs inside Linux)

For every program of tests/smoke.list both compilers write: the Windows image, the Linux image, the COFF object, the
JSON diagnostics of `check` and the MIR dumps. All of it must be byte-identical. The programs, `std/` and the output
names are copied into one work directory, so the paths in diagnostics and artifacts are the same on both hosts.

The Linux compiler is `AXIOM_LINUX_COMPILER`, or `<directory of the compiler>/linux/axiomc` when its input manifest
says that the compiler under test built it from the present sources. Without one, or without WSL, the test skips.

To build it and then run this test:
    python tools/build_axiomc.py --out build --target x86_64-linux
    python tools/axtest.py --compiler build/axiomc2.exe tests/build_native/linux_host

The full fixed point (seed -> A -> B -> C on Linux, B == C; not part of this test) is, on Linux, in a copy of the
repository on the Linux file system, with the file above as the seed:
    python3 tools/build_axiomc.py --seed <copy of build/linux/axiomc> --out build
and B (`build/axiomc2`) must have the same bytes as `build/linux/axiomc` of the Windows host.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

MIN_PROGRAMS = 30
MANIFEST = "manifest.txt"


def die(message):
    sys.stdout.buffer.write(("LINUX-HOST FAIL " + message + "\n").encode("utf-8", "replace"))
    sys.exit(1)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def programs(root):
    """The `.ax` files and package directories that tests/smoke.list names."""
    found = []
    with open(os.path.join(root, "tests", "smoke.list"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            test_id = line.split(":", 1)[1].strip()
            path = os.path.join(root, "tests", *test_id.split("/"))
            if (test_id.endswith(".ax") or os.path.isdir(path)) and os.path.exists(path):
                if test_id not in found:
                    found.append(test_id)
    return found


def prepare(root, work, names):
    shutil.copytree(os.path.join(root, "std"), os.path.join(work, "std"))
    for name in names:
        source = os.path.join(root, "tests", *name.split("/"))
        if os.path.isdir(source):
            shutil.copytree(source, os.path.join(work, "p", *name.split("/")))
            continue
        # The whole directory: a program may read its neighbours.
        parent = name.rsplit("/", 1)[0]
        target = os.path.join(work, "p", *parent.split("/"))
        if not os.path.isdir(target):
            shutil.copytree(os.path.dirname(source), target)
    with open(os.path.join(work, "programs.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(names, f)


def emit(compiler, work, tag):
    """Run every case in `work`; artifacts go to `work/out_<tag>`, one line per case to its manifest."""
    with open(os.path.join(work, "programs.json"), encoding="utf-8") as f:
        names = json.load(f)
    lines = []
    for index, name in enumerate(names):
        source = "p/" + name
        out = "out_%s/%03d" % (tag, index)
        os.makedirs(os.path.join(work, out))
        cases = (
            ("exe", ["build", "--std-root=std", "--target", "x86_64-windows", source, "-o", out + "/w.exe"], "w.exe"),
            ("elf", ["build", "--std-root=std", "--target", "x86_64-linux", source, "-o", out + "/l"], "l"),
            ("obj", ["build", "--std-root=std", "--target", "x86_64-windows", "--emit=obj", source, "-o",
                     out + "/w.obj"], "w.obj"),
            ("json", ["check", "--std-root=std", "--json", source], None),
            ("mir", ["inspect", "--std-root=std", "--emit=mir", source], None),
            ("mir-opt", ["inspect", "--std-root=std", "--emit=mir-opt", source], None),
        )
        for case, args, artifact in cases:
            # The output directory differs between the two runs only in `tag`, which is normalised in the text below.
            r = subprocess.run([compiler] + args, cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=600)
            text = [t.replace(("out_%s" % tag).encode(), b"out_X") for t in (r.stdout, r.stderr)]
            for suffix, data in zip(("stdout", "stderr"), text):
                with open(os.path.join(work, out, case + "." + suffix), "wb") as f:
                    f.write(data)
            made = "-"
            if artifact and os.path.isfile(os.path.join(work, out, artifact)):
                with open(os.path.join(work, out, artifact), "rb") as f:
                    made = sha(f.read())
            lines.append("%s|%s|rc=%d|out=%s|err=%s|file=%s" % (name, case, r.returncode, sha(text[0]), sha(text[1]), made))
    with open(os.path.join(work, "out_%s" % tag, MANIFEST), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def emit_on_linux(compiler, shared):
    """`emit` in a copy on the Linux file system: under WSL every read of a Windows file system is slow."""
    with tempfile.TemporaryDirectory(prefix="linux_host_") as temp:
        work = os.path.join(temp, "work")
        shutil.copytree(shared, work, ignore=shutil.ignore_patterns("out_*"))
        local = os.path.join(temp, "axiomc")
        shutil.copyfile(compiler, local)
        os.chmod(local, 0o755)
        emit(local, work, "lin")
        shutil.copytree(os.path.join(work, "out_lin"), os.path.join(shared, "out_lin"))


def linux_compiler(compiler, root):
    """(path, None) or (None, why there is none)."""
    named = os.environ.get("AXIOM_LINUX_COMPILER")
    if named:
        return os.path.abspath(named), None
    path = os.path.join(os.path.dirname(compiler), "linux", "axiomc")
    sys.path.insert(0, os.path.join(root, "tools"))
    import bootstrap

    if not os.path.isfile(path):
        return None, "no Linux compiler at %s (build_axiomc.py --target x86_64-linux)" % path
    try:
        with open(bootstrap.manifest_path(path), encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError):
        return None, "%s has no input manifest" % path
    sources = bootstrap.files_digest(bootstrap.collect_source_hashes(root, os.path.join(root, "std")))
    if manifest.get("output_sha256") != bootstrap.sha256_file(path):
        return None, "%s is not the binary that its input manifest describes" % path
    if manifest.get("producer_sha256") != bootstrap.sha256_file(compiler) or manifest.get("sources_sha256") != sources:
        return None, "%s was not built by the compiler under test from the present sources" % path
    return path, None


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "emit":
        emit_on_linux(os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]))
        return
    compiler = os.path.abspath(sys.argv[1])
    root = os.path.abspath(sys.argv[2])
    base = os.path.join(os.path.abspath(sys.argv[3]), "linux_host")
    sys.path.insert(0, os.path.join(root, "tools"))
    import hostenv

    if not hostenv.WINDOWS:
        hostenv.skip("the two hosts are compared from the Windows host (it starts the Linux one through WSL)")
    runner = hostenv.linux_runner()
    if not runner:
        hostenv.skip(runner.reason)
    linux, why = linux_compiler(compiler, root)
    if linux is None:
        hostenv.skip(why)

    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base)
    names = programs(root)
    if len(names) < MIN_PROGRAMS:
        die("tests/smoke.list names only %d programs" % len(names))
    prepare(root, base, names)

    emit(compiler, base, "win")
    r = subprocess.run(runner.wsl + ["--exec", "python3", runner.path(os.path.abspath(__file__)), "emit",
                                     runner.path(linux), runner.path(base)],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=3100)
    if r.returncode != 0 or not os.path.isfile(os.path.join(base, "out_lin", MANIFEST)):
        said = (r.stdout + r.stderr).replace(b"\0", b"")
        die("the Linux run: exit %s, %r" % (r.returncode, said[-2000:]))

    def read(tag):
        with open(os.path.join(base, "out_%s" % tag, MANIFEST), encoding="utf-8") as f:
            return f.read().splitlines()

    win, lin = read("win"), read("lin")
    if len(win) != len(lin):
        die("case counts differ: %d and %d" % (len(win), len(lin)))
    differ = [(a, b) for a, b in zip(win, lin) if a != b]
    if differ:
        die("%d of %d cases differ; first:\n  windows %s\n  linux   %s\n(artifacts in %s)"
            % (len(differ), len(win), differ[0][0], differ[0][1], base))
    # Two compilers that fail in the same way agree too: each kind of output must exist for enough programs.
    made = {}
    for case in ("exe", "elf", "obj", "mir", "mir-opt"):
        made[case] = sum(1 for line in win if "|%s|rc=0|" % case in line
                         and (case.startswith("mir") or not line.endswith("file=-")))
        if made[case] < MIN_PROGRAMS:
            die("too few programs compiled, so little was compared: %s succeeded for %d" % (case, made[case]))
    print("LINUX-HOST PASS %d programs, %d cases identical (%d exe, %d elf)" % (len(names), len(win), made["exe"], made["elf"]))


main()
