"""T066e: AXS-ELFS-035 default output names. Linux: `<stem>`, `<stem>.o`, `lib<stem>.a` with `<stem>.o`
members. Windows names are unchanged: `<stem>.exe`, `<stem>.obj`, `<stem>.lib` with `<stem>.obj` members.

usage: output_names.py <compiler> <root> <tmp>
"""
import os
import subprocess
import sys

SRC = "module get\nfn main() -> i32 { 0 }\n"


def call(cmd, cwd):
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def members(data):
    """Member names of a GNU ar archive (long names through the `//` member)."""
    assert data[:8] == b"!<arch>\n", data[:8]
    names, longnames, pos = [], b"", 8
    while pos + 60 <= len(data):
        name = data[pos:pos + 16].decode("utf-8", "replace").strip()
        size = int(data[pos + 48:pos + 58].decode().strip() or "0")
        body = data[pos + 60:pos + 60 + size]
        if name == "//":
            longnames = body
        elif name.startswith("/") and name[1:].isdigit():
            end = longnames.index(b"\n", int(name[1:]))
            names.append(longnames[int(name[1:]):end].decode().rstrip("/"))
        elif name not in ("/", ""):
            names.append(name.rstrip("/"))
        pos += 60 + size + (size % 2)
    return names


def main():
    compiler, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    out = os.path.join(os.path.abspath(sys.argv[3]), "output_names")
    bad = []

    def case(name, args, want_files, want_members=None):
        d = os.path.join(out, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "get.ax"), "w", encoding="utf-8", newline="\n") as f:
            f.write(SRC)
        rc, msg = call([compiler, "build", "--std-root=" + os.path.join(root, "std")] + args + ["get.ax"], d)
        files = sorted(f for f in os.listdir(d) if f != "get.ax")
        if rc != 0 or files != sorted(want_files):
            bad.append("%s: rc=%d files=%s want=%s: %s" % (name, rc, files, want_files, msg[:300]))
            return
        if want_members is not None:
            lib = [f for f in want_files if f.endswith((".a", ".lib"))][0]
            got = members(open(os.path.join(d, lib), "rb").read())
            if got != want_members:
                bad.append("%s: members=%s want=%s" % (name, got, want_members))

    linux = ["--target", "x86_64-linux"]
    windows = ["--target", "x86_64-windows"]
    case("linux_exe", linux + ["--kind", "exe"], ["get"])
    case("linux_obj", linux + ["--kind", "obj"], ["get.o"])
    case("linux_lib", linux + ["--kind", "lib"], ["libget.a"], ["get.o"])
    case("linux_explicit_o", linux + ["--kind", "obj", "-o", "custom.obj"], ["custom.obj"])
    case("linux_explicit_stem_obj", linux + ["--kind", "obj", "-o", "get.obj"], ["get.obj"])
    case("linux_explicit_stem_lib", linux + ["--kind", "lib", "-o", "get.lib"], ["get.lib"], ["get.o"])
    case("windows_exe", windows + ["--kind", "exe"], ["get.exe"])
    case("windows_obj", windows + ["--kind", "obj"], ["get.obj"])
    case("windows_lib", windows + ["--kind", "lib"], ["get.lib"], ["get.obj"])

    if bad:
        sys.stderr.write("FAIL: %d\n%s\n" % (len(bad), "\n".join(bad)))
        sys.exit(1)
    print("PASS output_names")


if __name__ == "__main__":
    main()
