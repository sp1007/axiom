#!/usr/bin/env python3
"""Oracle test for T528f: writing each artifact kind to a missing directory
reports AX_IO_WRITE_FAILED with data.path and exits with rc=1.
"""

import json
import subprocess
import sys
from pathlib import Path


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)


def check_unwritable(compiler, root, args, expected_path, label):
    r = run([str(compiler)] + args, cwd=root)
    assert r.returncode == 1, f"{label}: expected rc=1, got {r.returncode}\nstderr={r.stderr}\nstdout={r.stdout}"
    assert r.stderr.strip(), f"{label}: empty stderr"
    j = json.loads(r.stderr)
    diags = j["diagnostics"]
    assert len(diags) >= 1, f"{label}: no diagnostics: {j}"
    matches = [d for d in diags if d["code"] == "AX_IO_WRITE_FAILED"]
    assert matches, f"{label}: missing AX_IO_WRITE_FAILED in {diags}"
    got_path = matches[0]["data"].get("path", "")
    assert got_path == str(expected_path), f"{label}: expected data.path={expected_path!r}, got {got_path!r}"


def main() -> int:
    compiler = Path(sys.argv[1]).resolve()
    tmp = Path(sys.argv[2]).resolve()
    root = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    hosted_src = tmp / "hello.ax"
    hosted_src.write_text("module h\npub fn main() -> i32 { 0 }\n", encoding="utf-8")

    fs_src = tmp / "fs.ax"
    fs_src.write_text("module f\n@entry\npub fn _start() -> i32 { 0 }\n", encoding="utf-8")

    nodir = tmp / "nodir"
    assert not nodir.exists()

    # 1. Executable
    out_exe = nodir / "x.exe"
    check_unwritable(compiler, root, ["build", "--json", "-o", str(out_exe), str(hosted_src)], out_exe, "exe")

    # 2. Object file
    out_obj = nodir / "x.obj"
    check_unwritable(compiler, root, ["build", "--emit", "obj", "--json", "-o", str(out_obj), str(hosted_src)], out_obj, "obj")

    # 3. Static library
    out_lib = nodir / "x.lib"
    check_unwritable(compiler, root, ["build", "--kind", "lib", "--json", "-o", str(out_lib), str(hosted_src)], out_lib, "lib")

    # 4. DLL
    out_dll = nodir / "x.dll"
    check_unwritable(compiler, root, ["build", "--kind", "dll", "--json", "-o", str(out_dll), str(hosted_src)], out_dll, "dll")

    # 5. Raw binary image (--format bin)
    out_bin = nodir / "x.bin"
    check_unwritable(
        compiler,
        root,
        ["build", "--profile", "freestanding", "--format", "bin", "--json", "-o", str(out_bin), str(fs_src)],
        out_bin,
        "bin",
    )

    # 6. Dep file
    ok_exe = tmp / "ok.exe"
    out_dep = nodir / "x.d"
    check_unwritable(
        compiler,
        root,
        ["build", "--json", "--dep-file", str(out_dep), "-o", str(ok_exe), str(hosted_src)],
        out_dep,
        "dep",
    )

    print("OUTPUT-UNWRITABLE ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
